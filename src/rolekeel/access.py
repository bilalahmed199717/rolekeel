# Rolekeel - Copyright (c) 2026 Bilal Ahmed Khanzada. Licence: Rolekeel Community Licence 0.4 (provisional, not legally reviewed), not MIT. See LICENSING.md.
# SPDX-License-Identifier: LicenseRef-Rolekeel-Community-0.4
"""Which addresses Rolekeel may request. One rule for every way a page or a list can be asked for.

No imports of the rest of the program, so that everything that requests or names an address can use it."""
import ipaddress
import urllib.parse

# Sites that do not allow automated reading (login walls, bot checks, terms). Their addresses are never requested.
# (name used in the address, name shown)
RESTRICTED_SITES = (("linkedin", "LinkedIn"), ("indeed", "Indeed"), ("stepstone", "StepStone"), ("xing", "Xing"),
                    ("glassdoor", "Glassdoor"), ("monster", "Monster"), ("ziprecruiter", "ZipRecruiter"),
                    ("naukri", "Naukri"), ("bayt", "Bayt"), ("jobstreet", "JobStreet"), ("seek", "Seek"),
                    ("reed", "Reed"), ("totaljobs", "Totaljobs"), ("computrabajo", "Computrabajo"),
                    ("rozee", "Rozee"), ("kununu", "kununu"), ("arbeitsagentur", "Bundesagentur fuer Arbeit"),
                    ("smartrecruiters", "SmartRecruiters"), ("lnkd", "LinkedIn"))
_SECOND_LEVEL = {"co", "com", "org", "net", "ac", "gov", "edu"}


def _brand(host):
    labels = host.lower().strip(".").split(".")
    if len(labels) >= 3 and labels[-2] in _SECOND_LEVEL and len(labels[-1]) == 2:
        return labels[-3]
    return labels[-2] if len(labels) >= 2 else labels[0]


def source_of(url):
    """-> {"name", "restricted"} for an address. A restricted site is one Rolekeel never requests."""
    try:
        host = (urllib.parse.urlsplit(str(url or "")).hostname or "").lower()
    except ValueError:
        host = ""
    if not host:
        return {"name": "", "restricted": False}
    brand = _brand(host)
    for key, name in RESTRICTED_SITES:
        if brand == key or key == "lnkd" and host == "lnkd.in":
            return {"name": name, "restricted": True}
    return {"name": host[4:] if host.startswith("www.") else host, "restricted": False}


def refusal(url):
    """Why Rolekeel does not request this address -> one sentence, or "" when it may (robots.txt is asked separately).
    Nothing is looked up or requested."""
    try:
        parts = urllib.parse.urlsplit(str(url or "").strip())
        host = (parts.hostname or "").lower().rstrip(".")
    except ValueError:
        parts, host = None, ""
    if parts is None or parts.scheme != "https" or not host or "." not in host and ":" not in host:
        return "Give the page's https address, or paste its text instead."
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and not address.is_global or host.endswith((".local", ".localhost", ".internal")):
        return "That address is on your own network. Paste the posting's text instead."
    found = source_of(f"https://{host}/")
    if found["restricted"]:
        return (f"{found['name']} does not allow automated reading, so Rolekeel does not request its pages. Copy the "
                "posting's text and paste it, or save the page and import the file.")
    return ""
