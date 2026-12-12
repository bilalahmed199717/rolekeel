"""Regulated professions and licences, as data: who registers whom, which exams and checks stand in the way, and how a
driving licence is called in each country.

Three things are decided here and nowhere else:

* `read(sentence)` finds what a sentence of a posting asks for beyond a degree: a registration or licence with a named
  regulator (NMC, NMBI, DHA, KHDA, SRA, ...), a licensing exam (CBT, OSCE, NCLEX), a document attestation, a named
  credential (NR-10, ECS card, PGCE) and a licence it cannot name. Each is a typed requirement the person answers.
* `held(code, text)` says whether a text of yours (a qualification, a licence, a stated fact) names the SAME regulator.
  A registration with one regulator never shows a registration with another: a nurse registered in Nigeria (NMCN) is
  not shown to be registered with the NMC. Nothing here ever says that a registration is missing: a regulator you do not
  list is a question, never a bar, unless you answer "no" yourself.
* `is_driving(text)` recognises a driving licence under its national name, on the posting's side and on yours.

The tables are plain data. Add a regulator as one line of REGULATORS; add a country's driving licence name to DRIVING;
add an exam or credential to EXAMS or CREDENTIALS. A language pack can add `register_words` (what makes a regulator's
name a registration in that language), `attestation` and `registers` (registers of that country, see lang/pack.py).
"""
import re

# ---------------------------------------------------------------------------------------------------------- regulators
# (code, field of study the profession belongs to, acronyms (matched as written), names (matched without regard to case))
# One entry is one body: the acronym and the full name are the same regulator.
REGULATORS = (
    # nursing, midwifery, medicine, allied health
    ("NMC", "health", r"NMC", r"Nursing (?:and|&) Midwifery Council(?! of Nigeria)"),
    ("NMBI", "health", r"NMBI", r"Nursing (?:and|&) Midwifery Board of Ireland|An Bord Altranais"),
    ("NMCN", "health", r"NMCN", r"Nursing (?:and|&) Midwifery Council of Nigeria"),
    ("SANC", "health", r"SANC", r"South African Nursing Council"),
    ("CNO", "health", r"CNO", r"College of Nurses of Ontario"),
    ("BCCNM", "health", r"BCCNM|CRNBC", r"BC College of Nurses (?:and|&) Midwives"),
    ("AHPRA", "health", r"AHPRA|NMBA", r"Nursing (?:and|&) Midwifery Board of Australia|Medical Board of Australia|"
                                      r"Australian Health Practitioner Regulation Agency"),
    ("NCNZ", "health", r"NCNZ", r"Nursing Council of New Zealand"),
    ("NCK", "health", r"NCK", r"Nursing Council of Kenya"),
    ("PRC", "", r"PRC", r"Professional Regulation Commission"),
    ("GMC", "health", r"GMC", r"General Medical Council"),
    ("IMC", "health", r"IMC", r"Medical Council of Ireland|Irish Medical Council"),
    ("MDCN", "health", r"MDCN", r"Medical (?:and|&) Dental Council of Nigeria"),
    ("PMDC", "health", r"PMDC|PMC", r"Pakistan Medical (?:and|&) Dental Council|Pakistan Medical Commission"),
    ("KMPDC", "health", r"KMPDC", r"Kenya Medical Practitioners (?:and|&) Dentists Council"),
    ("HPCSA", "health", r"HPCSA", r"Health Professions Council of South Africa"),
    ("HCPC", "health", r"HCPC", r"Health (?:and|&) Care Professions Council"),
    ("GPhC", "health", r"GPhC", r"General Pharmaceutical Council"),
    ("PSI", "health", r"PSI", r"Pharmaceutical Society of Ireland"),
    ("PPB", "health", r"PPB", r"Pharmacy (?:and|&) Poisons Board"),
    ("GDC", "health", r"GDC", r"General Dental Council"),
    ("DCI", "health", r"DCI", r"Dental Council of India"),
    ("RCVS", "health", r"RCVS|MRCVS", r"Royal College of Veterinary Surgeons"),
    ("SWE", "social sciences", r"", r"Social Work England"),
    ("SSSC", "social sciences", r"SSSC", r"Scottish Social Services Council"),
    ("DHA", "health", r"DHA", r"Dubai Health Authority"),
    ("DOH", "health", r"DOH|HAAD", r"Department of Health\s*[-–]\s*Abu Dhabi|Health Authority\s*[-–]?\s*Abu Dhabi"),
    ("MOHAP", "health", r"MOHAP", r"Ministry of Health (?:and|&) Prevention"),
    ("MOH", "health", r"MOH", r"Ministry of Health"),
    ("SCFHS", "health", r"SCFHS", r"Saudi Commission for Health Specialties"),
    ("QCHP", "health", r"QCHP", r"Qatar Council for Healthcare Practitioners"),
    ("OMSB", "health", r"OMSB", r"Oman Medical Specialty Board"),
    ("BIG", "health", r"BIG", r""),
    ("Approbation", "health", r"", r"Approbation(?:surkunde)?|Berufserlaubnis nach"),
    # teaching
    ("QTS", "social sciences", r"QTS|QTLS", r"Qualified Teacher (?:Learning and Skills )?Status"),
    ("TRA", "social sciences", r"", r"Teaching Regulation Agency"),
    ("Teaching Council", "social sciences", r"", r"Teaching Council"),
    ("GTCS", "social sciences", r"GTCS", r"General Teaching Council for Scotland"),
    ("EWC", "social sciences", r"", r"Education Workforce Council"),
    ("KHDA", "social sciences", r"KHDA", r"Knowledge (?:and|&) Human Development Authority"),
    ("ADEK", "social sciences", r"ADEK", r"Abu Dhabi Department of Education (?:and|&) Knowledge"),
    ("SACE", "social sciences", r"SACE", r"South African Council for Educators"),
    ("TSC", "social sciences", r"TSC", r"Teachers Service Commission"),
    ("TRCN", "social sciences", r"TRCN", r"Teachers Registration Council of Nigeria"),
    ("OCT", "social sciences", r"OCT", r"Ontario College of Teachers"),
    # engineering and trades
    ("ECSA", "engineering", r"ECSA", r"Engineering Council of South Africa"),
    ("PEC", "engineering", r"PEC", r"Pakistan Engineering Council"),
    ("EBK", "engineering", r"EBK", r"Engineers Board of Kenya"),
    ("Engineers Ireland", "engineering", r"", r"Engineers Ireland"),
    ("CEng", "engineering", r"CEng|IEng|EngTech|ECUK", r"Engineering Council|Chartered Engineer|Incorporated Engineer"),
    ("IMechE", "engineering", r"IMechE", r"Institution of Mechanical Engineers"),
    ("IET", "engineering", r"IET", r"Institution of Engineering and Technology"),
    ("CPEng", "engineering", r"CPEng|NER", r"Engineers Australia"),
    ("PE", "engineering", r"PE|P\.?Eng", r"Professional Engineers? licen[cs]e|licen[cs]ed Professional Engineers?"),
    ("Gas Safe", "engineering", r"", r"Gas Safe"),
    ("NICEIC", "engineering", r"NICEIC|NAPIT", r""),
    ("CAA", "", r"CAA|EASA|FAA", r"Civil Aviation Authority"),
    # law and finance
    ("SRA", "law", r"SRA", r"Solicitors Regulation Authority"),
    ("BSB", "law", r"BSB", r"Bar Standards Board"),
    ("Law Society", "law", r"", r"Law Society(?: of (?:Ireland|Scotland|Kenya|England (?:and|&) Wales))?"),
    ("Bar", "law", r"", r"admitted to the bar|bar admission|called to the bar|state bar|bar association"),
    ("CPA", "business", r"CPA|AICPA", r"Certified Public Accountants?"),
)
_CUE = re.compile(
    r"regist\w*|licen[cs]\w*|\bPIN\b|eligib\w*|admitted|practi[cs]ing|accredit\w*|member(?:ship)?\b|chartered|good standing|"
    r"authori[sz]\w*|inscri\w*|colegia\w*|iscri\w*|legitimation|approbation|zulassung|zugelassen|anerkennung|\bordem\b|\bordre\b|"
    r"\bordine\b|prawo wykonywania|rejestr\w*|vergunning|bevoegd\w*|lisens\w*|licenc\w*|c[ée]dula|matr[ií]cula|habilita\w*|"
    r"qualif\w*|\bstatus\b|\bcard\b|certificat\w*|recogni[sz]\w*", re.I)
# acronyms that mean something else on their own: a registration word must stand close to them
_NEAR = 45
_EXAM_AFTER = re.compile(r"\s+(?:licen[cs](?:ing|ure)\s+)?exam", re.I)


def _compile():
    out = []
    for code, field, acronym, names in REGULATORS:
        as_written = re.compile(rf"(?<![\w-])(?:{acronym})(?![\w])") if acronym else None  # "PE" is not "people"
        loose = re.compile(rf"(?<![\w-])(?:{acronym})(?![\w])", re.I) if acronym and len(code) >= 3 else as_written
        named = re.compile(rf"(?<!\w)(?:{names})(?!\w)", re.I | re.U) if names else None
        out.append((code, field, as_written, loose, named))
    return tuple(out)


_COMPILED = _compile()


def _gate():
    """One pattern that matches wherever any regulator's acronym or name does: a sentence it does not match names no
    regulator, so the loops below can be skipped for it (the same answer, one search instead of about 130)."""
    parts = []
    for _, _, written, _, named in _COMPILED:
        if written is not None:
            parts.append(written.pattern)
        if named is not None:
            parts.append(f"(?i:{named.pattern})")
    return re.compile("|".join(parts))


_GATE = _gate()
_BY_CODE = {entry[0]: entry for entry in _COMPILED}
FIELD = {code: field for code, field, _, _ in REGULATORS}


# a body the table does not know: "registered with the Real Estate Council of Alberta"
_BODY_WORD = r"(?:Council|Board|College|Commission|Authority|Society|Institute|Institution|Order|Association|Registry|Register|Regulator|Agency|Department)"
_STRUCTURAL = re.compile(
    r"(?i:\b(?:registered|registration|licen[cs]ed|accredited|admitted|enrolled|certified)\s+(?:with|by|on|in|through)\s+)(?:the\s+)?"
    rf"(?P<body>(?:[A-Z][\w&'’.-]*\s+(?:(?:of|and|for|in)\s+)?){{0,6}}{_BODY_WORD}(?:\s+(?:of|for|in)\s+[A-Z][\w&'’.-]*(?:\s+[A-Z][\w&'’.-]*){{0,3}})?)")
_NOT_PROFESSIONAL = re.compile(r"companies house|\bhmrc\b|chamber of commerce|trade register|commercial register|business register|"
                               r"tax authority|revenue", re.I)
# a licence of a profession that names no regulator
_PROFESSION_LICENCE = re.compile(
    r"\b(?:teach(?:ing|er)|nurs(?:ing|e)|medical|midwifery|pharmacy|pharmacist|dental|engineering|legal|architect(?:ural)?|"
    r"veterinary|physiotherapy|social work(?:er)?|practitioner)['’]?s?\s+(?:licen[cs]e|licen[cs]ure|registration|certificate of registration)\b|"
    r"\blicen[cs]e to practi[cs]e\b|\bpractising certificate\b|\bpracticing (?:certificate|licen[cs]e)\b|"
    r"\bprofessional (?:licen[cs]e|registration)\b|\bcertificate of good standing\b", re.I)
_ELIGIBLE = re.compile(r"\beligib\w+|\bable to (?:register|obtain)\b|\bobtain\w*\b|\bapply\w* for\b", re.I)


def codes_in(text):
    """The table regulators a text names (by acronym or by name), without looking for a registration word."""
    return [code for code, _, written, _, named in _COMPILED if any(p and p.search(text) for p in (written, named))]


def without_names(text):
    """The text with the regulators' names taken out: "Nursing and Midwifery Council" does not ask for midwifery."""
    for _, _, written, _, named in _COMPILED:
        for part in (written, named):
            if part:
                text = part.sub(" ", text)
    return text


def held(code, text):
    """Whether a text of yours names this regulator. `code` is a table code or the text of a body the table lacks.

    Your own spelling of an acronym need not be in capitals ("nmc"), but "NMCN" is not "NMC"."""
    text = str(text or "")
    if code in _BY_CODE:
        _, _, _, loose, named = _BY_CODE[code]
        return any(p and p.search(text) for p in (loose, named))
    return bool(re.search(rf"(?<!\w){re.escape(str(code))}(?!\w)", text, re.I | re.U))


def _near_cue(sentence, start, end, extra=None):
    window = sentence[max(0, start - _NEAR):end + _NEAR]
    return bool(_CUE.search(window) or (extra is not None and extra.search(window)))


def registrations(sentence, extra_cue=None):
    """-> [(codes, any_of, span)]: registrations with named regulators; one entry when a choice ("NMC or NMBI") joins them."""
    found = []
    for code, _, written, _, named in (_COMPILED if _GATE.search(sentence) else ()):
        for part in (written, named):
            match = part.search(sentence) if part else None
            # "the DHA licensing exam" is an exam, not a registration with the DHA
            if match and _EXAM_AFTER.match(sentence, match.end()):
                match = None
            if match and _near_cue(sentence, match.start(), match.end(), extra_cue):
                found.append((code, match.span()))
                break
    if not found:
        match = _STRUCTURAL.search(sentence)
        if match and not _NOT_PROFESSIONAL.search(match.group("body")):
            return [([match.group("body").strip()], False, match.span("body"))]
        return []
    # "Chartered Engineer (CEng) with IMechE or IET": one body written two ways, or a choice, is one requirement
    found.sort(key=lambda f: f[1][0])
    start, end = found[0][1][0], max(f[1][1] for f in found)
    between = sentence[start:end]
    choice = bool(re.search(r"\bor\b|\boder\b|\bou\b|\bo\b|\bof\b|\bof\s+the\b|/|\bón\b", between, re.I)) or len(found) == 1
    # a code that names another's own full name ("CEng" and "Engineers Council") is one body already
    if choice:
        return [([c for c, _ in found], True, (start, end))]
    return [([c], False, span) for c, span in found]


# ------------------------------------------------------------------------------------------------------- exams, papers
# (label, what the posting says, what a text of yours says when it shows it)
EXAMS = (
    ("NCLEX", r"NCLEX(?:-RN|-PN)?", r"NCLEX"),
    ("CBT exam", r"computer[- ]based test|\bCBT\b", r"\bCBT\b|computer[- ]based test"),
    ("OSCE", r"\bOSCE\b", r"\bOSCE\b"),
    ("PLAB", r"\bPLAB\b|\bUKMLA\b", r"\bPLAB\b|\bUKMLA\b"),
    ("USMLE", r"\bUSMLE\b", r"\bUSMLE\b"),
    ("Prometric exam", r"\bPrometric\b", r"\bPrometric\b"),
    ("licensing exam (DHA, DOH, SCFHS, ...)", r"\b(?:DHA|HAAD|DOH|MOH|MOHAP|SCFHS|QCHP|OMSB)\s+(?:licen[cs]ing\s+|licen[cs]ure\s+)?exam(?:ination)?s?",
     r"\b(?:DHA|HAAD|DOH|MOH|MOHAP|SCFHS|QCHP|OMSB)\s+(?:licen[cs]ing\s+)?exam"),
    ("bar exam", r"\bbar exam(?:ination)?\b", r"\bbar exam"),
    ("licensing exam", r"\blicen[cs](?:ing|ure) exam(?:ination)?s?\b|\bboard exam(?:ination)?s?\b|\bFachsprachpr[üu]fung\b|"
                       r"\bKenntnispr[üu]fung\b|\bexame de (?:ordem|suficiência)\b|\bexamen de aptitud\b",
     r"licen[cs](?:ing|ure) exam|board exam|Fachsprachpr|Kenntnispr|exame de|examen de aptitud"),
)
# CBT also means cognitive behavioural therapy: it is an exam only where the sentence speaks of passing or of the NMC
_NOT_EXAM_CBT = re.compile(r"cognitive|behaviou?r|therap\w*|counsel\w*|training in CBT|CBT (?:skills|practice|approach)", re.I)
_EXAM_CUE = re.compile(r"\bpass\w*|\bexam\w*|\btest\b|\bsit\b|\bcomplet\w*|\bOSCE\b|\bNMC\b|\bNCLEX|\bPLAB\b|\bregist\w*|\bdone\b|"
                       r"bestanden|bestehen|aprobad|superad|approvat|geslaagd|zdan|godkänd|reussi|réussi", re.I)

# papers that prove a document: a degree, a certificate
_ATTESTATION = re.compile(
    r"\battest(?:ed|ation)s?\b|\bapostill\w+|\blegali[sz](?:ed|ation|ing)\b|\bnotari[sz](?:ed|ation)\b|\bMOFA\b|"
    r"\bhomologaci[oó]n\b|\bhomologa[cç][aã]o\b|\bconvalidaci[oó]n\b|\bbeglaubigt\w*|\bnostryfikacj\w+|\bequipollenza\b|"
    r"\briconoscimento (?:del )?(?:titolo|diploma)|\b[ée]quivalence (?:du )?dipl[ôo]me\b|\bequival[eê]ncia (?:de|do) (?:t[ií]tulo|diploma)|"
    r"\bdiploma-?erkenning\b|\berkenning van (?:uw |het )?diploma|\blegalisering\b|\bvalidering av utl[aä]ndsk\w*", re.I)
ATTESTATION_SHOWN = r"attest|apostill|legali[sz]|notari|MOFA|homolog|convalid|beglaubigt|nostryfik|equipollenza"
# a degree or certificate that is only the object of an attestation is not a demand for that degree
PAPERWORK = re.compile(
    r"\b(?:degree|diploma|qualification|certificate)s?(?:\s+(?:and|&|or)\s+(?:\w+\s+){0,2}(?:degrees?|diplomas?|certificates?))?\s+"
    r"(?:attestation|legali[sz]ation|verification|apostille|authenticat\w+|equivalen\w+|recognition|certification)\b|"
    r"\b(?:attested|legali[sz]ed|verified|apostilled|authenticated|notari[sz]ed)\s+(?:[\w-]+\s+){0,2}?(?:degrees?|diplomas?|certificates?|qualifications?)(?:\s+(?:and|&)\s+(?:\w+\s+)?certificates?)?|"
    r"\b(?:attestation|legali[sz]ation|verification|recognition|authentication) of (?:your |the |all )?(?:academic |educational )?(?:degrees?|diplomas?|certificates?|qualifications?)\b", re.I)
# PGCE and its kin are a teaching qualification of their own, not a master's degree
TEACHING_QUALIFICATION = re.compile(r"\bpostgraduate (?:certificate|diploma) in education\b|\bPGCE\b|\bPGDE\b", re.I)

# named credentials, each asked and shown by its own name: (label, what the posting says, what shows it)
CREDENTIALS = (
    ("PGCE", r"\bPGCE\b|\bPGDE\b|postgraduate (?:certificate|diploma) in education", r"\bPGCE\b|\bPGDE\b|postgraduate (?:certificate|diploma) in education"),
    ("BLS", r"\bBLS\b|basic life support", r"\bBLS\b|basic life support"),
    ("ACLS", r"\bACLS\b|advanced cardiac life support", r"\bACLS\b|advanced cardiac life support"),
    ("PALS", r"\bPALS\b|paediatric advanced life support|pediatric advanced life support", r"\bPALS\b|advanced life support"),
    ("ECS card", r"\bECS\b(?:\s+(?:gold\s+)?card)?", r"\bECS\b"),
    ("CSCS card", r"\bCSCS\b", r"\bCSCS\b"),
    ("CPCS ticket", r"\bCPCS\b", r"\bCPCS\b"),
    ("SIA licence", r"\bSIA\b(?=[^.;]{0,25}(?:licen[cs]e|badge|card))", r"\bSIA\b"),
    ("18th Edition (BS 7671)", r"\b18th Edition\b|\bBS ?7671\b", r"18th Edition|BS ?7671"),
    ("NEBOSH", r"\bNEBOSH\b", r"\bNEBOSH\b"),
    ("IOSH", r"\bIOSH\b", r"\bIOSH\b"),
    ("OSHA card", r"\bOSHA[- ]?(?:10|30)\b|\bOSHA\b(?=[^.;]{0,20}(?:card|certif))", r"\bOSHA\b"),
    ("TEFL/CELTA", r"\bTEFL\b|\bCELTA\b|\bTESOL\b", r"\bTEFL\b|\bCELTA\b|\bTESOL\b"),
)
_NR = re.compile(r"\bNR[- ]?(\d{1,2})\b")
_CREDENTIAL_ASKED = re.compile(r"\bcert\w*|\bticket\b|\bcard\b|\bvalid\b|\bcurrent\b|\brequired\b|\bholder\b|\bhold\b|\bhave\b|\bmust\b|"
                               r"\bexigid\w*|\bobrigat\w*|\bv[aá]lid\w*|\bem dia\b|\bvigente\b|\bg[uü]ltig\w*|\bnachweis\w*|"
                               r"\bproof\b|\bqualified\b|\bcompleted\b|\bgained\b|\bessential\b|\bcourse\b|\bnecess\w+", re.I)
_CREDENTIAL_NOT = re.compile(r"\bwe (?:offer|provide|fund|pay)\b|\bwir (?:bieten|zahlen)\b|\bsupport(?:ed)? (?:to|towards)\b|"
                             r"\bwilling(?:ness)? to\b|\bbereit\w* zu\b|\boferecemos\b|\bofrecemos\b", re.I)

# ------------------------------------------------------------------------------------------------------ driving licence
DRIVING = re.compile(
    r"\bdriv(?:ing|er['’]?s?)[- ]licen[cs]e\b|\bdriver['’]?s?[- ]permit\b|\bdriving permit\b|\blicen[cs]e to drive\b|\bfull licen[cs]e\b|"
    r"\b(?:cdl|hgv|lgv|pcv|c1e?|d1e?)\s+licen[cs]e\b|\bf[üu]hrerschein\w*|\bfahrerlaubnis\b|\bpermis\s+de\s+conduire\b|\bpermis\s+[A-E]\b|"
    r"\bcnh\b|\bcarteira\s+(?:nacional\s+)?de\s+(?:habilita[cç][aã]o|motorista)\b|\bcarta\s+de\s+condu[cç][aã]o\b|"
    r"\blicencia\s+de\s+(?:conducir|conducci[oó]n)\b|\bcarn[eé]t?\s+de\s+conducir\b|\bpermiso\s+de\s+conducir\b|\bpase\s+de\s+conducci[oó]n\b|\blicencia\s+de\s+manej\w+|\bcarn[eé]t?\s+de\s+manej\w+|\bbrevete\b|"
    r"\bpatente\s+(?:di\s+guida|[A-E]\b)|\brijbewijs\b|\bprawo\s+jazdy\b|\bk[öo]rkort\b|\bf[øo]rerkort\b|\bajokortti\b|"
    r"\bvoza[cč]ka\s+dozvola\b|\b[řr]idi[cč]sk[ýy]\s+pr[ůu]kaz\b|\bjogos[ií]tv[aá]ny\b|\bsürücü\s+belgesi\b|\behliyet\b|"
    r"\bpermesso di guida\b|\bautorijbewijs\b", re.I)
# a licence class on its own, as a list of licences often reads: "B", "Class B", "Categoria C1+E", "Klasse B"
_CLASS_ONLY = re.compile(r"^\W*(?:(?:class|category|categoria|categor[ií]a|klasse|cat\.?|kat\.?|c[oó]digo|code)\s*)?[A-E][0-9]?\s*\+?\s*E?\W*$", re.I)
_VEHICLE_WORD = re.compile(r"\bvehicles?\b|\bcars?\b|\bvans?\b|\bdriv\w+|\bveh[ií]culo\w*|\bcarro\b|\bfahrzeug\w*|\bauto\b", re.I)
# licences of other kinds your list may hold: a list holding only these shows no driving licence
_OTHER_KIND = re.compile(
    r"forklift|stapler|flurf|crane|cpcs|cscs|\bsia\b|first aid|erste hilfe|\bnr-?\d|osha|pilot|boat|skipper|taxi|gun|firearm|weapon|"
    r"\bpraxis\b|teaching|nursing|medical|registration|registered|\bnmc\b|\bgmc\b|licensed|licensure", re.I)
_GENERIC_NOT = re.compile(r"software|open[- ]source|\bagreement|\bterms?\b|management|compliance|\bfee\b|\bkey\b|server|renewal|"
                          r"licen[cs]ing|creative commons|\bpatent|\bcontent\b|\bmusic\b|\bbrand\b|\btrademark|\bproduct|\bdata\b|\bapi\b|"
                          r"\bunder (?:a |an |the )?licen[cs]e|\bwork\b|\bresidence\b|\bresidency\b|\bvisa\b|\bimport\b|\bexport\b|\bimmigration\b|"
                          r"\bpremises\b|\balcohol\b|\bliquor\b", re.I)
_GENERIC_LICENCE = re.compile(
    r"\b(?:valid|current|full|clean|appropriate|relevant|required|necessary|own|hold(?:er of)?(?: a)?)\s+(?:(?:[A-Z][\w-]*|[\w-]+)\s+){0,2}licen[cs]e\b", re.I)


def is_driving(text):
    """Whether a text names a driving licence: in any country's words, or a licence class alone."""
    text = str(text or "")
    return bool(DRIVING.search(text) or _CLASS_ONLY.match(text.strip()))


def holds_other_kind(text):
    return bool(_OTHER_KIND.search(str(text or "")))


def driving_class(text):
    """The licence class a text names ("C1E"), or ""."""
    found = re.search(r"(?<![\w+])(C1E|C\+E|CE|C1|D1E|D\+E|D1|D|C)(?![\w+])", str(text or ""))
    return re.sub(r"\W", "", found.group(1)).upper() if found else ""


# ------------------------------------------------------------------------------------------------------------ reading
def read(sentence, pack=None):
    """-> [(kind, data, (start, end))] for a sentence: kind "licence" or "certification", data as `rules.needs` writes them.

    `pack` (a language pack, or None) adds that language's registration, attestation and register words."""
    out = []
    extra_cue = pack.rx_text(pack.data["register_words"]) if pack is not None and pack.data.get("register_words") else None
    registered = False
    for codes, any_of, span in registrations(sentence, extra_cue):
        registered = True
        fields = {FIELD.get(c, "") for c in codes if c in FIELD} - {""}
        field = next(iter(fields)) if len(fields) == 1 else ""
        if not field and any(c in ("PRC",) for c in codes):
            field = _field_from_words(sentence)
        out.append(("licence", {"name": "professional registration", "field": field, "regulators": codes,
                                "any_of": any_of}, span))
    named = [d for k, d, _ in out if k == "licence"]
    if len(named) > 1:  # two bodies that are not a choice are two requirements, each answered by itself
        for data in named:
            data["part"] = data["regulators"][0]
    if not registered:
        match = _PROFESSION_LICENCE.search(sentence)
        if match and not _GENERIC_NOT.search(sentence):
            out.append(("licence", {"name": "professional registration", "field": _field_from_words(sentence),
                                    "regulators": []}, match.span()))
    # the exams
    exams = []
    for label, asked, shown in EXAMS:
        for match in re.finditer(asked, sentence, re.I if label not in ("NCLEX", "CBT exam") else 0):
            exams.append((label, shown, match))
            break
    specific = [e for e in exams if e[0] != "licensing exam"]
    for label, shown, match in (specific or exams):
        if label == "CBT exam" and (_NOT_EXAM_CBT.search(sentence) or not _EXAM_CUE.search(sentence)):
            continue
        out.append(("certification", {"name": label, "check": label, "field": "", "routine": False, "shown_by": shown,
                                      "part": label}, match.span()))
    # attestation of documents
    attest_re = _ATTESTATION
    if pack is not None and pack.data.get("attestation"):
        attest_re = re.compile(rf"(?:{_ATTESTATION.pattern})|(?<!\w)(?:{pack.data['attestation']})(?!\w)", re.I | re.U)
    attest = attest_re.search(sentence)
    if attest and not _CREDENTIAL_NOT.search(sentence) and not re.search(r"\battestation of (?:attendance|intent|compliance)\b", sentence, re.I):
        out.append(("certification", {"name": "document attestation", "check": "document attestation", "field": "",
                                      "routine": False, "shown_by": ATTESTATION_SHOWN, "part": "document attestation"},
                    attest.span()))
    # named credentials
    if not _CREDENTIAL_NOT.search(sentence):
        for label, asked, shown in CREDENTIALS:
            match = re.search(asked, sentence, re.I if label in ("PGCE",) else 0)
            if match and (_CREDENTIAL_ASKED.search(sentence) or label in ("PGCE", "18th Edition (BS 7671)")):
                out.append(("certification", {"name": label, "check": label, "field": "", "routine": False, "shown_by": shown,
                                              "part": label}, match.span()))
        for match in _NR.finditer(sentence):
            number = match.group(1)
            label = f"NR-{number}"
            out.append(("certification", {"name": label, "check": label, "field": "", "routine": False,
                                          "shown_by": rf"\bNR[- ]?{number}\b", "part": label}, match.span()))
    # a licence that cannot be named
    if not any(k == "licence" for k, _, _ in out) and not DRIVING.search(sentence):
        generic = _GENERIC_LICENCE.search(sentence)
        if generic and not _GENERIC_NOT.search(sentence):
            if _VEHICLE_WORD.search(sentence):
                out.append(("licence", {"name": "driving licence"}, generic.span()))
            else:
                out.append(("licence", {"name": "licence", "unrecognised": True}, generic.span()))
    return out


_HEALTH = re.compile(r"nurs\w*|midwi\w*|doctor|physician|medical|clinical|pharmac\w*|dental|dentist|physio\w*|therap\w*|"
                     r"enfermer\w*|enfermagem|infirmi\w*|pflege|arzt|ärztin|m[ée]dic\w*|lekarz|pielęgniar\w*|sjuksk\w*", re.I)
_TEACH = re.compile(r"teach\w*|educator|school|lehr\w*|enseign\w*|docente|professor\w*|nauczyciel\w*|l[äa]rare|leerkracht", re.I)
_ENGINEER = re.compile(r"engineer\w*|ingenieur\w*|ingenier\w*|ingenjör\w*|inżynier\w*", re.I)
_LAW = re.compile(r"solicitor|lawyer|attorney|barrister|advocate|avocat\w*|abogad\w*|advogad\w*|avvocat\w*|rechtsanwalt|jurist\w*", re.I)


def _field_from_words(text):
    """The study field of the profession a sentence is about, from its words ("" when none shows)."""
    for field, pattern in (("health", _HEALTH), ("social sciences", _TEACH), ("engineering", _ENGINEER), ("law", _LAW)):
        if pattern.search(text):
            return field
    return ""
