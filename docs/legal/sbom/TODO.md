# SBOM: rebuild step still to do

`SBOM.md` and `rolekeel-desktop.cdx.json` were made from an earlier build. They do not yet list the **Unicode CLDR
country names** (`demo_data/countries.txt`, Unicode License v3) or any other change made since. `scripts/make_sbom.py`
reads the built package, so it cannot be run from source. After the next build run, from the build venv:

    python -I scripts/make_sbom.py --app <dist>/desktop/Rolekeel --work <dist>/desktop-work

Then check that the new files list GeoNames (CC BY 4.0) and Unicode CLDR, and delete this note.
