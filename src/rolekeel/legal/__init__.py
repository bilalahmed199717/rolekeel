"""The texts of the licence screen: the draft licence, the earlier MIT licence and the notices."""
from importlib import resources

STATUS = ("DRAFT - NOT LEGALLY REVIEWED. The Rolekeel Community Licence 0.4-draft below "
          "is a proposal, is not in force and grants nothing yet. It is source-available, not open source. "
          "Rolekeel up to commit 8e7b8e3 and version 0.1.0 was published under the MIT Licence, which stays in force; "
          "later work is not MIT.")
DOCUMENTS = (("Rolekeel Community Licence 0.4-draft (DRAFT, not in force)", "COMMUNITY-LICENCE-0.4-DRAFT.txt"),
             ("MIT Licence for earlier versions (up to commit 8e7b8e3, v0.1.0)", "MIT-earlier-versions.txt"),
             ("Third-party notices", "THIRD_PARTY_NOTICES.txt"))


def about():
    folder = resources.files(__name__)
    return {"status": STATUS, "documents": [
        {"title": title, "text": folder.joinpath(name).read_text(encoding="utf-8")} for title, name in DOCUMENTS]}
