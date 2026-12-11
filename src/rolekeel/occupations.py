"""Occupation families read from a job title, which families are next to each other, and how senior a title is.

Hand-written English and German word stems (stems match inside German compounds; gender endings do not matter because
nothing is anchored at the end of a word). No data files and no model. A title that matches nothing has no family:
that means "not recognised", never "unrelated".

The shortlist order reads these families, and so does `rules/compare.py` for experience asked in a named area. There a
family can exclude only when every telling word of the area is one of its words (`wholly`): "clinical trial data" or a
"competitive landscape" must not turn one incidental stem into an unmet requirement.
"""
import functools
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
CULTURE, PUBLIC = "culture, media archives and languages", "public administration and safety"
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
        r"versicherung|insurance|\bbank(?:ing|kauf)|underwrit|"
        r"bookkeep|buchführung|accounts (?:assistant|clerk)|taxation|month[- ]end|invoic|reconciliation|\bvat\b|datev"),
    HR: _family(
        r"human resources|recruit|rekrutier|talent (?:acquisition|specialist|partner|manage)|"
        r"personal(?:wesen|referent|sachbearbeit|abteilung|disponent|berat|entwickl|manage)|"
        r"\bpeople (?:operations|partner|advisor|manage|and culture|& culture)|"
        r"employee (?:relations|records)|applicant tracking|learning (?:and|&) development", r"HR|L&D"),
    OFFICE: _family(
        r"sachbearbeit|office (?:assist|manage|admin)|büro(?:kauf|assist|manage|kraft)|datenerfass|data[- ]entry|"
        r"assistenz|administrative|administration\b|verwaltung|sekretär|secretar|receptionist|empfang"),
    LOGISTICS: _family(
        r"logistic|logistik|supply chain|\blager(?:ist|mitarbeit|helf|fach|\b)|(?<!data )(?<!data-)warehouse|fulfil?lment|kommission|"
        r"order picking|forklift|stapler|procurement|\beinkauf|purchasing|\bstock\b|inventory|"
        r"(?<!personal)disponent|spedition|versandmitarbeit"),
    DRIVING: _family(r"(?<!er)fahrer(?:in)?\b|\bdriver\b|kurier|courier|zusteller|lieferfahr|\bchauffeur|lokführ|"
                     r"triebfahrzeugführ|\b(?:hgv|lgv|pcv)\b"),
    MECHANICAL: _family(
        r"mechanik|\bmechanic|mechatron|instandhalt|wartungs|maintenance (?:technician|mechanic|engineer)|"
        r"industrial maintenance|machine (?:repair|operator|setter)|maschinen(?:bedien|führ|einricht)|assembly|"
        r"assembler|montage|monteur|schlosser|schweiß|\bweld|zerspan|\bcnc\b|hydraulic|hydraulik|pneumati|"
        r"mechanical engineer|maschinenbau|vehicle technician|\bkfz|zweiradmechani|automotive technician"),
    ELECTRICAL: _family(
        r"elektrik|elektronik|elektrotechni|electrician|electrical|electronics|photovoltaik|\bsolar", r"SPS|PLC"),
    BUILDING: _family(
        r"\bshk\b|heizung|sanitär|klimatechnik|kältetechnik|wärmepump|plumb|\bhvac\b|versorgungstechnik|"
        r"haustechnik|facility (?:technician|engineer)|hausmeister|\bcaretaker|site manager"),
    CONSTRUCTION: _family(
        r"maschinenbau|mechanical engineer|anlagenbau|anlagenplan|anlagentechnik|verfahrenstechnik|energieanlag|windenergie|windpark|kraftwerk|"
        r"erneuerbare[n]? energie|bauingenieur|bauleit|baustelle|hochbau|tiefbau|(?<!\w)ingenieur|konstrukteur|"
        r"(?:civil|process|structural|chemical|manufacturing) engineer|pipeline integrity|installateur|"
        r"\bconstruction\b|maurer|zimmerer|dachdecker|carpenter|joiner|tischler|schreiner|\bmaler\b|lackierer|"
        r"roofer|bricklay|plaster(?:er|ing)\b|\bpainter\b|\bgardener|gärtner|landscap|bauzeichner"),
    QUALITY: _family(
        r"quality|qualitäts|prüftechni|\bprüfer\b|prüffeld|inspector|inspection"),
    HEALTH: _family(
        r"pflege(?:fach|kraft|helf|dienst|r\b)|(?<=in der )pflege|\bnurs(?:e|ing)\b|krankenpfleg|\barzt\b|ärztin|"
        r"medizinische[rn]? fachangestellt|therapeut|apothek|pharmazeut|\bcaregiver\b|physician|\bdental|zahnmed|"
        r"patient care|geriatric|wound care|intensive care|hospital ward|operating theat|clinical|vital signs|medication|"
        r"healthcare assistant|care (?:assistant|home|worker)|midwi|paramedic|hebamme|notfallsanitäter|"
        r"radiograph|sonograph|radiolog|optician|optometr|augenoptik|ergotherap|logopäd|speech and language therap|"
        r"occupational therap|veterinar|tiermedizin|tierarzt|tierpflege|orderly|"
        r"krankenschwester|pharmacy|pharmacist|physio|\bpflege\b|stationsleitung|intensivstation|care coordinator|support worker|"
        r"\bmfa\b"),
    EDUCATION: _family(r"teacher|teaching|lehrer|lehrkraft|\btutor|erzieher|pädagog|nachhilfe|dozent|kindergarten|"
                       r"\bkita\b|lecturer|childcare|nursery|early years|classroom|social work|sozialarbeit|sozialarbeiter|"
                       r"cover supervisor|learning support|pastoral|schulbegleit|schulsozial|youth work|jugendarbeit|"
                       r"jugendhilfe|jugendarbeiter|family support|familienhilfe"),
    LAW: _family(r"\blegal\b|jurist|\bjura\b|rechtswissenschaft|rechtsanw|\bcounsel\b|paralegal|\blaw(?:yer)?\b"),
    HOSPITALITY: _family(r"gastronom|\bkoch\b|\bköchin|\bküche|kellner|barista|waiter|waitress|chef de\b|(?:head|sous|pastry)[- ]chef|^chef\b|bartender|"
                         r"housekeeping|reinigung|reiniger|\bcleaner\b|hotelfach|restaurant|hospitality|front of house|catering|\bhotel|housekeeper|servicekraft|friseur|hair(?:dress|styl)|"
                         r"bäcker|bäckerei|\bbak(?:er|ery)\b|konditor|confection|fleischer|metzger|\bbutcher"),
    RETAIL: _family(r"verkäufer|kassierer|\bcashier\b|\bretail\b|store (?:manager|associate)|filial|shop assistant|"
                    r"einzelhandel|verkaufsberat|fachverkäuf|sales assistant"),
    SCIENCE: _family(r"\bchemi(?:st\b|ker|elaborant)|\bbiolog|\bphysik|physicist|laborant|laboratory|"
                     r"geolog|geotechni|hydrolog|ecolog|ökolog|environmental (?:scien|consultant|officer|monitoring)|"
                     r"umwelt(?:wissen|technik|schutz|gutacht)|microbio|mikrobio|toxicolog|analytical chem|\bhplc\b|"
                     r"wissenschaftliche[rn]? mitarbeit|research (?:scientist|associate|assistant)|lab(?:oratory)? technician"),
    SPORT: _family(r"\bfitness|\bsport|personal trainer|\byoga\b"),
    SECURITY: _family(r"security (?:guard|officer)|sicherheits(?:mitarbeit|dienst)|\bwachschutz|objektschutz"),
    CULTURE: _family(r"\blibrar(?:y|ian)|biblio|\bmuseum|\bcurator|\bkurator|\barchiv(?:e|ist|ar)|translat|übersetz|"
                     r"interpreter|dolmetsch|\bgallery\b|heritage|kulturmanage|\btheatre\b(?! practitioner| nurse)"),
    PUBLIC: _family(r"verwaltungs(?:fach|wirt|angestellt|beamt)|public (?:administration|sector|policy)|"
                    r"policy (?:officer|adviser|advisor|analyst)|planning (?:officer|policy)|town plann|stadtplan|"
                    r"tax officer|finanzwirt|finanzamt|\bpolice\b|polizei|feuerwehr|fire ?fighter|civil servant"),
}

# a title naming the first drops the others: they only describe where or how the work is done
_OVERRIDES = (
    (HEALTH, (QUALITY, OFFICE, HOSPITALITY)),
    (PUBLIC, (OFFICE,)),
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
    (CULTURE, EDUCATION), (CULTURE, MARKETING), (CULTURE, DESIGN),
    (PUBLIC, OFFICE), (PUBLIC, FINANCE), (PUBLIC, LAW), (PUBLIC, SECURITY),
)

# the same work under a German and an English name, so that one is found where the other is written
_SAME_WORDS = tuple((re.compile(words, re.I), same) for words, same in (
    (r"customer service|kundenservice|kundensupport|kundenbetreuung", "customer support"),
    (r"\bmontage\b", "assembly"), (r"instandhaltung|\bwartung\b", "maintenance"),
    (r"kreditorenbuchhaltung", "accounts payable"), (r"debitorenbuchhaltung", "accounts receivable"),
    (r"lohnbuchhaltung|(?:lohn|gehalts)abrechnung\w*", "payroll"),
    (r"(?:finanz)?buchhaltung|buchführung|bookkeeping", "accounting"), (r"\bvertrieb\w*", "sales"),
    (r"personalwesen|personalmanagement", "human resources"), (r"\brecruiting\b", "recruitment"),
    (r"softwareentwicklung", "software development"), (r"datenanalyse", "data analysis"),
    (r"lagerlogistik", "warehouse logistics"), (r"\blager\b", "warehouse"), (r"qualitäts(?:kontrolle|prüfung)", "quality inspection"),
    (r"projektmanagement", "project management"), (r"schwei(?:ß|ss)(?:en|arbeiten)", "welding"),
    (r"\bhydraulik\b", "hydraulics"), (r"\bpneumatik\b", "pneumatics"), (r"altenpflege", "geriatric care"),
    (r"intensivpflege", "intensive care"), (r"krankenpflege", "nursing"),
    (r"personalverantwortung|führungserfahrung|mitarbeiterführung", "people management"),
))


def same_words(text):
    """The text with one name for each piece of work that has several."""
    for pattern, same in _SAME_WORDS:
        text = pattern.sub(same, text)
    return text


_GENDER = re.compile(r"\((?:[mwfdx]\s*[/|,]\s*)+[mwfdx]\s*\)|\((?:all genders|gn|mensch)\)|(?<=\w)[:*_]in(?:nen)?\b",
                     re.I)


def clean_title(title):
    """The title without its gender markers."""
    return _GENDER.sub("", str(title or ""))


def families(text):
    """-> the families a title (or any short phrase) names."""
    return set(_families(str(text or "")))


@functools.lru_cache(maxsize=4000)  # your own skills and areas are the same phrases for every posting
def _families(text):
    text = clean_title(text)
    found = {name for name, pattern in FAMILIES.items() if pattern.search(text)}
    for name, dropped in _OVERRIDES:
        if name in found:
            found.difference_update(dropped)
    return frozenset(found)


# words that go with any field and say nothing about which
_ANY_FIELD = frozenset(("development", "management", "engineering", "operations", "process", "processes", "role",
                        "representative", "activities", "tasks", "systems", "work"))


def wholly(phrase, telling):
    """True when each word of the phrase that tells something (`telling(word)`) belongs to a family's own words."""
    text = same_words(clean_title(phrase))
    spans = [m.span() for pattern in FAMILIES.values() for m in pattern.finditer(text)]
    return bool(spans) and all(any(start < word.end() and word.start() < end for start, end in spans)
                               for word in re.finditer(r"[\w+#&]{2,}", text)
                               if word.group().lower() not in _ANY_FIELD and telling(word.group()))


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
