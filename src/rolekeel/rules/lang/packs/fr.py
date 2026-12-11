"""French. A complete example of a language pack: copy this file, translate the patterns, run the pack test.

Every string is a regular-expression fragment matched without regard to case. Keep the lists to what the language
really writes in postings; a pattern that is too wide reads sentences that ask nothing.
"""
DATA = {
    "code": "fr",
    "name": "French",
    # very frequent words: they recognise the language of a sentence (at least 15)
    "stopwords": "le la les des et vous nous pour avec dans une est sur votre notre aux du qui que par ou sont vos nos plus "
                 "cette un au en de est ce ses leur être avoir faire",
    # how this language writes the names of languages (regex per language)
    "languages": {
        "english": "anglais", "german": "allemand", "french": "fran[cç]ais", "spanish": "espagnol", "portuguese": "portugais",
        "italian": "italien", "dutch": "n[ée]erlandais|hollandais", "polish": "polonais", "swedish": "su[ée]dois",
        "russian": "russe", "turkish": "turc", "arabic": "arabe", "chinese": "chinois|mandarin", "japanese": "japonais",
        "hindi": "hindi", "urdu": "ourdou",
    },
    # words for a level of a language (CEFR letters such as B2 and the common exams are read without a list)
    "level_words": {
        "native": "langue maternelle|bilingue|bilinguisme|natif|maternelle",
        "c1": "courant|couramment|ma[iî]trise|excellent|tr[eè]s bon|parfaite",
        "b2": "bon niveau|bonne connaissance|bonnes connaissances|avanc[ée]|bon\\b|bonne\\b",
        "b1": "interm[ée]diaire|moyen|niveau moyen",
        "a2": "notions|basique|d[ée]butant|scolaire|[ée]l[ée]mentaire",
    },
    "years": {
        "unit": "ans?|ann[ée]es?",
        "experience": "exp[ée]riences?",
        "numbers": {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
                    "neuf": 9, "dix": 10},
        "to": "à|a",
    },
    "minimum": "au moins|minimum|minimale?|au minimum|mini\\b|plus de",
    "several": "plusieurs ann[ée]es|exp[ée]rience (?:significative|confirm[ée]e|solide)|solide exp[ée]rience",
    "no_experience": "(?:aucune|pas d['’]|sans|nulle)\\s+(?:[\\wéèê]+\\s+){0,2}?exp[ée]rience|exp[ée]rience\\s+non\\s+"
                     "(?:exig[ée]e|requise|n[ée]cessaire)|d[ée]butants?\\s+(?:accept[ée]s?|bienvenus?)",
    "age": "âg[ée]e?s? de|majeur|ans r[ée]volus|ans minimum d['’]âge",
    # wording of a demand and of a wish
    "required": "obligatoire|exig[ée]e?s?|requis(?:e|es)?|indispensable|imp[ée]ratif|imp[ée]rativement|n[ée]cessaires?|"
                "incontournable|pr[ée]-?requis|doit|devez",
    "wished": "appr[ée]ci[ée]e?s?|un plus|un atout|atouts?\\b|souhait[ée]e?s?|souhaitable|id[ée]alement|de pr[ée]f[ée]rence|"
              "pr[ée]f[ée]rable|bienvenue?s?|un avantage|facultatif|optionnel|si possible",
    "candidate": "vous (?:avez|disposez|justifiez|poss[ée]dez|ma[iî]trisez|[êe]tes|b[ée]n[ée]ficiez|parlez|d[ée]tenez|pr[ée]parez|[ée]tudiez)|"
                 "nous recherchons|titulaire d",
    "about_us": "^\\W*(?:nous (?:sommes|avons|comptons)|notre (?:entreprise|soci[ée]t[ée]|groupe|[ée]quipe)|depuis \\d+ ans|fond[ée]e? en)",
    "or_words": "ou|et/ou|soit",
    "similar": "ou (?:[ée]quivalent|similaire|comparable)|[ée]quivalent|ou (?:un )?dipl[ôo]me [ée]quivalent",
    "other_route": "(?:ou|\\+) (?:exp[ée]rience|formation) [ée]quivalente|[ée]quivalence",
    "any_field": "toutes? (?:les )?(?:fili[èe]res|disciplines|formations)|quelle que soit (?:la|sa) (?:fili[èe]re|formation)",
    # headings of the sections of a posting
    "headings": {
        "requirements": "profil(?: recherch[ée]| requis)?\\b|votre profil|vous [êe]tes\\b|comp[ée]tences(?: requises| recherch[ée]es)?\\b|"
                        "qualifications|pr[ée]-?requis|ce que nous recherchons|ce que vous apportez|vos atouts|exigences|"
                        "conditions requises|formation et exp[ée]rience|ce que vous avez|exp[ée]rience et formation",
        "preferred": "(?:est|sont|serait|seraient) un plus|atouts?\\W*$|appr[ée]ci[ée]s?\\W*$|un plus\\W*$|id[ée]alement|nice to have",
        "tasks": "missions?\\b|vos missions|vos responsabilit[ée]s|responsabilit[ée]s|description du poste|le poste\\W*$|vos t[âa]ches|"
                 "ce que vous ferez|au quotidien|votre r[ôo]le",
        "benefits": "nous offrons|ce que nous offrons|nous vous offrons|avantages|r[ée]mun[ée]ration|salaire|nous proposons|"
                    "pourquoi nous rejoindre|ce que nous vous proposons|comment postuler|candidater",
        "about": "[àa] propos|qui sommes[- ]nous|notre entreprise|notre soci[ée]t[ée]|pr[ée]sentation de|l['’]entreprise|notre histoire",
    },
    # degrees and diplomas: (pattern, ISCED level); see rules/qualifications.py
    "degrees": [
        (r"\blicence\b|\blicence professionnelle\b", 6),
        (r"\bmast[eè]re\b|\bdea\b|\bdess\b|dipl[ôo]me d['’]ing[ée]nieur|[ée]cole d['’]ing[ée]nieur|grande [ée]cole|"
         r"\bing[ée]nieur d['’]", 7),
        (r"\bdoctorat\b|\bth[èe]se\b", 8),
        (r"\bbts\b|\bdut\b|\bbut\b|\bdeug\b|\bdts\b", 5),
        (r"\bcap\b|\bbep\b|titre professionnel|\bbac pro\b", 4),
        (r"\bbaccalaur[ée]at\b|\bbac\b(?!\s?\+)", 3),
        (r"dipl[ôo]me universitaire|[ée]tudes sup[ée]rieures|enseignement sup[ée]rieur|dipl[ôo]me sup[ée]rieur", 6),
    ],
    "study_words": "dipl[ôo]me|formation|[ée]tudes|cursus|fili[èe]re|sp[ée]cialit[ée]|bac\\s?\\+\\s?\\d",
    "completed": "dipl[ôo]m[ée]|titulaire|obtenu|termin[ée]|achev[ée]|valid[ée]",
    "enrolment": "(?:vous [êe]tes|[êe]tes) (?:actuellement )?(?:[ée]tudiante?|en cours d['’][ée]tudes|inscrite?)|[ée]tudiante?s? en\\b|"
                 "inscrite?s? (?:en|dans|[àa])\\b|vous pr[ée]parez (?:une|un)\\b|en derni[èe]re ann[ée]e|en cours de (?:licence|master)|"
                 "vous [ée]tudiez|vous poursuivez des [ée]tudes",
    "or_graduate": "ou (?:jeune )?dipl[ôo]m[ée]|r[ée]cemment dipl[ôo]m[ée]",
    "anyone": "ou en reconversion",
    "fields": {
        "computing": "informatique|g[ée]nie logiciel|d[ée]veloppement logiciel|science des donn[ée]es|data science|syst[èe]mes? d['’]information|"
                     "num[ée]rique|cybers[ée]curit[ée]|r[ée]seaux",
        "business": "gestion|commerce|comptabilit\\w+|finance\\w*|[ée]conom\\w+|management|ressources humaines|\\brh\\b|"
                    "administration des affaires|audit|banque|assurance|logistique|vente|tourisme|h[ôo]tellerie",
        "engineering": "ing[ée]nierie|g[ée]nie (?:civil|m[ée]canique|[ée]lectrique|industriel)|m[ée]canique|[ée]lectro\\w*|[ée]lectronique|"
                       "m[ée]catronique|maintenance industrielle|b[âa]timent|travaux publics",
        "mathematics and science": "math[ée]matiques|physique|chimie|biologie|statistiques?|sciences?(?! humaines| sociales| de l['’][ée]ducation)|"
                                   "biochimie|biotechnolog\\w+|sciences de la vie|g[ée]ologie",
        "psychology": "psycholog\\w+",
        "marketing and communication": "marketing|communication|journalisme|m[ée]dias|relations publiques|publicit[ée]",
        "law": "droit|juridique|sciences juridiques",
        "social sciences": "sciences sociales|sociologie|sciences politiques|sciences de l['’][ée]ducation|travail social|p[ée]dagogie",
        "languages and humanities": "lettres|langues|litt[ée]rature|histoire|philosophie|linguistique|sciences humaines",
        "design": "design|architecture|arts appliqu[ée]s",
        "health": "m[ée]decine|soins infirmiers|sant[ée]|pharmacie|infirmi\\w+|kin[ée]sith[ée]rapie|param[ée]dical",
    },
    "hours": {
        "pattern": "(?<![\\d.,])(?P<low>\\d{1,2})(?:\\s*(?:-|–|à)\\s*(?P<high>\\d{1,2}))?\\s*(?:h\\b|heures?)\\s*"
                   "(?:(?:/|par\\s*)?(?:semaine|sem\\b)|hebdomadaires?)",
        "atmost": "jusqu['’]à|maximum|max\\.?|au plus",
    },
    "internship": "stage|stagiaire",
    "shifts": "horaires? (?:d[ée]cal[ée]s?|variables?|de nuit)|travail (?:de nuit|post[ée]|en [ée]quipes?|le week-?end)|\\bnuits?\\b|"
              "week-?ends?|jours f[ée]ri[ée]s|astreintes?|3x8|2x8|\\brotations?\\b|\\bgardes?\\b",
    "not_a_duty": "pas de (?:travail )?(?:le )?(?:week-?end|nuit)|sans astreinte|jamais|(?:prime|majoration|indemnit\\w+)\\s+(?:de |pour )?(?:nuit|week)",
    "driving": "permis\\s+de\\s+conduire|permis\\s+(?:[A-E]|VL|PL)(?![\\w+])",
    "not_asked": "sans|pas de|aucun",
    "forklift": "\\bcaces\\b|chariots? [ée]l[ée]vateurs?",
    "registers": [
        (r"ordre (?:national |r[ée]gional |d[ée]partemental )?des (?:infirmi\w+|m[ée]decins|pharmaciens|sages-femmes|"
         r"kin[ée]sith[ée]rapeutes|chirurgiens-dentistes)|dipl[ôo]me d['’][ée]tat d['’]?"
         r"(?:infirmi\w*|aide-soignant\w*|sage-femme|kin[ée]sith\w*|[ée]ducateur\w*)|\brpps\b|\badeli\b|\boni\b", "health"),
        (r"barreau|ordre des avocats|\bcapa\b", "law"),
        (r"ordre des (?:architectes|experts[- ]comptables)|carte professionnelle", ""),
    ],
    "checks": {
        "criminal record check": "casier judiciaire|extrait de casier|v[ée]rification des ant[ée]c[ée]dents|honorabilit[ée]",
        "professional driver certificate": "\\bfimo\\b|\\bfco\\b|carte de qualification de conducteur",
        "electrical authorisation": "habilitations? [ée]lectriques?",
        "first aid certificate": "\\bpsc1\\b|\\bsst\\b|brevet de secourisme",
    },
    "authorisation": "autorisation de travail|permis de travail|titre de s[ée]jour|droit de travailler|autoris[ée]e? [àa] travailler|"
                     "r[ée]sider l[ée]galement|visa de travail",
    "lives": "vous (?:habitez|r[ée]sidez|vivez) (?:[àa]|en|dans la r[ée]gion de)|domicili[ée]e? [àa]",
    "area": {
        "intro": "dans le domaine (?:de|du|des)|dans l['’]|dans le|dans la|dans les|dans|en|de la|du|des|de|d['’]|"
                 "comme|en tant que|au poste de|sur|avec|autour de",
        "filler": "professionnelle|significative|confirm[ée]e|r[ée]ussie|solide|minimum|requise|pr[ée]alable|similaire|exig[ée]e|"
                  "pr[ée]f[ée]rable|probante",
    },
    "guard": {
        "function": "le la les l un une des du de d en au aux et ou à a dans sur avec pour par chez comme que qui est sont être "
                    "avoir plus très bien aussi",
        "verbs": "travailler avoir être faire utiliser maîtriser gérer développer assurer réaliser participer",
        "generic": "expérience domaine domaines poste postes similaire similaires équivalent année années minimum solide bonne bon",
    },
    # sentences with their expected reading: they are the pack's own test (tests/test_language_packs.py)
    "examples": [
        {"text": "Profil\n- 3 ans d'expérience minimum en comptabilité générale",
         "expect": [{"type": "experience_years", "mandatory": True, "years": 3}]},
        {"text": "Profil\n- Master en informatique", "expect": [{"type": "degree_level", "mandatory": True, "level": "master"},
                                                                  {"type": "study_field", "fields": ["computing"]}]},
        {"text": "Profil\n- Permis B exigé", "expect": [{"type": "licence", "mandatory": True, "name": "driving licence"}]},
        {"text": "Profil\n- Permis C souhaité", "expect": [{"type": "licence", "mandatory": False, "name": "driving licence",
                                                              "class": "C"}]},
        {"text": "Profil\n- Vous êtes étudiant en Master\n- 20 heures par semaine",
         "expect": [{"type": "enrolment", "mandatory": True}, {"type": "hours", "low": 20, "high": 20}]},
        {"text": "Profil\n- Horaires décalés, week-ends et nuits", "expect": [{"type": "hours", "duty": True}]},
        {"text": "Profil\n- Inscription à l'Ordre des infirmiers", "expect": [{"type": "licence", "name": "professional registration"}]},
    ],
}
