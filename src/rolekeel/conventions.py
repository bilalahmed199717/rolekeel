"""Regional document conventions, as data: what a CV and a cover letter customarily look like where the job is.

A region sets the paper, the date and number forms, the spelling the Word proofing uses, whether a photo, a date of
birth, a marital status or a nationality is customary, the order of sections, the usual length, the salutation and the
closing. It never adds anything about you: where something personal is customary, Rolekeel says so and leaves it to you.

Every region lists `verified`: the fields read on a named page (see `sources`). Everything else is "customary,
check": general knowledge or a secondary source, so look at a current local guide before relying on it. Money and
long dates were compared with CLDR (Babel 2.19) when this was written.

Country codes map to a region; the language of the document is chosen separately (a Swiss CV may be German, French or
Italian), and so is the profession.
"""
import re

LEAVE_OUT, OPTIONAL, CUSTOMARY = "leave_out", "optional", "customary"
LEVEL_TEXT = {LEAVE_OUT: "is normally left out", OPTIONAL: "is optional", CUSTOMARY: "is customary"}
ITEMS = (("photo", "a photo"), ("dob", "a date of birth"), ("marital", "marital status"), ("nationality", "nationality"))
ORDER = ("summary", "skill", "employment", "project", "education", "qualification", "language", "other")
ORDER_DE = ("summary", "employment", "project", "education", "qualification", "skill", "language", "other")
ORDER_FR = ("summary", "employment", "education", "project", "qualification", "skill", "language", "other")
ORDER_EU = ("summary", "employment", "project", "education", "qualification", "skill", "language", "other")
JAPAN_NOTE = ("A Japanese application is a fixed form (rirekisho) plus a work history (shokumu keirekisho). Rolekeel "
              "writes a one-column CV, which suits foreign companies in Japan; it cannot fill the rirekisho grid.")


def _region(label, countries, languages, spelling, **kw):
    base = {"label": label, "countries": tuple(countries.split()), "languages": tuple(languages.split()),
            "spelling": spelling, "paper": "a4", "document": "CV", "letter_date": "dmy",
            "money": "en-INT", "photo": LEAVE_OUT, "dob": LEAVE_OUT, "marital": LEAVE_OUT, "nationality": LEAVE_OUT,
            "pages": (1, 2), "order": ORDER, "form": "", "notes": [], "verified": frozenset(), "sources": [],
            "hello": {}, "bye": {}}
    base.update(kw)
    return base


_A = "https://www.jobbank.gc.ca/findajob/resources/write-good-resume"
_B = "https://www.dundee.ac.uk/guides/cv-writing-guidance-international-students"
_C = "https://www.swissinfo.ch/eng/moving-abroad/from-cv-to-interviewhow-to-appy-for-a-job-abroad/88384930"
_EN_UK = {"en": "Dear Sir or Madam,"}
_FAITH = {"en": "Yours faithfully,"}

REGIONS = {
    "US": _region("United States", "US", "en", "en-US", paper="letter", document="Resume", letter_date="mdy",
                  money="en-US", pages=(1, 2), verified=frozenset({"photo", "dob"}), sources=[_C],
                  hello={"en": "Dear Hiring Manager,"}, bye={"en": "Sincerely,"},
                  notes=["A resume is one page for early careers and up to two for experienced people; a CV is "
                         "the longer academic or medical document."]),
    "CA": _region("Canada", "CA", "en fr", "en-CA", paper="letter", document="Resume", letter_date="mdy",
                  money="en-CA", pages=(1, 2), verified=frozenset({"photo", "marital", "dob", "pages"}), sources=[_A, _C],
                  hello={"en": "Dear Hiring Manager,", "fr": "Madame, Monsieur,"},
                  bye={"en": "Sincerely,", "fr": "Cordialement,"},
                  notes=["Never include a Social Insurance Number. References are kept on a separate sheet and given on "
                         "request. In Quebec, French is the usual language of the document; a French letter says \"entrevue\" "
                         "where France says \"entretien\" (customary, check)."]),
    "GB": _region("United Kingdom", "GB", "en", "en-GB", money="en-GB", pages=(1, 2),
                  verified=frozenset({"photo", "pages"}), sources=[_B], hello=_EN_UK, bye=_FAITH,
                  notes=["Do not title the document \"Curriculum Vitae\"; a line \"References available on request\" is "
                         "enough unless the advert asks for referees.",
                         "With a named recipient: \"Dear Ms Smith,\" and \"Yours sincerely,\"."]),
    "IE": _region("Ireland", "IE", "en", "en-IE", money="en-IE", pages=(2, 2), hello=_EN_UK, bye=_FAITH,
                  notes=["Referees (often two) are named at the end or given on request."]),
    "AU": _region("Australia", "AU NZ", "en", "en-AU", document="Resume", money="en-AU", pages=(2, 3),
                  hello={"en": "Dear Hiring Manager,"}, bye={"en": "Yours sincerely,"},
                  notes=["Government jobs usually want a separate statement addressing each selection criterion; "
                         "Rolekeel does not write that for you. Referees are given on request or at a later stage.",
                         "Sources disagree on length (two pages up to four): follow the employer's instruction."]),
    "DE": _region("Germany", "DE", "de en", "en-GB", document="Lebenslauf", letter_date="dmy_dot",
                  money="de-DE", pages=(2, 2), photo=OPTIONAL, dob=OPTIONAL, marital=OPTIONAL, nationality=OPTIONAL,
                  order=ORDER_DE, form="DIN 5008", verified=frozenset({"money", "letter_date"}), sources=[_C],
                  notes=["The letter opens with the neutral \"Guten Tag,\" (Rolekeel's choice); many employers still expect "
                         "\"Sehr geehrte Damen und Herren,\" when no name is known: change that line in Word if you prefer "
                         "it. A photo is usual but not required; a date of birth is increasingly left out (AGG). Place, date "
                         "and signature at the end of the Lebenslauf are traditional. Package: Anschreiben, Lebenslauf, "
                         "then certificates (Zeugnisse)."]),
    "AT": _region("Austria", "AT", "de en", "en-GB", document="Lebenslauf", letter_date="dmy_dot",
                  money="de-AT", pages=(1, 2), photo=CUSTOMARY, dob=CUSTOMARY, marital=OPTIONAL, nationality=OPTIONAL,
                  order=ORDER_DE, form="ÖNORM A 1080", verified=frozenset({"money", "letter_date"}),
                  notes=["Academic titles (Mag., DI, Dr.) are used in the salutation when you know them. Sources "
                         "disagree on whether a photo is expected."]),
    "CH": _region("Switzerland", "CH LI", "de fr it en", "en-GB", document="Lebenslauf",
                  letter_date="dmy_dot", money="de-CH", pages=(2, 3), photo=CUSTOMARY, dob=CUSTOMARY, marital=OPTIONAL,
                  nationality=CUSTOMARY, order=ORDER_DE, verified=frozenset({"photo", "dob", "marital", "money"}),
                  sources=[_C], hello={"fr": "Madame, Monsieur,", "it": "Gentili signore e signori,"},
                  bye={"de": "Freundliche Grüsse", "fr": "Veuillez agréer, Madame, Monsieur, mes salutations distinguées.",
                       "it": "Cordiali saluti,"},
                  notes=["Swiss German writes \"ss\" where Germany writes \"ß\". Nationality or work permit (B, C, L, G) "
                         "is usually stated. The language follows the vacancy (German, French or Italian). Work "
                         "references (Arbeitszeugnisse) are enclosed."]),
    "FR": _region("France", "FR MC LU", "fr en", "en-GB", document="CV", letter_date="dmy",
                  money="fr-FR", pages=(1, 2), photo=OPTIONAL, dob=OPTIONAL, marital=LEAVE_OUT, nationality=OPTIONAL,
                  order=ORDER_FR, verified=frozenset({"money", "letter_date"}),
                  hello={"fr": "Madame, Monsieur,"},
                  bye={"fr": "Je vous prie d'agréer, Madame, Monsieur, l'expression de mes salutations distinguées."},
                  notes=["One page is the norm early in a career. A photo is common but cannot be required by an employer. "
                         "A short title line under the name and a hobbies line (centres d'intérêt) are customary."]),
    "ES": _region("Spain", "ES AD", "es en", "en-GB", document="Currículum vitae", letter_date="es",
                  money="es-ES", pages=(1, 2), photo=OPTIONAL, dob=OPTIONAL, marital=LEAVE_OUT, nationality=OPTIONAL,
                  order=ORDER_EU, verified=frozenset({"letter_date"}),
                  hello={"es": "Estimados señores:"}, bye={"es": "Atentamente,"},
                  notes=["Public-sector applications often use the Europass format."]),
    "LATAM": _region("Latin America (Spanish-speaking)", "MX AR CO CL PE UY EC VE BO PY CR PA GT DO", "es en", "en-US",
                     document="Currículum vitae", letter_date="es", money="es-MX", paper="letter",
                     pages=(1, 2), photo=OPTIONAL, dob=OPTIONAL, marital=OPTIONAL, nationality=OPTIONAL, order=ORDER_EU,
                     hello={"es": "Estimados señores:"}, bye={"es": "Atentamente,"},
                     notes=["Customs differ by country (Mexico, Colombia and Peru are more traditional than Argentina "
                            "and Chile). The letter uses the Latin American fixed phrases (\"postulación\", \"calificaciones\"); "
                            "regional wording within Latin America (Mexico, Argentina, Colombia ...) is not told apart "
                            "(customary, check). Do not put a national ID number (CURP, RUT, DNI, cédula) on a CV unless a form "
                            "asks for it. Letter paper is usual in Mexico and Chile; A4 in Argentina."]),
    "BR": _region("Brazil", "BR", "pt en", "en-US", document="Currículo", letter_date="es",
                  money="pt-BR", pages=(1, 2), photo=OPTIONAL, dob=OPTIONAL, marital=OPTIONAL, nationality=OPTIONAL,
                  order=ORDER_EU, hello={"pt": "Prezados senhores,"}, bye={"pt": "Atenciosamente,"},
                  verified=frozenset({"money"}),
                  notes=["Portuguese in Portugal (PT) differs in spelling and phrasing from Brazilian Portuguese: a letter here "
                         "uses the Brazilian fixed phrases (\"Venho me candidatar\", \"trajetória\", \"idiomas\"); your "
                         "own lines stay as you wrote them. The phrases are customary usage, not read from a named "
                         "source: check them (customary, check)."]),
    "PT": _region("Portugal", "PT", "pt en", "en-GB", document="Curriculum vitae", letter_date="es",
                  money="pt-PT", pages=(1, 2), photo=OPTIONAL, dob=OPTIONAL, marital=LEAVE_OUT, nationality=OPTIONAL,
                  order=ORDER_EU, hello={"pt": "Exmos. Senhores,"}, bye={"pt": "Com os melhores cumprimentos,"},
                  notes=["A letter here uses the European Portuguese fixed phrases (\"Venho candidatar-me\", \"percurso\", "
                         "\"línguas\"); your own lines stay as you wrote them. Customary usage, not read from a named "
                         "source (customary, check)."]),
    "IT": _region("Italy", "IT SM VA", "it en", "en-GB", document="Curriculum vitae", letter_date="dmy",
                  money="it-IT", pages=(2, 2), photo=OPTIONAL, dob=OPTIONAL, marital=LEAVE_OUT, nationality=OPTIONAL,
                  order=ORDER_EU, hello={"it": "Gentili signori,"}, bye={"it": "Cordiali saluti,"},
                  notes=["An Italian CV usually carries the consent line for personal data processing (GDPR); that is a "
                         "declaration, so Rolekeel leaves it for you to add."]),
    "NL": _region("Netherlands", "NL BE", "nl en", "en-GB", document="CV", letter_date="dmy",
                  money="nl-NL", pages=(2, 2), photo=OPTIONAL, dob=LEAVE_OUT, marital=LEAVE_OUT, nationality=OPTIONAL,
                  order=ORDER_EU, verified=frozenset({"money", "letter_date"}),
                  hello={"nl": "Geachte heer/mevrouw,", "en": "Dear Sir or Madam,"},
                  bye={"nl": "Met vriendelijke groet,", "en": "Yours faithfully,"},
                  notes=["The cover letter is the motivatiebrief, about one page."]),
    "NORDIC": _region("Nordic countries (Sweden, Norway, Denmark, Finland)", "SE NO DK FI IS", "en", "en-GB",
                      document="CV", letter_date="dmy", money="sv-SE", pages=(2, 2), photo=OPTIONAL,
                      dob=OPTIONAL, marital=LEAVE_OUT, nationality=OPTIONAL, order=ORDER_EU,
                      hello={"en": "Dear Hiring Manager,"}, bye={"en": "Kind regards,"},
                      notes=["Fixed phrases for the local languages (Swedish, Norwegian, Danish, Finnish) are not built "
                             "in: the letter is written in English, or in a language you choose from the list. Money "
                             "follows the country (SEK, NOK, DKK, EUR); the Swedish form is the default shown."]),
    "GULF": _region("Gulf states (UAE, Saudi Arabia, Qatar, Kuwait, Bahrain, Oman)", "AE SA QA KW BH OM", "en", "en-GB",
                    money="en-AE", pages=(2, 3), photo=OPTIONAL, dob=OPTIONAL, marital=OPTIONAL, nationality=CUSTOMARY,
                    hello={"en": "Dear Hiring Manager,"}, bye={"en": "Yours sincerely,"},
                    notes=["Nationality and visa or residency status (for example: employment visa, transferable) are "
                           "normally stated; Rolekeel adds them only if you record them. An Arabic version needs "
                           "right-to-left layout, which this writer does not do."]),
    "IN": _region("India", "IN", "en", "en-IN", document="CV", letter_date="dmy", money="en-IN", pages=(1, 2),
                  photo=OPTIONAL, dob=CUSTOMARY, marital=OPTIONAL, nationality=OPTIONAL,
                  hello={"en": "Dear Sir or Madam,"}, bye={"en": "Yours faithfully,"},
                  notes=["Traditional CVs end with a \"Declaration\" line, place, date and signature. That is a legal "
                         "statement in your name, so Rolekeel never writes it; add it yourself if the employer expects it.",
                         "Money uses lakh grouping (12,34,567)."]),
    "PK": _region("Pakistan", "PK", "en", "en-GB", document="CV", letter_date="dmy", money="en-PK", pages=(1, 2),
                  photo=CUSTOMARY, dob=CUSTOMARY, marital=OPTIONAL, nationality=CUSTOMARY,
                  hello={"en": "Dear Sir or Madam,"}, bye={"en": "Yours faithfully,"},
                  notes=["Two named referees are common. Do not put the CNIC number on a CV unless a form asks for it."]),
    "ZA": _region("South Africa", "ZA", "en", "en-ZA", money="en-ZA", pages=(2, 3), photo=OPTIONAL, dob=OPTIONAL,
                  marital=LEAVE_OUT, nationality=OPTIONAL, hello={"en": "Dear Sir or Madam,"},
                  bye={"en": "Yours faithfully,"},
                  notes=["Two or three named referees are common. Give the ID number only if a form asks for it."]),
    "SG": _region("Singapore", "SG", "en", "en-SG", document="Resume", money="en-SG", pages=(1, 2), photo=OPTIONAL,
                  dob=OPTIONAL, marital=LEAVE_OUT, nationality=CUSTOMARY, hello={"en": "Dear Hiring Manager,"},
                  bye={"en": "Yours sincerely,"},
                  notes=["Citizenship, permanent residence or pass type is usually stated; Rolekeel adds it only if you "
                         "record it."]),
    "JP": _region("Japan", "JP", "en", "en-US", document="Rirekisho / Shokumu keirekisho", money="ja-JP", pages=(1, 2),
                  photo=CUSTOMARY, dob=CUSTOMARY, marital=OPTIONAL, nationality=CUSTOMARY, letter_date="dmy",
                  hello={"en": "Dear Hiring Manager,"}, bye={"en": "Yours sincerely,"}, notes=[JAPAN_NOTE]),
    "INT": _region("No country chosen (neutral)", "", "en", "en-GB", money="en-INT", pages=(1, 2),
                   hello={"en": "Dear Hiring Team,"}, bye={"en": "Kind regards,"},
                   notes=["No target country is set. A neutral English form with A4 paper is used; pick a country on the "
                          "application to follow its conventions."]),
}
COUNTRY_REGION = {code: key for key, r in REGIONS.items() for code in r["countries"]}
# the currency a country pays in, for the default of the salary form
CURRENCY = {"US": "USD", "CA": "CAD", "GB": "GBP", "IE": "EUR", "AU": "AUD", "NZ": "NZD", "DE": "EUR", "AT": "EUR",
            "CH": "CHF", "LI": "CHF", "FR": "EUR", "ES": "EUR", "PT": "EUR", "IT": "EUR", "NL": "EUR", "BE": "EUR",
            "LU": "EUR", "FI": "EUR", "SE": "SEK", "NO": "NOK", "DK": "DKK", "MX": "MXN", "AR": "ARS", "CO": "COP",
            "CL": "CLP", "PE": "PEN", "BR": "BRL", "AE": "AED", "SA": "SAR", "QA": "QAR", "KW": "KWD", "IN": "INR",
            "PK": "PKR", "ZA": "ZAR", "SG": "SGD", "JP": "JPY"}
# money form by country where the region's own is not right (the Nordics, Switzerland's languages)
COUNTRY_MONEY = {"NO": "nb-NO", "DK": "da-DK", "FI": "fi-FI", "SE": "sv-SE", "AR": "es-AR", "CO": "es-CO", "CL": "es-CL",
                 "SA": "en-SA", "QA": "en-QA", "NZ": "en-NZ", "LU": "fr-FR", "BE": "nl-NL"}
LANGUAGE_MONEY = {("CH", "fr"): "fr-CH", ("CH", "it"): "it-CH", ("CA", "fr"): "fr-CA"}

PROFESSIONS = {
    "": {"label": "General", "order": None, "headings": {}},
    "general": {"label": "General (no profession sections)", "order": None, "headings": {}},
    "tech": {"label": "Software, data and engineering", "order": ("summary", "skill", "employment", "project", "education",
             "qualification", "language", "other"), "headings": {"qualification": "Certifications"}},
    "health": {"label": "Health and care (registered or student)",
               "order": ("summary", "registration", "education", "employment", "project", "qualification", "skill",
                         "language", "other"),
               "headings": {"employment": "Clinical experience", "project": "Clinical placements",
                            "qualification": "Training and certificates", "registration": "Professional registration"},
               "hint": "Record your registration or licence (body and number) as a qualification; it is shown first."},
    "trades": {"label": "Skilled trades and operations",
               "order": ("summary", "registration", "employment", "qualification", "skill", "education", "project",
                         "language", "other"),
               "headings": {"registration": "Licences and tickets", "qualification": "Certificates and training",
                            "skill": "Equipment and skills"},
               "hint": "Record each licence or ticket (driving class, forklift, electrical licence) as a qualification."},
    "education": {"label": "Teaching and education",
                  "order": ("summary", "registration", "education", "employment", "qualification", "skill", "project",
                            "language", "other"),
                  "headings": {"employment": "Teaching experience", "registration": "Registration and clearances",
                               "project": "Curriculum and school projects"},
                  "hint": "Record your teaching registration or certificate as a qualification."},
    "creative": {"label": "Creative and design",
                 "order": ("summary", "project", "employment", "skill", "education", "qualification", "language", "other"),
                 "headings": {"project": "Selected work", "other": "Exhibitions, awards and publications"},
                 "hint": "Put the address of your portfolio in your contact details or as the first line of a project."},
    "public": {"label": "Public sector",
               "order": ("summary", "employment", "education", "registration", "qualification", "skill", "language", "other"),
               "headings": {"registration": "Clearances and registrations"},
               "hint": "Many public jobs ask for a separate statement per selection criterion; write that yourself."},
    "academic": {"label": "Research and academia",
                 "order": ("summary", "education", "employment", "project", "registration", "qualification", "skill",
                           "language", "other"),
                 "headings": {"employment": "Academic and research experience", "project": "Research projects",
                              "other": "Publications and presentations", "registration": "Registrations and memberships"},
                 "hint": "Record each publication as an \"other\" fact, one line each, in the citation style you use."},
}
REGISTRATION = re.compile(
    r"\b(regist\w*|licen[cs]\w*|licen[çc]a\w*|licenz\w*|lizenz\w*|approbation|berufserlaubnis|zulassung\w*|colegiad\w*|matr[ií]cula|"
    r"nmc|gmc|gphc|hcpc|hpcsa|ahpra|pmdc|pnc|pmc|prc|ticket|working with children|wwcc|dbs|qts|"
    r"teaching (?:licen|cert)\w*|teacher (?:licen|cert|regist)\w*|lpt|red seal|security clearance|clearance|"
    r"class [a-e]\b|forklift|f[üu]hrerschein|permiso de conducir|habilita\w*|abilitazione|iscrizione|inscription|"
    r"inscripci[oó]n|inscri[cç][aã]o|bevoegdheid|bigregistratie|board certif\w*|practising certificate|practicing certificate|"
    r"chartered|bar admission|rn|rm|lpn|lvn|np)\b", re.I)
# Job titles by profession, in the languages of the language packs (English, German, French, Spanish, Portuguese,
# Italian, Dutch) and the usual titles elsewhere. A fragment may begin inside a compound ("Krankenpfleger").
PROFESSION_TITLES = {
    "health": r"nurs(?!ery)|midwi|enfermeir|enfermer|infirmi|infermier|krankenpfleg|pflegefach|pflegekraft|pflegehelf|gesundheits[- ]und|hebamme|sage-femme|"
              r"matr[oó]n|parteira|ostetric|verloskundige|verpleegkundig|physician|\bdoctor\b|\bgp\b|surgeon|\barzt\b|"
              r"[äa]rztin|m[eé]decin|m[eé]dic[oa]\b|\bmedico\b|\bartsen?\b|huisarts|dentist|zahnarzt|zahn[äa]rztin|"
              r"tandarts|pharmac|apothek|farmac|physiotherap|physio\b|fisioterap|kin[eé]sith[eé]rap|fysiotherap|paramedic|"
              r"sanit[äa]ter|ambulancier|radiograph|radiolog|occupational therap|ergotherap|logop[äa]d|speech (?:and language )?"
              r"therap|caregiver|care ?worker|healthcare assistant|aide-soignant|auxiliar de enfermer|t[ée]cnico de enfermagem|"
              r"operatore socio|zorgassistent|veterinar|v[eé]t[eé]rinaire|tierarzt|dierenarts|optic[ia]|optometr|clinical|"
              r"klinik|cl[ií]nic|psycholog|psic[oó]log|psicolog|psychotherap",
    "education": r"teacher|teaching|\blehrer|lehrkraft|p[äa]dagog|erzieher|dozent\b|enseignant|professeur|instituteur|"
                 r"institutrice|[ée]ducateur|[ée]ducatrice|\bprofesor|\bprofessora\b|professor de\b|\bmaestr[oa]\b|docente|educador|"
                 r"insegnante|leraar|lerares|onderwijzer|leerkracht|tutor|teaching assistant|kindergarten|erzieherin|"
                 r"school counsel|headteacher|principal\b|nursery|early years|educator",
    "trades": r"electrician|plumber|carpenter|joiner|welder|mechanic|bricklayer|plasterer|roofer|fitter|machinist|toolmaker|"
              r"\bhvac\b|installer|forklift|\bdriver\b|chauffeur|elektriker|elektroniker|installateur|schwei[ßs]er|schlosser|"
              r"mechaniker|mechatroniker|tischler|schreiner|zimmerer|maurer|dachdecker|monteur|fahrer|[ée]lectricien|plombier|"
              r"soudeur|menuisier|m[ée]canicien|ma[çc]on|couvreur|conducteur|electricista|fontanero|soldador|carpintero|"
              r"mec[áa]nico|alba[ñn]il|conductor|eletricista|canalizador|carpinteiro|mec[âa]nico|pedreiro|motorista|"
              r"elettricista|idraulico|saldatore|falegname|meccanico|muratore|autista|elektricien|loodgieter|lasser|timmerman|"
              r"metselaar|machine operator",
    "tech": r"software|developer|programm|engineer|entwickl|ingenieur|informatik|d[ée]veloppeu|ing[ée]nieur|desarrollador|"
            r"ingenier[oa]|desenvolvedor|engenheir|sviluppator|ingegnere|ontwikkelaar|data scientist|data analyst|devops|"
            r"sysadmin|system administrator|analista de datos|data engineer|web developer|full[- ]?stack|\bqa\b|\bsre\b",
    "creative": r"designer|graphic|illustrat|photograph|copywrit|art director|\bux\b|grafik|fotograf|graphiste|dise[ñn]ador|"
                r"design(?:er)?\b|ontwerper|animator|video editor|videograf|art[ií]stic",
    "public": r"civil servant|public servant|beamte|fonctionnaire|funcionari|funzionari|ambtenaar|policy officer|case officer|"
              r"verwaltung|stadtverwaltung|municipal|council officer",
    "academic": r"researcher|postdoc|post-doc|phd|doctoral|lecturer|\bprofessor\b|wissenschaft|forscher|chercheu|investigador|"
                r"pesquisador|ricercatore|onderzoeker|research (?:fellow|assistant|associate)",
}
_TITLE_RES = {key: re.compile(pattern, re.I) for key, pattern in PROFESSION_TITLES.items()}
# what a fact of each kind is worth as evidence of the profession
_EVIDENCE = {"qualification": 3.0, "other": 1.0, "employment": 2.0, "education": 1.0, "project": 0.5, "summary": 0.5}


def infer_profession(items, vacancy_title=""):
    """The profession key that your facts point to ("health", "education", "trades", "tech", ...) or "" when they do not
    say. Job titles count most, then licences and certificates, then studies; the posting's title only breaks a tie."""
    scores = {}
    for fact in items:
        weight = _EVIDENCE.get(fact.get("kind"), 0)
        if not weight:
            continue
        names = " | ".join(str(fact.get(k) or "") for k in fact if k == "name" or k.startswith("name_"))
        for key, pattern in _TITLE_RES.items():
            if pattern.search(names):
                scores[key] = scores.get(key, 0) + weight
    if not scores:
        return ""
    top = max(scores.values())
    best = [k for k, v in scores.items() if v == top]
    if top < 1:
        return ""
    if len(best) > 1:
        best = [k for k in best if _TITLE_RES[k].search(str(vacancy_title))] or best
    return best[0] if len(best) == 1 else ""


def region_of(country):
    """The region id for a country name or code; "" when it is not known."""
    text = str(country or "").strip()
    if text.upper() in COUNTRY_REGION:
        return COUNTRY_REGION[text.upper()]
    if text.upper() == "UK":
        return "GB"
    for code in _codes_for(text):
        if code in COUNTRY_REGION:
            return COUNTRY_REGION[code]
    return ""


def _codes_for(name):
    from . import wording
    low = name.casefold()
    return [code for code, names in wording._COUNTRIES.items() if low in {n.casefold() for n in names}]


def country_code(country):
    text = str(country or "").strip()
    if re.fullmatch(r"[A-Za-z]{2}", text):
        return "GB" if text.upper() == "UK" else text.upper()
    found = _codes_for(text)
    return found[0] if found else ""


def choose(explicit="", vacancy=None, profile=None):
    """-> (region id, where it came from). Your choice for this application, else the country of the vacancy, else the
    country you want to work in (when it is exactly one), else where you live, else the neutral form."""
    profile = profile or {}
    options = (("you chose it for this application", explicit),
               ("the vacancy's country", (vacancy or {}).get("country")),
               ("the one country you want to work in", next(iter(profile.get("search", {}).get("countries", [])[:1]), "")
                if len(profile.get("search", {}).get("countries", [])) == 1 else ""),
               ("the country you live in", profile.get("location", {}).get("country")))
    for where, value in options:
        found = str(value or "").strip()
        if found.upper() in REGIONS:
            return found.upper(), where
        region = region_of(found)
        if region:
            return region, where
    return "INT", "no country is set"


def get(region):
    return REGIONS.get(str(region or "").upper(), REGIONS["INT"])


def money_locale(region, country="", language=""):
    code = country_code(country)
    return (LANGUAGE_MONEY.get((code, language)) or COUNTRY_MONEY.get(code) or get(region)["money"])


def letter_variant(region, language):
    """The tag of the letter's fixed phrases for a language in a region (see letters.VARIANTS), "" for the base text.

    Portuguese in Brazil is not Portuguese in Portugal, Spanish in Latin America is not Spanish in Spain, and French in
    Canada is not French in France; an English letter in a country whose document is a resume says so."""
    region = str(region or "").upper()
    if language == "pt":
        return "pt-BR" if region == "BR" else "pt-PT"
    if language == "es":
        return "es-419" if region == "LATAM" else "es-ES"
    if language == "fr":
        return "fr-CA" if region == "CA" else ""
    if language == "en" and get(region)["document"] == "Resume":
        return "en-resume"
    return ""


def spelling_tag(region, language):
    """The proofing language Word uses: en-GB, en-US ... for English; the language's own tag otherwise."""
    if language == "en":
        return get(region)["spelling"]
    return {"de": "de-AT" if region == "AT" else "de-CH" if region == "CH" else "de-DE",
            "fr": "fr-CA" if region == "CA" else "fr-CH" if region == "CH" else "fr-FR",
            "es": "es-MX" if region == "LATAM" else "es-ES", "pt": "pt-BR" if region == "BR" else "pt-PT",
            "it": "it-CH" if region == "CH" else "it-IT", "nl": "nl-NL"}.get(language, language)


def advice(region, source="", language="en", shown=()):
    """-> [text]: what is customary here, for you to read. `shown` lists the personal items that your facts contain."""
    r = get(region)
    out = []
    check = lambda key: "" if key in r["verified"] else " (customary, check)"
    for key, noun in ITEMS:
        level = r[key]
        if key in shown:
            if level == LEAVE_OUT:
                out.append(f"{r['label']}: {noun} {LEVEL_TEXT[level]} on a CV{check(key)}. It is in this draft only "
                           "because you recorded it.")
        elif level != LEAVE_OUT and key != "photo":
            out.append(f"{r['label']}: {noun} {LEVEL_TEXT[level]}{check(key)}. Rolekeel adds none; record it "
                       "as a \"personal\" fact if you want it.")
        elif key == "photo" and level != LEAVE_OUT:
            out.append(f"{r['label']}: a photo {LEVEL_TEXT[level]}{check(key)}. Rolekeel never adds one; add it in Word "
                       "yourself if you choose.")
    low, high = r["pages"]
    out.append(f"Usual length in {r['label']}: {low if low == high else f'{low} to {high}'} "
               f"page{'s' if high > 1 else ''}{check('pages')}.")
    out += [f"{r['label']}: {note}" for note in r["notes"]]
    if r["form"]:
        out.append(f"Letter layout here follows {r['form']}; the Word letter uses plain paragraphs, so check the "
                   "address block against it.")
    return out


def estimate_pages(blocks, per_page=46, width=92):
    """A rough page count of a document from its blocks (one-column, 10.5 pt). Word decides the real figure."""
    lines = 0
    for block in blocks:
        text = str(block[1]) + (" " + str(block[2]) if len(block) > 2 else "")
        lines += max(1, -(-len(text) // width)) + (1 if block[0] in ("heading", "subject", "body") else 0)
    return lines / per_page
