"""Re-check the manual discovery links of src/rolekeel/data/links.json and write the date and what answered.

One plain GET of each address (the page you would open yourself), at most one a second per host, no robots.txt bypass
needed because nothing is crawled: only the address in the file is requested. Run it now and then, review the diff.
    python scripts/check_links.py [--only id,id] [path]
A page that refuses automated readers (403, 429) stays in the catalogue marked "refused": people can still open it.
"""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / "src" / "rolekeel" / "data" / "links.json"
AGENT = "Rolekeel-link-check/0.2 (open-source desktop app; one request per address)"


def check(url, opener=urllib.request.urlopen):
    request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "text/html,*/*"})
    try:
        with opener(request, timeout=25) as answer:
            final = urllib.parse.urlsplit(answer.geturl()).hostname or ""
            same = final.removeprefix("www.") == (urllib.parse.urlsplit(url).hostname or "").removeprefix("www.")
            return "ok" if same else f"moved:{final}"
    except urllib.error.HTTPError as error:
        return "gone" if error.code in (404, 410) else "refused" if error.code in (401, 403, 429, 999) else f"error:{error.code}"
    except (urllib.error.URLError, OSError, ValueError):
        return "unreachable"


def main(argv):
    only, path = set(), DEFAULT
    args = list(argv)
    if "--only" in args:
        at = args.index("--only")
        only = set(args[at + 1].split(","))
        del args[at:at + 2]
    if args:
        path = Path(args[0])
    entries = json.loads(path.read_text(encoding="utf-8"))
    last = {}
    for entry in entries:
        if only and entry["id"] not in only:
            continue
        host = urllib.parse.urlsplit(entry["url"]).hostname
        wait = last.get(host, 0) + 1.5 - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        entry["status"] = check(entry["url"])
        entry["checked"] = date.today().isoformat()
        last[host] = time.monotonic()
        print(f"{entry['status']:<24}{entry['id']}")
    path.write_text(json.dumps(entries, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
