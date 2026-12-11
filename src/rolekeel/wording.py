"""The little that can be put into English or German without translating anyone's words.

Fixed names only: countries, languages, language levels. A line you wrote is used in a document of another language
only when you recorded its wording in that language too (name_de, details_de, name_en, details_en, ...).
"""
import re
import unicodedata

from . import langwords

# one row per country or language: English | German | French | Spanish | Portuguese | Italian | Dutch
_ORDER = ("en", "de", "fr", "es", "pt", "it", "nl")
_COUNTRY_ROWS = {
    "AE": "United Arab Emirates|Vereinigte Arabische Emirate|Émirats arabes unis|Emiratos Árabes Unidos|Emirados Árabes Unidos|Emirati Arabi Uniti|Verenigde Arabische Emiraten",
    "AT": "Austria|Österreich|Autriche|Austria|Áustria|Austria|Oostenrijk",
    "AU": "Australia|Australien|Australie|Australia|Austrália|Australia|Australië",
    "BE": "Belgium|Belgien|Belgique|Bélgica|Bélgica|Belgio|België",
    "BR": "Brazil|Brasilien|Brésil|Brasil|Brasil|Brasile|Brazilië",
    "CA": "Canada|Kanada|Canada|Canadá|Canadá|Canada|Canada",
    "CH": "Switzerland|Schweiz|Suisse|Suiza|Suíça|Svizzera|Zwitserland",
    "CN": "China|China|Chine|China|China|Cina|China",
    "CZ": "Czechia|Tschechien|Tchéquie|Chequia|Chéquia|Cechia|Tsjechië",
    "DE": "Germany|Deutschland|Allemagne|Alemania|Alemanha|Germania|Duitsland",
    "DK": "Denmark|Dänemark|Danemark|Dinamarca|Dinamarca|Danimarca|Denemarken",
    "ES": "Spain|Spanien|Espagne|España|Espanha|Spagna|Spanje",
    "FI": "Finland|Finnland|Finlande|Finlandia|Finlândia|Finlandia|Finland",
    "FR": "France|Frankreich|France|Francia|França|Francia|Frankrijk",
    "GB": "United Kingdom|Vereinigtes Königreich|Royaume-Uni|Reino Unido|Reino Unido|Regno Unito|Verenigd Koninkrijk",
    "IE": "Ireland|Irland|Irlande|Irlanda|Irlanda|Irlanda|Ierland",
    "IN": "India|Indien|Inde|India|Índia|India|India",
    "IT": "Italy|Italien|Italie|Italia|Itália|Italia|Italië",
    "NL": "Netherlands|Niederlande|Pays-Bas|Países Bajos|Países Baixos|Paesi Bassi|Nederland",
    "NO": "Norway|Norwegen|Norvège|Noruega|Noruega|Norvegia|Noorwegen",
    "PK": "Pakistan|Pakistan|Pakistan|Pakistán|Paquistão|Pakistan|Pakistan",
    "PL": "Poland|Polen|Pologne|Polonia|Polónia|Polonia|Polen",
    "PT": "Portugal|Portugal|Portugal|Portugal|Portugal|Portogallo|Portugal",
    "SE": "Sweden|Schweden|Suède|Suecia|Suécia|Svezia|Zweden",
    "TR": "Turkey|Türkei|Turquie|Turquía|Turquia|Turchia|Turkije",
    "US": "United States|USA|États-Unis|Estados Unidos|Estados Unidos|Stati Uniti|Verenigde Staten",
    "MX": "Mexico|Mexiko|Mexique|México|México|Messico|Mexico",
    "AR": "Argentina|Argentinien|Argentine|Argentina|Argentina|Argentina|Argentinië",
    "CO": "Colombia|Kolumbien|Colombie|Colombia|Colômbia|Colombia|Colombia",
    "CL": "Chile|Chile|Chili|Chile|Chile|Cile|Chili",
    "ZA": "South Africa|Südafrika|Afrique du Sud|Sudáfrica|África do Sul|Sudafrica|Zuid-Afrika",
    "SG": "Singapore|Singapur|Singapour|Singapur|Singapura|Singapore|Singapore",
    "JP": "Japan|Japan|Japon|Japón|Japão|Giappone|Japan",
    "SA": "Saudi Arabia|Saudi-Arabien|Arabie saoudite|Arabia Saudita|Arábia Saudita|Arabia Saudita|Saoedi-Arabië",
    "QA": "Qatar|Katar|Qatar|Catar|Catar|Qatar|Qatar",
}
_COUNTRIES = {code: tuple(row.split("|")) for code, row in _COUNTRY_ROWS.items()}
_TONGUE_ROWS = (
    "Arabic|Arabisch|arabe|árabe|árabe|arabo|Arabisch", "Chinese|Chinesisch|chinois|chino|chinês|cinese|Chinees",
    "Czech|Tschechisch|tchèque|checo|checo|ceco|Tsjechisch", "Danish|Dänisch|danois|danés|dinamarquês|danese|Deens",
    "Dutch|Niederländisch|néerlandais|neerlandés|neerlandês|olandese|Nederlands",
    "English|Englisch|anglais|inglés|inglês|inglese|Engels", "French|Französisch|français|francés|francês|francese|Frans",
    "German|Deutsch|allemand|alemán|alemão|tedesco|Duits", "Greek|Griechisch|grec|griego|grego|greco|Grieks",
    "Hindi|Hindi|hindi|hindi|hindi|hindi|Hindi", "Italian|Italienisch|italien|italiano|italiano|italiano|Italiaans",
    "Japanese|Japanisch|japonais|japonés|japonês|giapponese|Japans", "Persian|Persisch|persan|persa|persa|persiano|Perzisch",
    "Polish|Polnisch|polonais|polaco|polaco|polacco|Pools", "Portuguese|Portugiesisch|portugais|portugués|português|portoghese|Portugees",
    "Romanian|Rumänisch|roumain|rumano|romeno|rumeno|Roemeens", "Russian|Russisch|russe|ruso|russo|russo|Russisch",
    "Spanish|Spanisch|espagnol|español|espanhol|spagnolo|Spaans", "Swedish|Schwedisch|suédois|sueco|sueco|svedese|Zweeds",
    "Turkish|Türkisch|turc|turco|turco|turco|Turks", "Ukrainian|Ukrainisch|ukrainien|ucraniano|ucraniano|ucraino|Oekraïens",
    "Urdu|Urdu|ourdou|urdu|urdu|urdu|Urdu", "native|Muttersprache|langue maternelle|lengua materna|língua materna|madrelingua|moedertaal",
    "fluent|fließend|courant|fluido|fluente|fluente|vloeiend")
_TONGUES = tuple(tuple(row.split("|")) for row in _TONGUE_ROWS)
_LEVELS = ()
# first words of a CV line that can safely follow "I": unambiguous past tenses only
PAST_VERBS = frozenset("""achieved added administered advised analysed analyzed answered assembled assisted automated
    built calculated cared carried cleaned coached completed conducted configured coordinated created cut delivered
    deployed designed developed documented drafted established evaluated fixed handled helped implemented improved
    increased installed introduced kept launched led maintained managed mentored migrated modelled monitored negotiated
    operated optimised optimized organised organized planned prepared presented processed produced provided ran reduced
    refactored replaced researched resolved reviewed rewrote scheduled served set supervised supported taught tested
    trained worked wrote""".split())


LANGUAGES = {"en": "English", "de": "German", "fr": "French", "es": "Spanish", "pt": "Portuguese", "it": "Italian",
             "nl": "Dutch"}
_SHARED = {}  # word -> the languages whose lexicon holds it
for _code, _words in langwords.LEXICON.items():
    for _word in _words:
        _SHARED.setdefault(_word, set()).add(_code)
_ENDINGS = tuple((end, weights) for end, weights in langwords.ENDINGS)


def _scores(text):
    """-> {language: evidence}. A word counts for the languages that have it, shared out between them (a word that
    two lexicons hold is worth half to each); letters and word endings of one language add a little."""
    text = str(text).casefold()
    found = dict.fromkeys(LANGUAGES, 0.0)
    words = re.findall(r"[^\W\d_]+", text)
    for word in words:
        owners = _SHARED.get(word, ())
        for code in owners:
            found[code] += 1 / len(owners)
        if len(word) >= 6:
            for end, weights in _ENDINGS:
                if word.endswith(end):
                    for code, weight in weights.items():
                        found[code] += weight
                    break
    for letter, weights in langwords.MARKS.items():
        count = min(text.count(letter), 2)
        for code, weight in weights.items():
            found[code] += weight * count
    if words and words[0] in PAST_VERBS:
        found["en"] += 2
    found["en"] += sum(w in PAST_VERBS for w in words[1:])
    return found


def _ranked(text):
    found = sorted(_scores(text).items(), key=lambda kv: -kv[1])
    return found[0], found[1]


def detect(text, minimum=2):
    """The language one line is written in, or "" when it does not say. Never a default: a skill list, a name or a
    degree title says nothing, and two languages that score close together say nothing either (unsure, not wrong).
    Needs `minimum` of evidence, a clear lead over the next language and a lead of at least one word's worth."""
    (best, top), (_, second) = _ranked(text)
    return best if top >= minimum and top >= 1.6 * second and top - second >= 1.0 else ""


def dominant(text):
    """The language a longer text (a posting) is mostly written in, among LANGUAGES; "" when it does not say."""
    (best, top), (_, second) = _ranked(text)
    return best if top >= 3 and top > second * 1.3 else ""


def in_language(text, code):
    """True when the text reads at least as much as `code` as it does as any other language, or says nothing."""
    found = _scores(text)
    return found.get(code, 0) >= max(found.values()) * 0.7 or detect(text) in ("", code)


# letters that do not decompose into a base letter and a mark: written out in ASCII the way a person would
_FOLD = {"ß": "ss", "ẞ": "SS", "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D",
         "ð": "d", "Ð": "D", "þ": "th", "Þ": "Th", "ł": "l", "Ł": "L", "ı": "i", "ĳ": "ij", "Ĳ": "IJ", "ŋ": "ng",
         "ħ": "h", "Ħ": "H", "ŧ": "t", "ƒ": "f", "ĸ": "k", "ſ": "s"}
_CYRILLIC = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяіїєґўљњћџ",
                     ["a", "b", "v", "g", "d", "e", "yo", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s",
                      "t", "u", "f", "kh", "ts", "ch", "sh", "shch", "", "y", "", "e", "yu", "ya", "i", "yi", "ye", "g",
                      "u", "lj", "nj", "c", "dz"]))
_GREEK = dict(zip("αβγδεζηθικλμνξοπρσςτυφχψω",
                  ["a", "v", "g", "d", "e", "z", "i", "th", "i", "k", "l", "m", "n", "x", "o", "p", "r", "s", "s", "t",
                   "y", "f", "ch", "ps", "o"]))
_TABLE = {**{k: v for k, v in _FOLD.items()}, **{k: v for k, v in _CYRILLIC.items()}, **{k: v for k, v in _GREEK.items()}}


def fold(text):
    """The text in plain ASCII letters where a letter has an ordinary ASCII spelling: accents are taken off ("condomínios"
    is "condominios", "Müller" is "Muller"), "ß" is "ss", "ø" is "o", Cyrillic and Greek are transliterated. A letter
    of another writing system (Arabic, Hebrew, Indic, Chinese, Japanese, Korean) is kept as it is: it has no ASCII
    spelling that is not a guess."""
    def one(char):
        low = char.lower()
        if char in _TABLE:
            return _TABLE[char]
        if low in _TABLE and low != char:
            return _TABLE[low][:1].upper() + _TABLE[low][1:]
        return None

    out = []
    for char in unicodedata.normalize("NFC", str(text or "")):
        found = one(char)
        if found is None:  # an accented letter: the letter without its mark, which may itself need the table
            parts = [c for c in unicodedata.normalize("NFKD", char) if not unicodedata.combining(c)]
            found = "".join(one(c) if one(c) is not None else c for c in parts)
        out.append(found)
    return "".join(out)


def country(code, language):
    """The country's name in the document's language: the table above, else the Unicode CLDR names. What names no
    country is returned as written."""
    text = str(code or "").strip()
    names = _COUNTRIES.get(text.upper())
    if names:
        return names[_ORDER.index(language) if language in _ORDER else 0]
    from . import countries  # imported here: it reads the workspace module, which wording must not need at import

    found = countries.lookup(text)
    return countries.name(next(iter(found)), language if language in _ORDER else "en") if len(found) == 1 else text


def language_fact(name, language):
    """"English (B2)" as "Englisch (B2)" and the other way round; anything else about it stays as written."""
    column = _ORDER.index(language) if language in _ORDER else 0
    for row in _TONGUES:
        target = row[column]
        names = sorted({n for n in row if n.casefold() != target.casefold()}, key=len, reverse=True)
        if names:
            name = re.sub(rf"(?<!\w)(?:{'|'.join(map(re.escape, names))})(?!\w)", target, name, flags=re.I)
    return name


def guess(text):
    """The language ("en", "de", "fr", "es", "pt", "it", "nl") when one line says so itself, else ""."""
    return detect(text, minimum=1.5)


def written_in(facts):
    """The language most of your own lines are in ("en" when they do not say)."""
    found = [guess(line) for f in facts
             for line in [*f.get("details", []), *([f["name"]] if f["kind"] == "summary" else [])] if guess(line)]
    top = max(set(found), key=found.count, default="en")
    return top if found.count(top) > found.count("en") else "en"


def localised(fact, language, base):
    """-> (the fact worded for `language`, [your lines that are only in the other language]).

    `base` is the language of your lines as a whole, for a line that does not say by itself."""
    out = {**fact}
    for key in ("name", "organisation", "details"):
        out[key] = fact.get(f"{key}_{language}") or fact.get(key) or ([] if key == "details" else "")
    if fact["kind"] == "language" and not fact.get(f"name_{language}"):
        out["name"] = language_fact(out["name"], language)
    lines = [] if fact.get(f"details_{language}") else list(out["details"])
    if fact["kind"] == "summary" and not fact.get(f"name_{language}"):
        lines.insert(0, out["name"])
    return out, [line for line in lines if _elsewhere(line, language, base)]


def _elsewhere(line, language, base):
    """True when a line is in another language than `language`. Text already in the document's language is never
    flagged, and a line that does not say what it is takes the language of your lines as a whole."""
    said = guess(line)
    if said:
        return said != language and not in_language(line, language)
    return base != language


def mixed_lines(text):
    """-> (the document's language, [(language, line)]): lines clearly written in another language than most of it.

    Only whole sentences count (six words or more, with a clear lead for one language); names, skill lists, titles and
    short headings never do. A line that is already a marked place is not counted again."""
    lines = [line.strip() for line in str(text).splitlines() if len(re.findall(r"[^\W\d_]+", line)) >= 6
             and "[Your own words" not in line]
    found = [(detect(line, minimum=3), line) for line in lines]
    found = [(code, line) for code, line in found if code]
    if len(found) < 2:
        return "", []
    top = max(sorted({c for c, _ in found}), key=[c for c, _ in found].count)
    return top, [(code, line) for code, line in found if code != top]
