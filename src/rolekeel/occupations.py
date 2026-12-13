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

# The same families in the languages Rolekeel has wording packs for (Swedish, French, Spanish, Portuguese, Italian, Dutch,
# Polish). Stems of the words a title or a study field uses; nothing here says a role is entry level or senior.
_OTHER_LANGUAGES = {
    FINANCE: r"ekonom|redovisning|bokföring|bokslut|reskontra|revisor|löneadministr|lönespecialist|"
             r"comptab|trésorerie|gestionnaire de paie|fiscalit|contab|tesorer|nómina|finanzas|finanças|contabilidade|"
             r"folha de pagamento|ragioneri|bilancio|tesoreria|boekhoud|debiteuren|crediteuren|financieel|loonadministr|"
             r"księgow|rachunkow|finansow",
    BUSINESS: r"civilekonom|företagsekonom|nationalekonom|gestion d.entreprise|économie|economía|administración de empresas|"
              r"administração|economia\b|gestão|bedrijfskunde|bedrijfseconomie|ekonomia\b|zarządzanie",
    OFFICE: r"administratör|kontorsassistent|administrativ|receptionist|assistant(?:e)? administratif|secrétaire|"
            r"asistente administrativ|auxiliar administrativ|assistente administrativ|addett[oa] amministrativ|"
            r"administratief medewerker|secretaresse|asystent(?:ka)? administracyjn|pracownik biurow",
    HR: r"rekryter|personalsamordn|personaladministr|ressources humaines|recrutement|recursos humanos|selección de personal|"
        r"risorse umane|selezione del personale|personeelszaken|werving|kadry|rekrutacj",
    CUSTOMER: r"kundtjänst|kundservice|kundsupport|service client|relation client|atención al cliente|servicio al cliente|"
              r"atendimento ao cliente|assistenza clienti|servizio clienti|klantenservice|klantenondersteuning|"
              r"obsługa klienta|biuro obsługi|bonheur client|expérience client|satisfaction client|atención al cliente|"
              r"éxito del cliente|sucesso do cliente|customer care",
    SALES: r"försäljning|säljare|vendeur|ventas|vendedor|vendas|vendedor|venditore|verkoper|sprzedaż|sprzedawca",
    MARKETING: r"marknadsför|marknadsföring|mercadeo|mercadotecnia|comunicación|comunicação|comunicazione|"
               r"marketeer|komunikacja",
    LOGISTICS: r"lagerarbet|lagermedarbet|plockare|truckförare|entrepôt|magasinier|almacén|almacenero|armazém|magazzin|"
               r"magazijn|magazynier|logistyk|logística|logistica\b|logistiek",
    RETAIL: r"butiksmedarbet|butiksbiträde|kassabiträde|caissier|vendeur en magasin|dependiente|cajero|operador de caixa|"
            r"commesso|cassiere|kassamedewerker|winkelmedewerker|kasjer",
    HOSPITALITY: r"restaurang|kock\b|servitör|servitris|diskare|städ(?:are|ning)|cuisinier|serveur|cocinero|camarero|"
                 r"cozinheiro|garçom|cuoco|cameriere|kok\b|ober\b|kucharz|kelner",
    EDUCATION: r"lärare|förskol|skolassistent|enseignant|professeur des écoles|profesor|maestro|professor\b|insegnante|"
               r"(?:primary|secondary|elementary|early childhood|special(?: needs)?|physical|science|mathematics|english|teacher|"
               r"music|art|technical|inclusive|adult) education|education (?:degree|studies|major)|"
               r"(?:bachelor|master)s? (?:of|in) (?:education|teaching)|\bb\.?s?ed\b|\bpgce\b|\bqts\b|pedagogy|"
               r"leraar|docent\b|nauczyciel|maestra|docente|enseñanza|ensino|professora|educador|educatore|"
               r"onderwijzer|leerkracht|pedagog|barnskötare|lektor|enseign",
    HEALTH: r"sjuksköterska|undersköterska|vårdbiträde|infirmi|aide-soignant|enfermer|auxiliar de enfermer|enfermeir|"
            r"infermier|verpleeg|verzorgende|pielęgniarz|opiekun|vårdare|vårdpersonal|omsorgs|auxiliaire de vie|aide à domicile|"
            r"cuidador|ayuda a domicilio|assistente domiciliar|operatore socio|zorgmedewerker|helpende|asystent\w* osoby|pracownik socjaln",
    SOFTWARE: r"utvecklare|systemutveckl|développeur|desarrollador|programador|sviluppatore|ontwikkelaar|programista",
    DRIVING: r"chaufför|förare\b|conducteur|chauffeur\b|conductor\b|motorista|autista|bestuurder|kierowca",
    ELECTRICAL: r"elektryk|elektromont|elektromechani|elektroinstal|électricien|electricista|eletricista|elettricista|"
                r"elektricien|elektromonteur|elinstallatör|elektroniker|eletrotécni|electrotécni|elettrotecni|eléctric|elétric|elettric",
    MECHANICAL: r"mekaniker|mécanicien|mecánico|mecânico|meccanico|werktuigbouw|(?<!elektro)monter\b|ślusarz|operator maszyn|"
                r"underhållstekniker|maintenance industrielle|mantenimiento industrial|manutenção industrial|"
                r"manutenzione industriale|utrzymani\w+ ruchu",
    BUILDING: r"rörmokare|rörläggare|plombier|fontanero|encanador|idraulico|loodgieter|instalator|chauffagiste|calefactor",
    CONSTRUCTION: r"murare|snickare|byggnadsarbetare|maçon|charpentier|albañil|carpintero|pedreiro|carpinteiro|muratore|"
                  r"falegname|metselaar|timmerman|murarz|cieśla|stolarz|budowlan|malarz|électricité bâtiment",
    DESIGN: r"grafisk|graphiste|diseñador|designer gráfico|grafico\b|projektant graficzny|ontwerper",
    DATA: r"dataanalytiker|analista de datos|analista de dados|analista dati|data-analist|analityk danych|"
          r"analyste de données",
    IT_OPS: r"systemadministratör|administrateur système|administrador de sistemas|amministratore di sistema|"
            r"systeembeheer|administrator systemów|it-tekniker|técnico informático|technicien informatique",
    SCIENCE: r"laboratori[eo]|laboratório|laboratoire|laborant",
}
# FAMILIES (English and German) also reads whole postings for `relevance.field_share`; ALL_LANGUAGES reads a title or a
# short phrase of yours. Stems of other languages are not counted in whole texts: a staffing advertisement that says
# "rekrytering" is not an HR posting.
ALL_LANGUAGES = {name: re.compile(f"{pattern.pattern}|(?i:{_OTHER_LANGUAGES[name]})") if name in _OTHER_LANGUAGES
                 else pattern for name, pattern in FAMILIES.items()}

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


def core_families(text):
    """-> the families a title names in English or German only (not the stems of the other pack languages)."""
    text = clean_title(str(text or ""))
    return {name for name, pattern in FAMILIES.items() if pattern.search(text)}


@functools.lru_cache(maxsize=4000)  # your own skills and areas are the same phrases for every posting
def _families(text):
    text = clean_title(text)
    found = {name for name, pattern in ALL_LANGUAGES.items() if pattern.search(text)}
    for name, dropped in _OVERRIDES:
        if name in found:
            found.difference_update(dropped)
    if DATA in found and _DATA_IS_THE_SUBJECT.search(text) and not re.search(r"analy", text, re.I):
        found.discard(DATA)  # "Account Executive, Data Cloud" sells it; it is not data work
    return frozenset(found)


_DATA_IS_THE_SUBJECT = re.compile(r"\baccount (?:executive|manager)\b|\bsales (?:executive|representative|manager|"
                                  r"consultant)\b|\bvideo editor\b|\bannotator\b|\bdata (?:annotat|label|cent(?:er|re))", re.I)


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


# What a degree or field of study leads to at the start: the families an employer commonly hires a graduate or a
# student of that field into. Used only for someone with under two years of experience, and only together with an
# entry-level wording; it widens what is taken in and never decides eligibility.
_BUSINESS_START = {FINANCE, BUSINESS, OFFICE, HR, SALES, MARKETING, CUSTOMER, OPERATIONS, DATA, LOGISTICS}
_ENTRY_FROM = {
    FINANCE: _BUSINESS_START, BUSINESS: _BUSINESS_START, OPERATIONS: _BUSINESS_START, HR: {HR, OFFICE, CUSTOMER, BUSINESS},
    SOFTWARE: {SOFTWARE, DATA, IT_OPS, BUSINESS}, DATA: {DATA, SOFTWARE, BUSINESS, FINANCE, IT_OPS},
    IT_OPS: {IT_OPS, SOFTWARE, DATA, CUSTOMER}, MARKETING: {MARKETING, SALES, DESIGN, CUSTOMER, OFFICE, BUSINESS},
    SALES: {SALES, MARKETING, CUSTOMER, BUSINESS, RETAIL}, CUSTOMER: {CUSTOMER, SALES, OFFICE, HR},
    DESIGN: {DESIGN, MARKETING}, EDUCATION: {EDUCATION, CULTURE, OFFICE}, LAW: {LAW, OFFICE, PUBLIC, HR},
    SCIENCE: {SCIENCE, QUALITY, DATA}, PUBLIC: {PUBLIC, OFFICE, FINANCE, LAW}, CULTURE: {CULTURE, EDUCATION, MARKETING, OFFICE},
    LOGISTICS: {LOGISTICS, OFFICE, OPERATIONS, DRIVING}, HEALTH: {HEALTH},
}


def entry_families(names):
    """The families a beginner in `names` is commonly hired into (including `names` themselves)."""
    return set(names).union(*[_ENTRY_FROM.get(n, ()) for n in names])


# ---------------------------------------------------------------- seniority

ENTRY, MID, SENIOR, EXECUTIVE = "entry", "mid", "senior", "executive"
_NEEDS = {SENIOR: 4, EXECUTIVE: 7}  # years below which such a title is usually out of reach
_ENTRY = re.compile(r"junior|trainee|werkstudent|working student|praktik|\bintern(?:ship)?\b|studentische|ausbildung|"
                    r"apprentice|\bazubi\b|graduate|entry[- ]level|einstieg|assistant|assistenz|"
                    r"assistent\b|berufseinsteiger|berufsanfänger|absolvent|nyexaminerad|nybörjare|studentjobb|sommarjobb|"
                    r"débutant|jeune diplômé|stagiaire|alternan|apprenti|becari|principiante|recién graduado|estagiári|"
                    r"estágio|jovem aprendiz|tirocin|neolaureat|apprendist|stagiair|afgestudeerd|stażyst|\bstaż\b|"
                    r"praktykant|młodszy|\blehrling|auszubildende|traineeship|trainee scheme|work placement|placement year|sandwich year|"
                    r"\bco-?op\b|learnership|school leaver|\bpracticante|\bpasante|pasantía|aprendiz|alternance|apprentissage|"
                    r"\buczeń|\buczen\b|nauka zawodu|lärlings|lärling|\bpraktikant", re.I)
_EITHER = re.compile(r"\(senior\)|junior\s*(?:/|or|oder|bis|-)\s*senior|all levels|alle level", re.I)
_EXECUTIVE = re.compile(r"\bhead\b|\bdirector\b|\bprincipal\b|\bchief\b|\bvp\b|(?:abteilungs|bereichs)leit|"
                        r"\bleitung\b|\bengineering manager\b|direktör|\bdirecteur|\bdirectrice|\bdiretor|direttore|dyrektor|kierownik|"
                        r"\bjefe de\b|\bgerente\b", re.I)
_SENIOR = re.compile(r"\bsenior\b|\bsr\b|\blead(?:er)?\b(?![- ]gen)|\bexpert(?:e|in)?\b(?![- ]system)|\bstaff\b|teamlead|team lead|(?<!beg)(?<!halb)leiter(?:in)?\b|"
                     r"\berfaren\b|\bervaren\b|sénior|sênior|expérimenté|\bconfirmé|doświadczon|\bstarszy\b|\besperto\b", re.I)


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


def years_for_seniority(profile):
    """The years to hold a title's level against: those recorded; 0 for a current student who recorded none (a person
    starting out is not shown Staff or Principal roles as matches); None when nothing is known, which asks nothing."""
    years = profile.get("years_experience")
    if years is None and str((profile.get("background") or {}).get("student") or "").casefold() == "yes":
        return 0.0
    return years


def seniority_gap(title, years):
    """How many years short of the title's level you are; 0 when your years are not recorded."""
    if years is None:
        return 0
    return max(0.0, _NEEDS.get(seniority(title), 0) - float(years))
