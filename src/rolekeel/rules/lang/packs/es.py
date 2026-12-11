"""Spanish (Spain and Latin America). See fr.py for the meaning of every key."""
DATA = {
    "code": "es",
    "name": "Spanish",
    "stopwords": "el la los las de y en un una que para con por del se su sus nuestro nuestra es son al lo como más nuestro "
                 "equipo trabajo puesto buscamos",
    "languages": {
        "english": "ingl[eé]s", "german": "alem[aá]n", "french": "franc[eé]s", "spanish": "espa[nñ]ol|castellano",
        "portuguese": "portugu[eé]s", "italian": "italiano", "dutch": "neerland[eé]s|holand[eé]s", "polish": "polaco",
        "swedish": "sueco", "russian": "ruso", "turkish": "turco", "arabic": "[aá]rabe", "chinese": "chino|mandar[ií]n",
        "japanese": "japon[eé]s", "hindi": "hindi", "urdu": "urdu",
    },
    "level_words": {
        "native": "nativo|lengua materna|materna|biling[uü]e|biling[uü]ismo|madrelingua",
        "c1": "fluido|fluidez|excelente|perfecto|dominio|alto nivel|nivel alto",
        "b2": "avanzado|buen nivel|buenas?|bueno|nivel medio-alto",
        "b1": "intermedio|nivel medio|conversacional",
        "a2": "b[aá]sico|elemental|nociones",
    },
    "years": {
        "unit": "a[nñ]os?",
        "experience": "experiencia",
        "numbers": {"un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
                    "ocho": 8, "nueve": 9, "diez": 10},
        "to": "a",
    },
    "minimum": "al menos|como m[ií]nimo|m[ií]nimo|m[ií]nima|m[aá]s de|por lo menos",
    "several": "varios a[nñ]os|amplia experiencia|s[oó]lida experiencia|experiencia (?:previa )?significativa",
    "no_experience": "(?:sin|ninguna|no se (?:requiere|exige|pide|necesita))\\s+(?:[\\wáéíóú]+\\s+){0,2}?experiencia|"
                     "experiencia\\s+no\\s+(?:requerida|necesaria|exigida)",
    "age": "mayor(?:es)? de|a[nñ]os de edad",
    "required": "obligatori[oa]s?|imprescindible|indispensable|requerid[oa]s?|exigid[oa]s?|necesari[oa]s?|se requiere|se exige|"
                "debe|deber[aá]s|excluyente",
    "wished": "deseable|se valora(?:r[aá])?|valorable|valorad[oa]|apreciad[oa]|un plus|preferiblemente|idealmente|de preferencia|"
              "opcional|bienvenid\\w+|como plus|diferencial",
    "candidate": "usted|tienes|dispones|cuentas con|eres|buscamos|se busca|ser[aá]s|est[aá]s (?:cursando|estudiando)|posees|dominas",
    "about_us": "^\\W*(?:somos|nuestra (?:empresa|compañ[ií]a|organizaci[oó]n)|con m[aá]s de \\d+ a[nñ]os|desde \\d{4}|fundad[oa] en)",
    "or_words": "o|u|y/o|ya sea",
    "similar": "o (?:similar|equivalente|afines?|a fin)|equivalente|titulaci[oó]n equivalente|afines?",
    "other_route": "equivalente|equivalencia",
    "any_field": "cualquier (?:titulaci[oó]n|carrera|disciplina)",
    "headings": {
        "requirements": "requisitos|perfil(?: del candidato| buscado| requerido)?\\b|qu[eé] buscamos|buscamos|lo que buscamos|"
                        "tu perfil|tienes|competencias|formaci[oó]n y experiencia|se requiere|qu[eé] necesitas|conocimientos",
        "preferred": "se valorar[aá]|valorable|deseable|nice to have|opcional|se valora|ser[aá] un plus|como plus",
        "tasks": "funciones|responsabilidades|tareas|descripci[oó]n del puesto|qu[eé] har[aá]s|tu rol|misi[oó]n",
        "benefits": "ofrecemos|qu[eé] ofrecemos|beneficios|ventajas|retribuci[oó]n|salario|condiciones|c[oó]mo aplicar|proceso de selecci[oó]n",
        "about": "sobre nosotros|qui[eé]nes somos|acerca de|sobre la empresa|nuestra empresa|la empresa",
    },
    "degrees": [
        (r"\bgrado\s+(?:en|universitario)\b|\blicenciatura\b|\blicenciad[oa]\b|\bdiplomatura\b|ingenier[ií]a t[eé]cnica|"
         r"titulaci[oó]n universitaria|t[ií]tulo universitario|estudios universitarios|carrera universitaria", 6),
        (r"(?<!scrum )(?<!project )\bm[aá]ster\b(?!\s+(?:scrum|class|chef))|\bposgrado\b|\bpostgrado\b|ingenier[ií]a superior|ingeniero superior", 7),
        (r"\bdoctorado\b|\bdoctora?\s+en\b|tesis doctoral", 8),
        (r"ciclo formativo de grado superior|t[eé]cnico superior|\bgrado superior\b|\bfp superior\b|tecn[oó]logo", 5),
        (r"formaci[oó]n profesional|\bfp\b|ciclo formativo de grado medio|\bgrado medio\b|t[eé]cnico medio", 4),
        (r"\bbachillerato\b|\bbachiller\b|\beso\b", 3),
    ],
    "study_words": "titulaci[oó]n|formaci[oó]n|estudios|carrera|\\bgrado\\b|licenciatura|diplomatura|t[ií]tulo",
    "completed": "titulad[oa]|graduad[oa]|licenciad[oa]|finalizad[oa]|diplomad[oa]|egresad[oa]",
    "enrolment": "estudiante|matriculad[oa]|cursando|[uú]ltimo curso|estudiando|alumn[oa]",
    "or_graduate": "o (?:reci[eé]n )?(?:titulad|graduad|egresad)|reci[eé]n (?:titulad|graduad)",
    "fields": {
        "computing": "inform[aá]tica|sistemas de informaci[oó]n|ciencias de la computaci[oó]n|desarrollo de software|telem[aá]tica|"
                     "ciberseguridad|ciencia de datos",
        "business": "administraci[oó]n de empresas|\\bade\\b|econom[ií]a|empresariales|finanzas|contabilidad|gesti[oó]n|comercio|"
                    "recursos humanos|banca|log[ií]stica|turismo|hosteler[ií]a|auditor[ií]a",
        "engineering": "ingenier[ií]a|ingeniero|industrial|mec[aá]nica|el[eé]ctric\\w+|electr[oó]nic\\w+|mecatr[oó]nica|\\bcivil\\b|"
                       "telecomunicaciones",
        "mathematics and science": "matem[aá]ticas?|f[ií]sica|qu[ií]mica|biolog[ií]a|estad[ií]stica|ciencias|bioqu[ií]mica|"
                                   "biotecnolog[ií]a|geolog[ií]a",
        "psychology": "psicolog[ií]a",
        "marketing and communication": "marketing|comunicaci[oó]n|periodismo|publicidad|relaciones p[uú]blicas",
        "law": "derecho|jur[ií]dic\\w+",
        "social sciences": "ciencias sociales|sociolog[ií]a|ciencias pol[ií]ticas|educaci[oó]n|pedagog[ií]a|trabajo social|magisterio",
        "languages and humanities": "filolog[ií]a|letras|humanidades|historia|filosof[ií]a|ling[uü][ií]stica|traducci[oó]n",
        "design": "dise[nñ]o|arquitectura|\\bmoda\\b",
        "health": "medicina|enfermer[ií]a|salud|farmacia|fisioterapia|odontolog[ií]a|sanitari\\w+",
    },
    "hours": {
        "pattern": "(?<![\\d.,])(?P<low>\\d{1,2})(?:\\s*(?:-|–|a)\\s*(?P<high>\\d{1,2}))?\\s*horas?\\s*(?:semanales|(?:a|por|/)\\s*(?:la\\s+)?semana)",
        "atmost": "hasta|m[aá]ximo|m[aá]x\\.?",
    },
    "internship": "pr[aá]cticas|becari[oa]|beca",
    "shifts": "turnos?|\\bnoches?\\b|fines? de semana|festivos|guardias?|nocturn[oa]s?|horario rotativo",
    "not_a_duty": "sin (?:turnos|guardias|trabajo (?:nocturno|en fines de semana))|plus de (?:turnicidad|nocturnidad)",
    "driving": "(?:carn[eé]t?|permiso|licencia) de conducir|permiso\\s+(?:[A-E]|C\\+E)(?![\\w+])|carn[eé]\\s+[A-E](?![\\w+])",
    "not_asked": "sin|no se requiere",
    "forklift": "carretillero|carretilla elevadora|carretillas?",
    "registers": [
        (r"colegiad[oa]|colegiaci[oó]n|colegio (?:oficial )?de|n[uú]mero de colegiado|habilitaci[oó]n profesional|"
         r"matr[ií]cula profesional|tarjeta profesional|\bcopnia\b|\bcolegiatura\b", ""),
    ],
    "checks": {
        "criminal record check": "antecedentes penales|delitos de naturaleza sexual",
        "professional driver certificate": "certificado\\s+cap\\b|certificado de aptitud profesional|tarjeta de cualificaci[oó]n del conductor",
        "first aid certificate": "primeros auxilios",
    },
    "authorisation": "permiso de trabajo|autorizaci[oó]n de trabajo|residencia legal|permiso de residencia|autorizaci[oó]n para trabajar|"
                     "derecho a trabajar|visado de trabajo|permiso para trabajar",
    "lives": "residir en|residente en|vivir en|vives en|domiciliad[oa] en",
    "area": {
        "intro": "en el (?:[aá]rea|sector|campo|[aá]mbito) de|en puestos de|en el|en la|en las|en los|en un|en una|en|"
                 "del|de la|de|como|con|sobre|relacionada con",
        "filler": "previa|profesional|laboral|demostrable|comprobable|m[ií]nima|similar|relevante|acreditada|probada|s[oó]lida|amplia",
    },
    "guard": {
        "function": "el la los las un una unos unas de del al y o u en con por para sobre entre desde hasta que como es son ser "
                    "estar tener más muy también sus su",
        "verbs": "trabajar tener ser estar hacer utilizar manejar gestionar desarrollar asegurar realizar participar",
        "generic": "experiencia área áreas sector puesto puestos similar similares equivalente año años mínimo previa",
    },
    "examples": [
        {"text": "Requisitos\n- Mínimo 3 años de experiencia en contabilidad",
         "expect": [{"type": "experience_years", "mandatory": True, "years": 3}]},
        {"text": "Requisitos\n- Máster en Economía", "expect": [{"type": "degree_level", "level": "master", "mandatory": True},
                                                               {"type": "study_field", "fields": ["business"]}]},
        {"text": "Requisitos\n- Carné de conducir C+E obligatorio",
         "expect": [{"type": "licence", "name": "driving licence", "class": "CE", "mandatory": True}]},
        {"text": "Requisitos\n- Estudiante de último curso de grado\n- 20 horas semanales",
         "expect": [{"type": "enrolment", "mandatory": True}, {"type": "hours", "low": 20, "high": 20}]},
        {"text": "Requisitos\n- Turnos rotativos, noches y fines de semana", "expect": [{"type": "hours", "duty": True}]},
        {"text": "Requisitos\n- Colegiado en el Colegio Oficial de Enfermería", "expect": [{"type": "licence", "name": "professional registration"}]},
        {"text": "Requisitos\n- Se valorará experiencia en reparto", "expect": [{"type": "experience_area", "mandatory": False}]},
    ],
}
