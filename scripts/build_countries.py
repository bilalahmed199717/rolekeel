"""Rebuild src/rolekeel/demo_data/countries.txt: country names in many languages, from Unicode CLDR.

    python scripts/build_countries.py

Needs the Babel package (build time only, it is not a dependency of Rolekeel); Babel ships the CLDR data, so nothing is
downloaded. CLDR: (c) Unicode, Inc., Unicode License v3 (https://www.unicode.org/license.txt), which allows copying
and redistribution with this notice. Line: CODE;lang=name;lang=name;...;~alias (aliases are extra spellings).
"""
from pathlib import Path

from babel import Locale
from babel.core import get_global

TARGET = Path(__file__).resolve().parents[1] / "src" / "rolekeel" / "demo_data" / "countries.txt"
LANGUAGES = ("en", "de", "fr", "es", "pt", "nl", "it", "ar", "zh", "hi", "id", "ja", "ko", "ru", "tr", "pl", "sv", "vi",
             "th", "he", "uk", "cs", "ro", "el", "hu", "da", "fi", "nb", "ur", "bn", "fa", "sw", "ms", "fil")
ALIASES = {"GB": ["UK", "Great Britain", "England", "Scotland", "Wales", "Northern Ireland"], "US": ["USA", "U.S.", "America", "United States of America"],
           "AE": ["UAE"], "NL": ["Holland"], "CZ": ["Czech Republic"], "TR": ["Turkey"], "KR": ["Korea"], "MM": ["Burma"],
           "CD": ["DR Congo", "DRC"], "CI": ["Ivory Coast"], "SZ": ["Swaziland"], "MK": ["Macedonia"], "CV": ["Cape Verde"],
           "PS": ["Palestine"], "HK": ["Hong Kong"], "RU": ["Russia"], "VN": ["Vietnam"], "LA": ["Laos"],
           "GR": ["EL"], "PH": ["Philippines"], "BO": ["Bolivia"], "VE": ["Venezuela"], "IR": ["Iran"], "SY": ["Syria"],
           "TW": ["Taiwan"], "TL": ["East Timor"], "BY": ["Byelorussia"]}
EXCLUDED = {"AC", "CP", "DG", "EA", "EU", "EZ", "IC", "TA", "UN", "XA", "XB", "ZZ", "AQ"}


def main():
    locales = {lang: Locale(lang) for lang in LANGUAGES}
    codes = sorted(c for c in locales["en"].territories if len(c) == 2 and c.isalpha() and c not in EXCLUDED)
    lines = ["# Country names in many languages. Data: Unicode CLDR (c) Unicode, Inc., Unicode License v3",
             "# (https://www.unicode.org/license.txt). Built by scripts/build_countries.py; do not edit by hand."]
    for code in codes:
        parts = []
        for lang, locale in locales.items():
            name = locale.territories.get(code)
            if name:
                parts.append(f"{lang}={name}")
        parts += [f"~{a}" for a in ALIASES.get(code, [])]
        lines.append(";".join([code, *parts]))
    TARGET.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(len(codes), "countries ->", TARGET.name, TARGET.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
