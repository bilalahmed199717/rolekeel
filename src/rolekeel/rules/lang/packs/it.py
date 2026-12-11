"""Italian. See fr.py for the meaning of every key."""
DATA = {
    "code": "it",
    "name": "Italian",
    "stopwords": "il lo la i gli le di del della dei delle e in un una che per con su nel nella nostro nostra è sono al alla "
                 "come più non cerchiamo",
    "languages": {
        "english": "inglese", "german": "tedesco", "french": "francese", "spanish": "spagnolo", "portuguese": "portoghese",
        "italian": "italiano", "dutch": "olandese", "polish": "polacco", "swedish": "svedese", "russian": "russo",
        "turkish": "turco", "arabic": "arabo", "chinese": "cinese|mandarino", "japanese": "giapponese", "hindi": "hindi",
        "urdu": "urdu",
    },
    "level_words": {
        "native": "madrelingua|bilingue|nativo|lingua madre",
        "c1": "fluente|ottim[ao]|eccellente|avanzat[ao]|padronanza|perfett[ao]",
        "b2": "buon[ao]|buon livello|discret[ao]",
        "b1": "intermedi\\w+|livello medio|medio",
        "a2": "elementare|scolastic[ao]|nozioni|base\\b",
    },
    "years": {
        "unit": "anni|anno",
        "experience": "esperienz[ae]",
        "numbers": {"un": 1, "uno": 1, "una": 1, "due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6, "sette": 7,
                    "otto": 8, "nove": 9, "dieci": 10},
        "to": "a",
    },
    "minimum": "almeno|minimo|minima|pi[uù] di|non inferiore a",
    "several": "diversi anni|pluriennale|consolidata esperienza|significativa esperienza|comprovata esperienza|solida esperienza",
    "no_experience": "(?:senza|nessuna)\\s+(?:\\w+\\s+){0,2}?esperienza|non\\s+(?:[èe]\\s+)?richiesta\\s+(?:alcuna\\s+)?esperienza|"
                     "esperienza\\s+non\\s+(?:richiesta|necessaria)",
    "age": "maggiorenne|anni di et[aà]",
    "required": "obbligatori[oae]|richiest[oae]|indispensabil[ei]|necessari[oae]|imprescindibil[ei]|requisito|deve\\b|devi\\b|fondamentale",
    "wished": "preferenzial[ei]|gradit[oae]|un plus|sar[aà] (?:un plus|valutat[oa])|verr[aà] valutat[oa]|apprezzat[oae]|auspicabile|"
              "desiderabile|opzionale|idealmente|preferibilmente|vantaggio",
    "candidate": "hai\\b|possiedi|sei\\b|cerchiamo|ricerchiamo|in possesso di|frequenti|stai frequentando",
    "about_us": "^\\W*(?:siamo|la nostra (?:azienda|societ[aà]|realt[aà])|con oltre \\d+ anni|dal \\d{4}|fondata nel)",
    "or_words": "o|oppure|e/o|ovvero",
    "similar": "o (?:equivalente|simile|affine|titolo equivalente)|equivalente|affini?|similare",
    "other_route": "equivalente|equipollente",
    "any_field": "qualsiasi (?:laurea|corso|indirizzo)",
    "headings": {
        "requirements": "requisiti|profilo(?: ricercato| del candidato)?\\b|competenze|cosa cerchiamo|il tuo profilo|titolo di studio|"
                        "formazione ed esperienza|cosa richiediamo|requisiti richiesti",
        "preferred": "titoli preferenziali|titolo preferenziale|requisiti preferenziali|costituisce titolo|nice to have|gradit[oi]",
        "tasks": "mansioni|responsabilit[aà]|attivit[aà]|compiti|descrizione (?:del ruolo|della posizione)|cosa farai|il ruolo",
        "benefits": "offriamo|cosa offriamo|benefit|vantaggi|retribuzione|stipendio|condizioni|come candidarsi",
        "about": "chi siamo|la nostra azienda|l['’]azienda|su di noi|presentazione",
    },
    "degrees": [
        (r"laurea triennale|laurea (?:di primo livello|breve)|\blaurea\b(?!\s+(?:magistrale|specialistica|a ciclo unico|di secondo livello|quinquennale|vecchio))|"
         r"diploma universitario", 6),
        (r"laurea magistrale|laurea specialistica|laurea a ciclo unico|laurea di secondo livello|laurea quinquennale|"
         r"vecchio ordinamento|master (?:universitario )?di (?:primo|secondo) livello", 7),
        (r"\bdottorato(?: di ricerca)?\b", 8),
        (r"\bits\b|istruzione tecnica superiore|diploma di tecnico superiore|\bifts\b", 5),
        (r"qualifica professionale|formazione professionale|diploma professionale|apprendistato|\biefp\b", 4),
        (r"diploma di scuola superiore|diploma di maturit[aà]|\bmaturit[aà]\b|scuola superiore", 3),
    ],
    "study_words": "laurea|diploma|titolo di studio|\\bstudi\\b|formazione|percorso di studi|corso di laurea",
    "completed": "laureat[oai]|diplomat[oai]|conseguit[oa]|completat[oa]",
    "enrolment": "student[ei]\\b|studentessa|iscritt[oai]|ultimo anno|studi in corso|in corso di (?:laurea|studi)|stai studiando",
    "or_graduate": "o neolaureat\\w+|neolaureat\\w+|o (?:recentemente )?laureat\\w+",
    "fields": {
        "computing": "informatica|scienze dell['’]informazione|sviluppo software|data science|sistemi informativi|cybersecurity|telecomunicazioni",
        "business": "economia|gestione|gestionale|contabilit[aà]|finanza|amministrazione|management|risorse umane|commercio|banca|"
                    "assicurazioni|logistica|turismo|ragioneria",
        "engineering": "ingegneria|ingegnere|meccanic\\w+|elettric\\w+|elettronic\\w+|\\bcivile\\b|industriale|meccatronica|edile",
        "mathematics and science": "matematica|fisica|chimica|biologia|statistica|scienze|biochimica|biotecnologie|geologia",
        "psychology": "psicologia",
        "marketing and communication": "marketing|comunicazione|giornalismo|pubblicit[aà]|relazioni pubbliche",
        "law": "giurisprudenza|diritto|scienze giuridiche",
        "social sciences": "scienze sociali|sociologia|scienze politiche|pedagogia|scienze dell['’]educazione|servizio sociale",
        "languages and humanities": "lettere|lingue|letteratura|storia|filosofia|linguistica|scienze umanistiche|traduzione",
        "design": "design|architettura|\\bmoda\\b",
        "health": "medicina|infermieristica|scienze infermieristiche|sanit\\w+|farmacia|fisioterapia|odontoiatria",
    },
    "hours": {
        "pattern": "(?<![\\d.,])(?P<low>\\d{1,2})(?:\\s*(?:-|–|a)\\s*(?P<high>\\d{1,2}))?\\s*ore\\s*(?:settimanali|a settimana|alla settimana|/settimana|la settimana)",
        "atmost": "fino a|massimo|max\\.?",
    },
    "internship": "stage|tirocinio|tirocinante",
    "shifts": "\\bturni\\b|\\bturno\\b|notturn[aoie]\\b|festiv[oi]|\\bweekend\\b|sabato e domenica|reperibilit[aà]|\\bnotti\\b|"
              "la sera|di sera|\\bguardia\\b|\\bguardie\\b|h24",
    "not_a_duty": "senza (?:turni|reperibilit[aà]|lavoro (?:notturno|nei festivi))|indennit[aà] di turno|maggiorazione",
    "driving": "patente(?:\\s+di\\s+guida)?",
    "not_asked": "senza|non richiesta",
    "forklift": "patentino (?:per )?carrello|carrello elevatore|muletto|carrellista",
    "registers": [
        (r"ordine dei (?:medici|infermieri|farmacisti)|\bopi\b|fnomceo", "health"),
        (r"ordine degli avvocati|albo degli avvocati", "law"),
        (r"iscrizione (?:all['’]|al\s|alla\s)\s*(?:albo|ordine)|albo (?:professionale|degli)|abilitazione (?:all['’]esercizio|professionale)|"
         r"esame di stato", ""),
    ],
    "checks": {
        "criminal record check": "casellario giudiziale|certificato penale",
        "professional driver certificate": "\\bcqc\\b|carta di qualificazione del conducente",
        "first aid certificate": "primo soccorso|\\bbls-?d?\\b",
    },
    "authorisation": "permesso di soggiorno|permesso di lavoro|autorizzazione al lavoro|diritto di lavorare|autorizzato a lavorare|visto di lavoro",
    "lives": "residente (?:a|in)|domiciliat[oa] a|risiedere a|vivere a|abiti a|risiedi a",
    "area": {
        "intro": "nell['’]ambito d[eil]\\w*|nel settore (?:di|del|della)|nel campo d\\w+|nel ruolo di|in ambito|nell['’]|nel|nella|nei|nelle|"
                 "in|come|di|con|su|presso|della|del|delle|dei",
        "filler": "pregressa|professionale|comprovata|minima|simile|rilevante|solida|maturata|significativa|specifica|documentata|"
                  "lavorativa|previa|pluriennale|preferibile|gradita",
    },
    "guard": {
        "function": "il lo la i gli le un uno una di del della dei delle e o in con per su tra fra che come è sono essere avere più "
                    "molto anche suo sua almeno",
        "verbs": "lavorare avere essere fare utilizzare gestire sviluppare assicurare svolgere partecipare",
        "generic": "esperienza esperienze ambito settore ruolo posizione simile simili equivalente anno anni minimo pregressa",
    },
    "examples": [
        {"text": "Requisiti\n- Almeno 3 anni di esperienza in contabilità",
         "expect": [{"type": "experience_years", "mandatory": True, "years": 3}]},
        {"text": "Requisiti\n- Laurea magistrale in Informatica", "expect": [{"type": "degree_level", "level": "master", "mandatory": True},
                                                                              {"type": "study_field", "fields": ["computing"]}]},
        {"text": "Requisiti\n- Patente C e CQC", "expect": [{"type": "licence", "name": "driving licence", "class": "C", "mandatory": True}]},
        {"text": "Requisiti\n- Studente iscritto a un corso di laurea\n- 25 ore settimanali",
         "expect": [{"type": "enrolment", "mandatory": True}, {"type": "hours", "low": 25, "high": 25}]},
        {"text": "Requisiti\n- Turni anche notturni e festivi", "expect": [{"type": "hours", "duty": True}]},
        {"text": "Requisiti\n- Iscrizione all'albo OPI obbligatoria", "expect": [{"type": "licence", "name": "professional registration"}]},
        {"text": "Requisiti\n- Titolo preferenziale: esperienza in marketing", "expect": [{"type": "experience_area", "mandatory": False}]},
    ],
}
