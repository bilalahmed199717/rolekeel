"""The little that can be put into English or German without translating anyone's words.

Fixed names only: countries, languages, language levels. A line you wrote is used in a document of another language
only when you recorded its wording in that language too (name_de, details_de, name_en, details_en, ...).
"""
import re

_COUNTRIES = {"AE": ("United Arab Emirates", "Vereinigte Arabische Emirate"), "AT": ("Austria", "Österreich"),
              "AU": ("Australia", "Australien"), "BE": ("Belgium", "Belgien"), "BR": ("Brazil", "Brasilien"),
              "CA": ("Canada", "Kanada"), "CH": ("Switzerland", "Schweiz"), "CN": ("China", "China"),
              "CZ": ("Czechia", "Tschechien"), "DE": ("Germany", "Deutschland"), "DK": ("Denmark", "Dänemark"),
              "ES": ("Spain", "Spanien"), "FI": ("Finland", "Finnland"), "FR": ("France", "Frankreich"),
              "GB": ("United Kingdom", "Vereinigtes Königreich"), "IE": ("Ireland", "Irland"), "IN": ("India", "Indien"),
              "IT": ("Italy", "Italien"), "NL": ("Netherlands", "Niederlande"), "NO": ("Norway", "Norwegen"),
              "PK": ("Pakistan", "Pakistan"), "PL": ("Poland", "Polen"), "PT": ("Portugal", "Portugal"),
              "SE": ("Sweden", "Schweden"), "TR": ("Turkey", "Türkei"), "US": ("United States", "USA")}
_TONGUES = (("Arabic", "Arabisch"), ("Chinese", "Chinesisch"), ("Czech", "Tschechisch"), ("Danish", "Dänisch"),
            ("Dutch", "Niederländisch"), ("English", "Englisch"), ("French", "Französisch"), ("German", "Deutsch"),
            ("Greek", "Griechisch"), ("Hindi", "Hindi"), ("Italian", "Italienisch"), ("Japanese", "Japanisch"),
            ("Persian", "Persisch"), ("Polish", "Polnisch"), ("Portuguese", "Portugiesisch"),
            ("Romanian", "Rumänisch"), ("Russian", "Russisch"), ("Spanish", "Spanisch"), ("Swedish", "Schwedisch"),
            ("Turkish", "Türkisch"), ("Ukrainian", "Ukrainisch"), ("Urdu", "Urdu"))
_LEVELS = (("native", "Muttersprache"), ("fluent", "fließend"))
_GERMAN_WORDS = frozenset("""und der die das mit für von zu im bei auf einer eines einen ein eine je nach am aus den
    dem als sowie ich habe zur zum über unter durch ohne pro des""".split())
_ENGLISH_WORDS = frozenset("""the and with for of to an on by from as per about my our their that into across
    i was were is are who has have since fully""".split())
# first words of a CV line that can safely follow "I": unambiguous past tenses only
PAST_VERBS = frozenset("""achieved added administered advised analysed analyzed answered assembled assisted automated
    built calculated cared carried cleaned coached completed conducted configured coordinated created cut delivered
    deployed designed developed documented drafted established evaluated fixed handled helped implemented improved
    increased installed introduced kept launched led maintained managed mentored migrated modelled monitored negotiated
    operated optimised optimized organised organized planned prepared presented processed produced provided ran reduced
    refactored replaced researched resolved reviewed rewrote scheduled served set supervised supported taught tested
    trained worked wrote""".split())


def country(code, language):
    names = _COUNTRIES.get(str(code or "").strip().upper())
    return names[language == "de"] if names else str(code or "")


def language_fact(name, language):
    """"English (B2)" as "Englisch (B2)" and the other way round; anything else about it stays as written."""
    for english, german in _TONGUES + _LEVELS:
        source, target = (english, german) if language == "de" else (german, english)
        name = re.sub(rf"(?<!\w){source}(?!\w)", target, name, flags=re.I)
    return name


def guess(text):
    """"de" or "en" when one line says so itself, else ""."""
    words = re.findall(r"[^\W\d_]+", str(text).casefold())
    german = sum(w in _GERMAN_WORDS for w in words) + 2 * bool(re.search(r"[äöüß]", str(text), re.I))
    german += sum(len(w) > 7 and w.endswith(("ung", "ungen", "keit", "iert", "schaft")) for w in words)
    english = sum(w in _ENGLISH_WORDS for w in words) + 2 * bool(words and words[0] in PAST_VERBS)
    english += sum(w in PAST_VERBS for w in words[1:])
    return "de" if german > english else "en" if english > german else ""


def written_in(facts):
    """The language most of your own lines are in ("en" when they do not say)."""
    found = [guess(line) for f in facts
             for line in [*f.get("details", []), *([f["name"]] if f["kind"] == "summary" else [])]]
    return "de" if found.count("de") > found.count("en") else "en"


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
