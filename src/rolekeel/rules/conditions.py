"""The short skill vocabulary the program ships with (demo_data/skills.txt)."""
import functools
import re

from ..workspace import demo_resource


# a hyphen joins another word ("SQL-Server"), except in German "SQL-Kenntnisse" and "SQL- und ..."
JOINED = r"-(?![\s,/]|(?i:kenntnis|erfahrung|know-?how|skills?\b|programmierung))"


@functools.lru_cache(maxsize=1)
def vocabulary():
    found = []
    for line in demo_resource("skills.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            names = [n.strip() for n in line.split("|") if n.strip()]
            parts = [re.escape(n) if len(n) <= 2 else f"(?i:{re.escape(n)})" for n in sorted(names, key=len, reverse=True)]
            found.append((names, re.compile(rf"(?<![\w+#.-])(?:{'|'.join(parts)})(?![\w+#])(?!{JOINED})")))
    return found
