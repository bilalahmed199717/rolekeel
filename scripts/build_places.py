"""Rebuild src/rolekeel/demo_data/places.txt from a GeoNames dump you downloaded yourself.

    python scripts/build_places.py cities15000.zip admin1CodesASCII.txt countryInfo.txt

Source: https://download.geonames.org/export/dump/ (GeoNames, CC BY 4.0). Nothing is downloaded here.
Place lines: name, country, latitude, longitude, other spellings ("|"), largest places first.
Lines starting with "!" are names of countries, states and regions.
"""
import re
import sys
import zipfile
from datetime import date
from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "src" / "rolekeel" / "demo_data" / "places.txt"
LARGE = 100_000  # only these keep their other-language names, which keeps the file small
_LATIN = re.compile("[A-Za-zÀ-ɏ][A-Za-zÀ-ɏ .'\\-]{3,40}")


def main(archive, regions, countries):
    with zipfile.ZipFile(archive) as bundle:
        text = bundle.read(Path(archive).stem + ".txt").decode("utf-8")
    rows = [line.split("\t") for line in text.splitlines()]
    rows.sort(key=lambda r: (-int(r[14] or 0), r[1], r[8]))
    lines = ["# Places with 15,000 people or more. Data: GeoNames (https://www.geonames.org), licensed CC BY 4.0",
             "# (https://creativecommons.org/licenses/by/4.0/). Reduced to name, country, position and some spellings.",
             f"# Built {date.today().isoformat()} by scripts/build_places.py."]
    for row in rows:
        name, ascii_name, others = row[1], row[2], row[3].split(",")
        extra = [ascii_name]
        if int(row[14] or 0) >= LARGE:
            extra += [o for o in others if _LATIN.fullmatch(o) and not o.isupper()]
        seen = {name.casefold()}
        extra = [e for e in extra if e and not (e.casefold() in seen or seen.add(e.casefold()))]
        lines.append(f"{name};{row[8]};{float(row[4]):.2f};{float(row[5]):.2f};{'|'.join(extra)}".replace("\t", " "))
    # "Porto" the district is where Porto the city lies, so alone it still means the city; "Washington" the state is not
    inside = {(n.casefold(), f"{row[8]}.{row[10]}") for row in rows if int(row[14] or 0) >= LARGE
              for n in (row[1], row[2], *row[3].split(","))}
    named = [line.split("\t") for line in Path(regions).read_text(encoding="utf-8").splitlines() if line]
    wide = {name for key, name, *_ in named if (name.casefold(), key) not in inside}
    wide |= {line.split("\t")[4] for line in Path(countries).read_text(encoding="utf-8").splitlines()
             if line and not line.startswith("#")}
    lines += [f"!{name}" for name in sorted(wide)]
    TARGET.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(rows)} places -> {TARGET.name} ({TARGET.stat().st_size} bytes)")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
