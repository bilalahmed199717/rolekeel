"""The little that can be put into English or German without translating anyone's words.

Fixed names only: countries, languages, language levels. A line you wrote is used in a document of another language
only when you recorded its wording in that language too (name_de, details_de, name_en, details_en, ...).
"""
import re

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
_GERMAN_WORDS = frozenset("""und der die das mit für von zu im bei auf einer eines einen ein eine je nach am aus den
    dem als sowie ich habe zur zum über unter durch ohne pro des""".split())
_ENGLISH_WORDS = frozenset("""the and with for of to an on by from as per about my our their that into across
    i was were is are who has have since fully""".split())
_ENGLISH_WORDS -= {"per"}  # "per" is far more often Italian, Dutch or Latin than English
# first words of a CV line that can safely follow "I": unambiguous past tenses only
PAST_VERBS = frozenset("""achieved added administered advised analysed analyzed answered assembled assisted automated
    built calculated cared carried cleaned coached completed conducted configured coordinated created cut delivered
    deployed designed developed documented drafted established evaluated fixed handled helped implemented improved
    increased installed introduced kept launched led maintained managed mentored migrated modelled monitored negotiated
    operated optimised optimized organised organized planned prepared presented processed produced provided ran reduced
    refactored replaced researched resolved reviewed rewrote scheduled served set supervised supported taught tested
    trained worked wrote""".split())


# Distinct everyday words per language. A word two languages share is left out of both, so that Spanish and
# Portuguese, Dutch and German, French and Italian stay apart.
_STOP = {
    "fr": "les des du une dans pour avec sur par aux qui je mon mes nous vous été sont cette ont chez être est ses leurs "
          "également au très expérience compétences langues formation".split(),
    "es": "los las del una con para por sus como más fue han sido años también entre sobre desde esta este "
          "donde gestión experiencia formación idiomas estudios empresa universidad".split(),
    "pt": "os das dos uma com pelo pela seus suas mais foi são não também entre sobre desde em anos você "
          "gestão experiência formação competências universidade".split(),
    "it": "il gli della delle dei degli nel nella sono stato anni anche più presso nell sulla alla alle "
          "di ho hanno questo questa nostro nostra nostri nostre cerchiamo ed è sarà esperienza istruzione lingue università azienda competenze".split(),
    "nl": "het een van met voor zijn niet ook bij naar door werd heb jaar over mijn onze deze ik "
          "ervaring werkervaring opleiding talen hogeschool vaardigheden".split(),
}
_STOP = {code: frozenset(words) for code, words in _STOP.items()}
_MARKS = {"es": "ñ¿¡", "pt": "ãõ", "fr": "œêèàù", "it": "ìò"}
LANGUAGES = {"en": "English", "de": "German", "fr": "French", "es": "Spanish", "pt": "Portuguese", "it": "Italian",
             "nl": "Dutch"}


def _scores(text):
    """-> {language: how many of its distinct everyday words the text holds}."""
    words = re.findall(r"[^\W\d_]+", str(text).casefold())
    found = {code: sum(w in stop for w in words) for code, stop in _STOP.items()}
    found["de"] = sum(w in _GERMAN_WORDS for w in words) + 2 * bool(re.search(r"[äöüß]", str(text), re.I))
    found["en"] = sum(w in _ENGLISH_WORDS for w in words) + 2 * bool(words and words[0] in PAST_VERBS) \
        + sum(w in PAST_VERBS for w in words[1:])
    for code, marks in _MARKS.items():
        found[code] += bool(re.search(f"[{marks}]", str(text)))
    return found


def detect(text, minimum=2):
    """The language one line is written in, or "" when it does not say. Never a default: a skill list, a name or a
    degree title says nothing. Needs `minimum` distinct everyday words and a clear lead over the next language."""
    found = sorted(_scores(text).items(), key=lambda kv: -kv[1])
    (best, top), (_, second) = found[0], found[1]
    return best if top >= minimum and top >= 1.5 * second else ""


def dominant(text):
    """The language a longer text (a posting) is mostly written in, among LANGUAGES; "" when it does not say."""
    found = sorted(_scores(text).items(), key=lambda kv: -kv[1])
    (best, top), (_, second) = found[0], found[1]
    return best if top >= 3 and top > second else ""


def country(code, language):
    names = _COUNTRIES.get(str(code or "").strip().upper())
    return names[_ORDER.index(language) if language in _ORDER else 0] if names else str(code or "")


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
    scores = _scores(text)
    others = {c: n for c, n in scores.items() if c in _STOP}
    other = max(others, key=others.get)
    if others[other] >= 2 and others[other] > max(scores["de"], scores["en"]) * 1.0 \
            and others[other] >= 1.5 * sorted(others.values())[-2]:
        return other
    return _guess_en_de(text)


def _guess_en_de(text):
    words = re.findall(r"[^\W\d_]+", str(text).casefold())
    german = sum(w in _GERMAN_WORDS for w in words) + 2 * bool(re.search(r"[äöüß]", str(text), re.I))
    german += sum(len(w) > 7 and w.endswith(("ung", "ungen", "keit", "iert", "schaft")) for w in words)
    english = sum(w in _ENGLISH_WORDS for w in words) + 2 * bool(words and words[0] in PAST_VERBS)
    english += sum(w in PAST_VERBS for w in words[1:])
    return "de" if german > english else "en" if english > german else ""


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
    return out, [line for line in lines if (guess(line) or base) != language]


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
