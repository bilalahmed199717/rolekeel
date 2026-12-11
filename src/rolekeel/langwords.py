"""Everyday words, letters and word endings of the seven languages a document can be written in.

Only data: wording.py scores a line with it. A word that several languages share counts for each of them in
proportion (a word in two lexicons is worth half), so what tells Spanish from Portuguese, Dutch from German or French
from Italian is the words and endings that only one of them has. Add a word here, never a special case in the code.
Everything is lower case; apostrophes split a word ("d'une" is "d" and "une").
"""

LEXICON = {
    "en": """experience education skills languages internship native university degree present current the and of to in for with on at by from as an a is are was were be been into across per over under through
        their our my his her its that this these those who which has have had it or not also all more most new first
        within between during using used based about after before all both each other such than then there where
        while will would can could should may must up out off only very well own same i we you they he she them us
        team teams customer customers client clients project projects management manager managed report reports
        tool tools support training trained worked work working led lead built build responsible duties daily weekly
        monthly yearly role roles staff members people sales service services department company business process
        processes data system systems quality safety rules records meals weekends colleagues shop store night
        analysed analyzed prepared checked helped answered kept ran wrote maintained translated coordinated
        introduced delivered handled supervised assisted organised organized developed designed improved reduced
        increased supported
        salary benefits benefit accommodation insurance commission bonus overtime uniform shifts shift apply applicants
        applicant vacancy wanted required licence license certificate certified preferred immediate start joiner
        flight flights tickets ticket annual leave medical furnished transport meals tips full part time hours hotel
        front desk housekeeping receptionist waiter bartender barista driver supervisor warehouse accountant nurse
        teacher engineer designer executive assistant officer operator technician mechanic cashier cleaner clerk
        agent advisor adviser consultant specialist coordinator administrator supervisor visa degree bachelor master
        portfolio probation package competitive tax free budget budgets forecasting reporting audit leads targets
        negotiation closing property estate real""".split(),
    "de": """berufserfahrung ausbildung sprachen kenntnisse fähigkeiten studium muttersprache heute hochschule universität praktikum kenntnissen erfahrung der die das den dem des ein eine einen einem einer eines und oder mit für von zu im in am an auf aus bei
        nach vor über unter durch ohne pro zur zum zwischen sowie als auch nicht wie wird werden wurde wurden ist sind
        war waren hat haben habe ich wir sie er es sich mein meine meinen unser unsere ihre seiner seine dieser diese
        dieses jeder alle allen neue neuen neues erste ersten bei beim vom ins ans aufs team teams kunden kunde
        kundenberatung mitarbeiter mitarbeitende mitarbeitenden leitung leiter erstellung pflege
        durchgeführt betreut verantwortlich verantwortung aufgaben tätigkeiten tätig arbeit zusammenarbeit
        bearbeitung abstimmung auswertung kontrolle wartung übersetzung unterlagen
        patienten bewohner post anfragen angebote angeboten
        rechnungen laden
        vorschriften sicherheit maschinen mahlzeiten körperpflege unterstützung zubereitung
        besprechungen protokolle verwaltungsakten systems systems""".split(),
    "fr": """expérience professionnelle formation langues compétences stage langue maternelle université diplôme aujourd'hui le la les l un une des du de d au aux et ou en dans pour avec sans sur sous par chez entre vers que qu qui
        quoi dont où ce cet cette ces se sa son ses leur leurs mon ma mes notre nos votre vos je j tu il elle on nous
        vous ils elles ne n pas plus très aussi été être est sont était ont avoir fait faire a à y s c m t
        jusqu lors après avant pendant depuis comme mise place suivi accueil gestion encadrement rédaction
        préparation participation réalisation animation coordination contrôle entretien traduction analyse
        équipe équipes clients client magasin caisse commandes comptes rendus réunion dossiers administratifs
        patients élèves courrier repas soins résidents ateliers enfants quartier auprès
        produits ventes résultats direction machines
        sécurité documents techniques service qualité""".split(),
    "es": """experiencia profesional formación idiomas competencias prácticas lengua materna universidad titulación actualidad el la los las un una unos unas de del al y o e en con sin para por sobre entre desde hasta hacia que quien
        cuyo donde como se su sus mi mis nuestro nuestra nuestros nuestras yo nosotros ellos ella es son era fue
        han ha he hemos sido ser estar está están muy más también ya lo le les este esta estos estas ese esa
        gestión atención coordinación redacción control documentación impartí preparación
        elaboración participación revisión análisis mantenimiento traducción responsable equipo equipos clientes
        cliente tienda caja pedidos reuniones semanales pacientes alumnos primaria talleres lectura
        correspondencia comidas cuidados higiene residentes facturación formación
        calidad productos ventas resultados dirección máquinas cumplimiento
        normas seguridad documentos técnicos departamento fines semana durante años""".split(),
    "pt": """experiência profissional formação idiomas competências estágio língua materna universidade licenciatura atualidade o a os as um uma uns umas de do da dos das no na nos nas ao aos à às e ou em com sem para por sobre entre
        desde até que quem cujo onde como se seu sua seus suas meu minha meus minhas nosso nossa eu nós eles elas
        é são era foi há ter tem têm sido ser estar está estão muito mais também já lhe este esta estes estas
        esse essa pelo pela pelos pelas gestão atendimento coordenação redação controlo
        controle documentação preparação elaboração participação verificação análise manutenção tradução
        responsável equipa equipe equipas clientes cliente loja caixa encomendas reuniões semanais doentes
        alunos ensino básico aulas leitura correspondência refeições cuidados higiene residentes
        formação qualidade produtos vendas
        resultados direção máquinas cumprimento normas segurança documentos técnicos departamento
        fins semana durante anos dei""".split(),
    "it": """esperienza professionale istruzione formazione lingue competenze tirocinio madrelingua università laurea oggi il lo la i gli le un uno una di del dello della dei degli delle a al allo alla ai agli alle da dal dallo
        dalla dai dagli dalle in nel nello nella nei negli nelle con su sul sullo sulla sui per tra fra e ed o che
        chi cui dove come si suo sua suoi sue mio mia miei mie nostro nostra nostri nostre io noi loro è sono era
        stato stata ho ha hanno abbiamo essere avere molto più anche già ci questo questa questi queste quello
        quella l dell nell all sull un gestione accoglienza coordinamento controllo
        documentazione preparazione partecipazione verifica analisi manutenzione traduzione responsabile
        gruppo squadra clienti cliente negozio cassa ordini riunioni settimanali pazienti alunni scuola
        primaria laboratori lettura servizio telefonico posta pasti igiene personale ospiti
        fatturazione formazione qualità prodotti prima vendite
        risultati direzione rispetto norme sicurezza documenti tecnici fine settimana
        durante anni tenuto""".split(),
    "nl": """werkervaring ervaring opleiding opleidingen talen vaardigheden medewerker heden moedertaal hogeschool universiteit beantwoorden diploma stage vrijwilligerswerk de het een van en of in op aan met zonder voor door over onder tussen naar bij uit tot om dat die dit deze
        wie wat waar hoe zich zijn haar hun mijn onze ons ik wij jij je u hij zij ze het is zijn was waren heeft
        hebben had hadden worden wordt werd werden niet ook nog meer zeer erg al als dan maar gaf
        ontvangst beheer hulp
        controle analyse onderhoud vertaling verantwoordelijk team klanten klant winkel
        medewerkers systeem orderopvolging wekelijkse vergaderingen administratieve dossiers patiënten
        leerlingen basisschool telefonische post maaltijden verzorging bewoners opleiding
        kwaliteit producten
        presentatie directie machines technische documenten
        leesworkshops""".split(),
}

# letters that point to a language: {letter: {language: weight}}
MARKS = {
    "ß": {"de": 2.0}, "ä": {"de": 1.0}, "ö": {"de": 1.0}, "ü": {"de": 1.0},
    "ñ": {"es": 2.0}, "¿": {"es": 2.0}, "¡": {"es": 2.0},
    "ã": {"pt": 2.0}, "õ": {"pt": 2.0},
    "œ": {"fr": 2.0}, "ê": {"fr": 0.5, "pt": 0.5}, "ô": {"fr": 0.5, "pt": 0.5}, "î": {"fr": 1.0}, "û": {"fr": 1.0},
    "â": {"fr": 0.4, "pt": 0.4}, "è": {"fr": 0.5, "it": 0.5}, "ù": {"fr": 0.5, "it": 0.5}, "ç": {"fr": 0.5, "pt": 0.5},
    "ò": {"it": 1.0}, "ì": {"it": 1.0}, "ë": {"nl": 0.8, "fr": 0.4}, "ï": {"nl": 0.8, "fr": 0.4},
    "à": {"fr": 0.3, "it": 0.3, "pt": 0.3},
}

# word endings (checked on words of six letters or more): (ending, {language: weight})
ENDINGS = (
    ("ung", {"de": 0.8}), ("ungen", {"de": 0.8}), ("keit", {"de": 0.8}), ("heit", {"de": 0.6, "nl": 0.0}),
    ("schaft", {"de": 0.8, "nl": 0.0}), ("lich", {"de": 0.6}), ("isch", {"de": 0.5}), ("ische", {"de": 0.5}),
    ("ieren", {"de": 0.5}), ("iert", {"de": 0.5}),
    ("heid", {"nl": 0.9}), ("schap", {"nl": 0.9}), ("lijk", {"nl": 0.9}), ("lijke", {"nl": 0.9}),
    ("iteit", {"nl": 0.9}), ("atie", {"nl": 0.6}),
    ("ción", {"es": 1.0}), ("ciones", {"es": 1.0}), ("idad", {"es": 0.8}), ("idades", {"es": 0.8}),
    ("miento", {"es": 0.8}), ("mientos", {"es": 0.8}),
    ("ção", {"pt": 1.0}), ("ções", {"pt": 1.0}), ("idade", {"pt": 0.8}), ("idades", {"pt": 0.8}),
    ("mento", {"pt": 0.5, "it": 0.5}), ("mentos", {"pt": 0.6}),
    ("zione", {"it": 1.0}), ("zioni", {"it": 1.0}), ("ità", {"it": 0.9}), ("mente", {"it": 0.3, "es": 0.3, "pt": 0.3}),
    ("tion", {"fr": 0.5, "en": 0.4}), ("tions", {"fr": 0.6, "en": 0.3}), ("ité", {"fr": 0.9}), ("ités", {"fr": 0.9}),
    ("ment", {"fr": 0.5}), ("ments", {"fr": 0.5}), ("eur", {"fr": 0.5}), ("eurs", {"fr": 0.5}),
    ("euse", {"fr": 0.8}), ("ique", {"fr": 0.5}), ("iques", {"fr": 0.5}), ("aire", {"fr": 0.6}), ("aires", {"fr": 0.6}),
    ("ing", {"en": 0.4, "nl": 0.3}), ("ity", {"en": 0.8}), ("ed", {"en": 0.4}), ("ly", {"en": 0.3}),
    ("ness", {"en": 0.8}), ("ship", {"en": 0.6}), ("ful", {"en": 0.6}),
)
