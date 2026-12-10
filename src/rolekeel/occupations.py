"""Occupation families read from a job title, which families are next to each other, and how senior a title is.

Hand-written English and German word stems (stems match inside German compounds; gender endings do not matter because
nothing is anchored at the end of a word). No data files and no model. A title that matches nothing has no family:
that means "not recognised", never "unrelated". Nothing here has any part in eligibility.
"""
import re


def _family(words, exact=""):
    """`words` match anywhere, in any case; `exact` only as written, as a whole word (IT, BI, HR)."""
    return re.compile(f"(?i:{words})" + (rf"|(?<![\w-])(?:{exact})(?![\w])" if exact else ""))


SOFTWARE, DATA, IT_OPS = "software development", "data and analytics", "IT operations and support"
CUSTOMER, SALES, MARKETING = "customer service and success", "sales", "marketing and communication"
DESIGN, BUSINESS, OPERATIONS = "design and media", "business analysis and consulting", "operations"
FINANCE, HR, OFFICE = "finance and accounting", "human resources", "office and administration"
LOGISTICS, DRIVING = "logistics and warehouse", "driving and delivery"
MECHANICAL, ELECTRICAL = "mechanics and maintenance", "electrical and electronics"
BUILDING, CONSTRUCTION = "heating and building services", "construction and engineering"
QUALITY, HEALTH, EDUCATION, LAW = "quality inspection and assurance", "health and care", "education", "law"
HOSPITALITY, RETAIL = "hospitality and cleaning", "retail"
SCIENCE, SPORT, SECURITY = "science and research", "sport and fitness", "guarding and security services"

FAMILIES = {
    SOFTWARE: _family(
        r"software|developer|entwickl(?:er|ung)(?!\w*(?:smöglich|sgespräch))|programm(?:er|ier)|full[- ]?stack|"
        r"back[- ]?end\b|front[- ]?end\b|\bweb[- ]?(?:developer|development|entwickl)|informatik|informatics|"
        r"computer science|computer engineering|fachinformatik|anwendungsentwickl|\bjava\b|\bpython\b|javascript|"
        r"typescript|quality assurance engineer|test(?:ing)? engineer|softwaretest|unit testing|"
        r"\brest apis?\b|information systems", r"QA|C\+\+|C#|IT"),
    DATA: _family(
        r"\bdata\b(?![- ]entry)|\bdaten(?:analy|bank|wissen|ingen|manage)|analytics|machine[- ]learning|\bstatisti|"
        r"business intelligence|power ?bi|\btableau\b|\bsql\b|\bpandas\b|scikit|reporting|\betl\b|dashboard",
        r"BI|AI|KI|ML"),
    IT_OPS: _family(
        r"devops|system(?:s )?administrat|systemadministrat|it[- ]administrat|systemintegration|netzwerk|"
        r"network (?:engineer|admin)|cyber|it[- ]security|security engineer|information security|site reliability|"
        r"\bcloud\b|information technology|\bkubernetes\b|\bdocker\b|\blinux\b|\baws\b|active directory|\bpowershell\b|"
        r"\berp\b|it[- ]support|it[- ]service|help ?desk|service ?desk|technical support|"
        r"techn\w*[- ](?:\w+[- ])?support|techn(?:ischer?|\.)[- ]support|application support|desktop support|"
        r"it[- ]system(?:kaufmann|elektronik|betreu)|1st[- ]level|2nd[- ]level|ticketing", r"SRE"),
    CUSTOMER: _family(
        r"customer (?:service|support|success|care|experience)|client (?:success|service)|"
        r"kunden(?:service|betreu|support|dienst|berat)|call ?cent|contact cent|\bzendesk\b|\bintercom\b|"
        r"support (?:engineer|specialist|agent|advisor|representative)"),
    SALES: _family(
        r"\bsales\b|vertrieb|account (?:executive|manager\b)|key account|business development|akquise|"
        r"telesales|telefonverkauf", r"SDR|BDR"),
    MARKETING: _family(
        r"marketing|\bseo\b|social[- ]media|content[- ]?(?:manage|creat|market|writ|strateg|produc)|\bbrand\b|"
        r"redaktion|redakteur|(?<!tele)communications?\b|"
        r"(?<!tele)kommunikation(?!s(?:elektron|technik))|public relations|journalis|copywrit|\bcampaign|"
        r"event(?:s\b|[- ]?manage| organi[sz])|market research|marktforschung", r"PR"),
    DESIGN: _family(
        r"designer|grafik|graphic|\bux\b|ui/ux|video(?:produ|schnitt| editor)|fotograf|photograph|mediengestalt|"
        r"illustrat|animator|\b3d artist|\barchitekt(?:in)?\b|interior design"),
    BUSINESS: _family(
        r"business[- ](?:analy|informatics|administration|process|intelligence)|wirtschaftsinformatik|betriebswirt|"
        r"\bbwl\b|unternehmensberat|it[- ](?:consult|berat)|process (?:analy|manage)|prozess(?:manage|analy|optimier)|"
        r"requirements (?:analy|engineer)|anforderungsmanage|\beconomics\b|volkswirtschaft"),
    OPERATIONS: _family(r"\boperations\b|process improvement|betriebsorganisation"),
    FINANCE: _family(
        r"financ|finanz|accounting|accountant|accounts (?:payable|receivable)|general ledger|buchhalt|"
        r"rechnungswesen|controll(?:er|ing)|\bsteuer(?:berat|fach|recht)|\btax\b|\baudit|payroll|lohnabrechn|treasury|"
        r"versicherung|insurance|\bbank(?:ing|kauf)|underwrit"),
    HR: _family(
        r"human resources|recruit|rekrutier|talent (?:acquisition|specialist|partner|manage)|"
        r"personal(?:wesen|referent|sachbearbeit|abteilung|disponent|berat|entwickl|manage)|"
        r"\bpeople (?:operations|partner|advisor|manage|and culture|& culture)", r"HR"),
    OFFICE: _family(
        r"sachbearbeit|office (?:assist|manage|admin)|büro(?:kauf|assist|manage|kraft)|datenerfass|data[- ]entry|"
        r"assistenz|administrative|administration\b|verwaltung|sekretär|secretar|receptionist|empfang"),
    LOGISTICS: _family(
        r"logistic|logistik|supply chain|\blager(?:ist|mitarbeit|helf|fach|\b)|warehouse|fulfil?lment|kommission|"
        r"order picking|forklift|stapler|procurement|\beinkauf|purchasing|\bstock\b|inventory|"
        r"(?<!personal)disponent|spedition|versandmitarbeit"),
    DRIVING: _family(r"\bfahrer(?:in)?\b|\bdriver\b|kurier|courier|zusteller|lieferfahr|\bchauffeur"),
    MECHANICAL: _family(
        r"mechanik|\bmechanic|mechatron|instandhalt|wartungs|maintenance (?:technician|mechanic|engineer)|"
        r"industrial maintenance|machine (?:repair|operator|setter)|maschinen(?:bedien|führ|einricht)|assembly|"
        r"assembler|montage|monteur|schlosser|schweiß|\bweld|zerspan|\bcnc\b|hydraulic|hydraulik|pneumati|"
        r"mechanical engineer|maschinenbau"),
    ELECTRICAL: _family(
        r"elektrik|elektronik|elektrotechni|electrician|electrical|electronics|photovoltaik|\bsolar"),
    BUILDING: _family(
        r"\bshk\b|heizung|sanitär|klimatechnik|kältetechnik|wärmepump|plumb|\bhvac\b|versorgungstechnik|"
        r"haustechnik|facility (?:technician|engineer)|hausmeister"),
    CONSTRUCTION: _family(
        r"anlagenbau|anlagenplan|anlagentechnik|verfahrenstechnik|energieanlag|windenergie|windpark|kraftwerk|"
        r"erneuerbare[n]? energie|bauingenieur|bauleit|baustelle|hochbau|tiefbau|(?<!\w)ingenieur|konstrukteur|"
        r"(?:civil|process|structural|chemical|manufacturing) engineer|pipeline integrity|installateur|"
        r"\bconstruction\b|maurer|zimmerer|dachdecker"),
    QUALITY: _family(
        r"quality|qualitäts|prüftechni|\bprüfer\b|prüffeld|inspector|inspection"),
    HEALTH: _family(
        r"pflege(?:fach|kraft|helf|dienst|r\b)|(?<=in der )pflege|\bnurs(?:e|ing)\b|krankenpfleg|\barzt\b|ärztin|"
        r"medizinische[rn]? fachangestellt|therapeut|apothek|pharmazeut|\bcaregiver\b|physician|\bdental|zahnmed"),
    EDUCATION: _family(r"teacher|teaching|lehrer|lehrkraft|\btutor|erzieher|pädagog|nachhilfe|dozent|kindergarten|"
                       r"\bkita\b|lecturer"),
    LAW: _family(r"\blegal\b|jurist|\bjura\b|rechtswissenschaft|rechtsanw|\bcounsel\b|paralegal|\blaw(?:yer)?\b"),
    HOSPITALITY: _family(r"gastronom|\bkoch\b|\bköchin|\bküche|kellner|barista|waiter|waitress|chef de\b|(?:head|sous|pastry)[- ]chef|^chef\b|bartender|"
                         r"housekeeping|reinigung|\bcleaner\b|hotelfach|restaurant"),
    RETAIL: _family(r"verkäufer|kassierer|\bcashier\b|\bretail\b|store (?:manager|associate)|filial|shop assistant|"
                    r"einzelhandel"),
    SCIENCE: _family(r"\bchemi(?:st\b|ker|elaborant)|\bbiolog|\bphysik|physicist|laborant|laboratory|"
                     r"wissenschaftliche[rn]? mitarbeit|research (?:scientist|associate|assistant)"),
    SPORT: _family(r"\bfitness|\bsport|personal trainer|\byoga\b"),
    SECURITY: _family(r"security (?:guard|officer)|sicherheits(?:mitarbeit|dienst)|\bwachschutz|objektschutz"),
}

# a title naming the first drops the others: they only describe where or how the work is done
_OVERRIDES = (
    (HEALTH, (QUALITY, OFFICE, HOSPITALITY)),
    (EDUCATION, (QUALITY, OFFICE)),
    (BUILDING, (MECHANICAL, CUSTOMER)),
    (SOFTWARE, (QUALITY,)),
    (FINANCE, (OPERATIONS,)),
    (HR, (OPERATIONS,)),
    (SALES, (OPERATIONS,)),
    (SECURITY, (IT_OPS,)),
    (MECHANICAL, (CUSTOMER,)),
    (IT_OPS, (OFFICE,)),
    (BUSINESS, (OFFICE,)),
)

# families an employer could reasonably hire across; everything else is another occupation
_NEIGHBOURS = (
    (SOFTWARE, DATA), (SOFTWARE, IT_OPS), (SOFTWARE, BUSINESS),
    (DATA, IT_OPS), (DATA, BUSINESS), (DATA, FINANCE), (DATA, SCIENCE),
    (IT_OPS, CUSTOMER), (IT_OPS, BUSINESS),
    (BUSINESS, FINANCE), (BUSINESS, OPERATIONS), (BUSINESS, MARKETING),
    (OPERATIONS, CUSTOMER), (OPERATIONS, LOGISTICS), (OPERATIONS, OFFICE), (OPERATIONS, SALES), (OPERATIONS, HR),
    (CUSTOMER, SALES), (CUSTOMER, OFFICE),
    (SALES, MARKETING), (SALES, RETAIL),
    (MARKETING, DESIGN),
    (HR, OFFICE), (HR, LAW), (FINANCE, OFFICE),
    (LOGISTICS, OFFICE), (LOGISTICS, DRIVING),
    (MECHANICAL, ELECTRICAL), (MECHANICAL, BUILDING), (MECHANICAL, QUALITY), (MECHANICAL, CONSTRUCTION),
    (ELECTRICAL, BUILDING), (ELECTRICAL, CONSTRUCTION), (BUILDING, CONSTRUCTION),
    (CONSTRUCTION, SCIENCE), (RETAIL, HOSPITALITY),
)

_GENDER = re.compile(r"\((?:[mwfdx]\s*[/|,]\s*)+[mwfdx]\s*\)|\((?:all genders|gn|mensch)\)|(?<=\w)[:*_]in(?:nen)?\b",
                     re.I)


def clean_title(title):
    """The title without its gender markers."""
    return _GENDER.sub("", str(title or ""))


def families(text):
    """-> the families a title (or any short phrase) names."""
    text = clean_title(text)
    found = {name for name, pattern in FAMILIES.items() if pattern.search(text)}
    for name, dropped in _OVERRIDES:
        if name in found:
            found.difference_update(dropped)
    return found


def neighbours(names):
    """Every family next to one of `names`."""
    return {b for a, b in _NEIGHBOURS if a in names} | {a for a, b in _NEIGHBOURS if b in names}


# ---------------------------------------------------------------- seniority

ENTRY, MID, SENIOR, EXECUTIVE = "entry", "mid", "senior", "executive"
_NEEDS = {SENIOR: 4, EXECUTIVE: 7}  # years below which such a title is usually out of reach
_ENTRY = re.compile(r"junior|trainee|werkstudent|working student|praktik|\bintern(?:ship)?\b|studentische|ausbildung|"
                    r"apprentice|\bazubi\b|graduate|entry[- ]level|einstieg|assistant|assistenz", re.I)
_EITHER = re.compile(r"\(senior\)|junior\s*(?:/|or|oder|bis|-)\s*senior|all levels|alle level", re.I)
_EXECUTIVE = re.compile(r"\bhead\b|\bdirector\b|\bprincipal\b|\bchief\b|\bvp\b|(?:abteilungs|bereichs)leit|"
                        r"\bleitung\b|\bengineering manager\b", re.I)
_SENIOR = re.compile(r"\bsenior\b|\bsr\b|\blead\b(?![- ]gen)|\bstaff\b|teamlead|team lead|(?<!beg)(?<!halb)leiter(?:in)?\b", re.I)


def seniority(title):
    """-> entry | mid | senior | executive, from the title's own words. A plain "Manager" is a job, not a level."""
    title = clean_title(title)
    if _EITHER.search(title):
        return MID
    # "Ausbildungsleiter" and "Assistant Director" lead; "Assistant to the Head of" does not
    if _ENTRY.search(title) and not re.search(r"(?:ausbildungs|trainee)leit|assistant director", title, re.I):
        return ENTRY
    if _EXECUTIVE.search(title):
        return EXECUTIVE
    return SENIOR if _SENIOR.search(title) else MID


def seniority_gap(title, years):
    """How many years short of the title's level you are; 0 when your years are not recorded."""
    if years is None:
        return 0
    return max(0.0, _NEEDS.get(seniority(title), 0) - float(years))
