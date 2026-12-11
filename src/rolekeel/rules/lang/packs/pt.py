"""Portuguese (Portugal and Brazil). See fr.py for the meaning of every key."""
DATA = {
    "code": "pt",
    "name": "Portuguese",
    "stopwords": "o a os as de da do das dos e em um uma que para com por no na nos nas se seu sua nosso nossa é são mais não ao à "
                 "equipa equipe vaga",
    "languages": {
        "english": "ingl[eê]s", "german": "alem[aã]o", "french": "franc[eê]s", "spanish": "espanhol", "portuguese": "portugu[eê]s",
        "italian": "italiano", "dutch": "holand[eê]s|neerland[eê]s", "polish": "polaco", "swedish": "sueco", "russian": "russo",
        "turkish": "turco", "arabic": "[aá]rabe", "chinese": "chin[eê]s|mandarim", "japanese": "japon[eê]s", "hindi": "hindi",
        "urdu": "urdu",
    },
    "level_words": {
        "native": "nativo|nativa|l[ií]ngua materna|materna|bil[ií]ngue|bilinguismo",
        "c1": "fluente|flu[eê]ncia|excelente|dom[ií]nio|perfeito",
        "b2": "avan[cç]ado|bom n[ií]vel|bom\\b|boa\\b",
        "b1": "intermedi[aá]rio|interm[eé]dio|m[eé]dio",
        "a2": "b[aá]sico|elementar|no[cç][oõ]es",
    },
    "years": {
        "unit": "anos?",
        "experience": "experi[eê]ncia",
        "numbers": {"um": 1, "uma": 1, "dois": 2, "duas": 2, "três": 3, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6,
                    "sete": 7, "oito": 8, "nove": 9, "dez": 10},
        "to": "a",
    },
    "minimum": "pelo menos|no m[ií]nimo|m[ií]nim[oa]|mais de",
    "several": "v[aá]rios anos|s[oó]lida experi[eê]ncia|vasta experi[eê]ncia|experi[eê]ncia (?:significativa|comprovada)",
    "no_experience": "(?:sem|nenhuma)\\s+(?:\\w+\\s+){0,2}?experi[eê]ncia|n[aã]o (?:se )?exige experi[eê]ncia|"
                     "experi[eê]ncia\\s+(?:n[aã]o|dispens)\\w*",
    "age": "maior(?:es)? de|anos de idade",
    "required": "obrigat[oó]ri[oa]s?|exigid[oa]s?|imprescind[ií]vel|indispens[aá]vel|necess[aá]ri[oa]s?|requerid[oa]s?|deve\\b|requisito",
    "wished": "desej[aá]vel|diferencial|valorizad[oa]|valoriza-se|mais-valia|um plus|preferencialmente|idealmente|prefer[ií]vel|"
              "opcional|bem-vind\\w+|constitui vantagem|vantagem",
    "candidate": "voc[eê]|tens|possui|disp[oõ]e|procuramos|busca-se|cursando|est[aá]s a (?:frequentar|estudar)",
    "about_us": "^\\W*(?:somos|a nossa (?:empresa|equipa)|nossa (?:empresa|equipe)|com mais de \\d+ anos|desde \\d{4}|fundad[oa] em)",
    "or_words": "ou|e/ou",
    "similar": "ou (?:equivalente|similar|afins?)|equivalente|[aá]reas? afins?",
    "other_route": "equivalente|equival[eê]ncia",
    "any_field": "qualquer (?:curso|[aá]rea|forma[cç][aã]o)",
    "headings": {
        "requirements": "requisitos|perfil(?: do candidato| procurado| requerido)?\\b|o que procuramos|o que esperamos|"
                        "compet[eê]ncias|habilita[cç][oõ]es|qualifica[cç][oõ]es|forma[cç][aã]o e experi[eê]ncia|o que precisas",
        "preferred": "desej[aá]vel|diferenciais?|ser[aá] valorizado|nice to have|opcional|mais-valia",
        "tasks": "fun[cç][oõ]es|responsabilidades|atribui[cç][oõ]es|tarefas|descri[cç][aã]o da vaga|descri[cç][aã]o da fun[cç][aã]o",
        "benefits": "oferecemos|o que oferecemos|benef[ií]cios|vantagens|remunera[cç][aã]o|sal[aá]rio|condi[cç][oõ]es|como candidatar",
        "about": "sobre n[oó]s|quem somos|sobre a empresa|a nossa empresa|a empresa",
    },
    "degrees": [
        (r"\blicenciatura\b|\bbacharelato\b|\bbacharelado\b|\bgradua[cç][aã]o\b|\blicenciad[oa]\b|ensino superior|"
         r"curso superior|forma[cç][aã]o superior", 6),
        (r"\bmestrado\b|\bmestre\b|p[oó]s-gradua[cç][aã]o|especializa[cç][aã]o", 7),
        (r"\bdoutoramento\b|\bdoutorado\b|\bdoutor\b", 8),
        (r"\bctesp\b|curso t[eé]cnico superior profissional|curso superior de tecnologia", 5),
        (r"curso t[eé]cnico|ensino profissional|curso profissional|forma[cç][aã]o profissional|ensino t[eé]cnico", 4),
        (r"ensino secund[aá]rio|ensino m[eé]dio|12\.?\s?[ºo] ano", 3),
    ],
    "study_words": "forma[cç][aã]o|gradua[cç][aã]o|licenciatura|\\bcurso\\b|estudos|habilita[cç][oõ]es|diploma",
    "completed": "licenciad[oa]|formad[oa]|conclu[ií]d[oa]|graduad[oa]|diplomad[oa]|titulad[oa]",
    "enrolment": "estudante|matriculad[oa]|a frequentar|frequentando|cursando|[uú]ltimo ano|universit[aá]rio\\b|aluno|a cursar",
    "or_graduate": "ou (?:rec[eé]m-)?(?:formad|licenciad|graduad)|rec[eé]m-formad",
    "fields": {
        "computing": "inform[aá]tica|ci[eê]ncias da computa[cç][aã]o|sistemas de informa[cç][aã]o|desenvolvimento de software|"
                     "ci[eê]ncia de dados|ciberseguran",
        "business": "gest[aã]o|economia|contabilidade|finan[cç]as|administra[cç][aã]o|recursos humanos|com[eé]rcio|auditoria|banca|"
                    "log[ií]stica|turismo|hotelaria|ci[eê]ncias empresariais",
        "engineering": "engenharia|engenheiro|mec[aâ]nica|el[eé]tric\\w+|eletr[oó]nic\\w+|\\bcivil\\b|mecatr[oó]nica|industrial",
        "mathematics and science": "matem[aá]tica|f[ií]sica|qu[ií]mica|biologia|estat[ií]stica|ci[eê]ncias|bioqu[ií]mica|biotecnologia|geologia",
        "psychology": "psicologia",
        "marketing and communication": "marketing|comunica[cç][aã]o|jornalismo|publicidade|rela[cç][oõ]es p[uú]blicas",
        "law": "direito|jur[ií]dic\\w+",
        "social sciences": "ci[eê]ncias sociais|sociologia|ci[eê]ncias pol[ií]ticas|educa[cç][aã]o|pedagogia|servi[cç]o social",
        "languages and humanities": "letras|l[ií]nguas|literatura|hist[oó]ria|filosofia|lingu[ií]stica|humanidades|tradu[cç][aã]o",
        "design": "design|arquitetura|arquitectura|\\bmoda\\b",
        "health": "medicina|enfermagem|sa[uú]de|farm[aá]cia|fisioterapia|odontologia",
    },
    "hours": {
        "pattern": "(?<![\\d.,])(?P<low>\\d{1,2})(?:\\s*(?:-|–|a)\\s*(?P<high>\\d{1,2}))?\\s*horas?\\s*(?:semanais|(?:por|/|na|a)\\s*semana)",
        "atmost": "at[eé]|m[aá]ximo|m[aá]x\\.?",
    },
    "internship": "est[aá]gio|estagi[aá]rio",
    "shifts": "turnos?|\\bnoites?\\b|fins? de semana|feriados|plant[aã]o|plant[oõ]es|trabalho (?:noturno|nocturno)|noturno|nocturno",
    "not_a_duty": "sem (?:turnos|plant[oõ]es|trabalho (?:noturno|ao fim de semana))|subs[ií]dio de turno|adicional noturno",
    "driving": "carta de condu[cç][aã]o|\\bcnh\\b|carteira (?:nacional )?de habilita[cç][aã]o|carteira de motorista",
    "not_asked": "sem|n[aã]o [eé] necess[aá]ria",
    "forklift": "empilhador|empilhadeira",
    "registers": [
        (r"ordem dos (?:m[eé]dicos|enfermeiros|advogados|engenheiros|farmac[eê]uticos|psic[oó]logos|arquitetos|arquitectos|contabilistas)|"
         r"c[eé]dula profissional|inscri[cç][aã]o na ordem|\bcrea\b|\bcrm\b|\boab\b|\bcoren\b|\bcrc\b|\bcrp\b|\bcrf\b", ""),
    ],
    "checks": {
        "criminal record check": "registo criminal|antecedentes criminais",
        "professional driver certificate": "\\bcam\\b(?=[^.;]{0,40}aptid)|certificado de aptid[aã]o profissional|\\bccp\\b",
        "first aid certificate": "primeiros socorros",
    },
    "authorisation": "autoriza[cç][aã]o de (?:trabalho|resid[eê]ncia)|visto de trabalho|permiss[aã]o de trabalho|direito de trabalhar|"
                     "t[ií]tulo de resid[eê]ncia",
    "lives": "residir em|morar em|residente em|domiciliad[oa] em",
    "area": {
        "intro": "em [aá]rea de|na [aá]rea d[eao]s?|no setor de|no sector de|em fun[cç][oõ]es de|na fun[cç][aã]o de|"
                 "em|na|no|nas|nos|da|do|das|dos|de|como|com",
        "filler": "pr[eé]via|profissional|comprovada|m[ií]nima|similar|relevante|s[oó]lida|anterior|significativa",
    },
    "guard": {
        "function": "o a os as um uma uns umas de da do das dos e ou em no na nos nas com por para sobre entre até que como é são ser "
                    "estar ter mais muito também seu sua",
        "verbs": "trabalhar ter ser estar fazer utilizar gerir desenvolver assegurar realizar participar",
        "generic": "experiência experiencia área áreas setor sector cargo vaga função similar semelhante equivalente ano anos mínimo prévia diferencial",
    },
    "examples": [
        {"text": "Requisitos\n- Pelo menos 4 anos de experiência em análise financeira",
         "expect": [{"type": "experience_years", "mandatory": True, "years": 4}]},
        {"text": "Requisitos\n- Mestrado em Engenharia", "expect": [{"type": "degree_level", "level": "master", "mandatory": True},
                                                                   {"type": "study_field", "fields": ["engineering"]}]},
        {"text": "Requisitos\n- CNH categoria B", "expect": [{"type": "licence", "name": "driving licence", "mandatory": True}]},
        {"text": "Requisitos\n- Estudante universitário\n- 20 horas semanais",
         "expect": [{"type": "enrolment", "mandatory": True}, {"type": "hours", "low": 20, "high": 20}]},
        {"text": "Requisitos\n- Trabalho por turnos e aos fins de semana", "expect": [{"type": "hours", "duty": True}]},
        {"text": "Requisitos\n- Inscrição na Ordem dos Médicos", "expect": [{"type": "licence", "name": "professional registration"}]},
        {"text": "Requisitos\n- Experiência prévia em vendas é um diferencial", "expect": [{"type": "experience_area", "mandatory": False}]},
    ],
}
