"""States, provinces and nations of the countries where a town name is most often shared, with their postal
abbreviations. Used only as evidence: "Berlin, Connecticut" is read as the United States because Connecticut is a state
there. Not a gazetteer of the world: a country not listed simply gives no such evidence."""
import re
import unicodedata

_DATA = {
    "US": "Alabama AL;Alaska AK;Arizona AZ;Arkansas AR;California CA;Colorado CO;Connecticut CT;Delaware DE;"
          "Florida FL;Georgia GA;Hawaii HI;Idaho ID;Illinois IL;Indiana IN;Iowa IA;Kansas KS;Kentucky KY;"
          "Louisiana LA;Maine ME;Maryland MD;Massachusetts MA;Michigan MI;Minnesota MN;Mississippi MS;Missouri MO;"
          "Montana MT;Nebraska NE;Nevada NV;New Hampshire NH;New Jersey NJ;New Mexico NM;New York NY;"
          "North Carolina NC;North Dakota ND;Ohio OH;Oklahoma OK;Oregon OR;Pennsylvania PA;Rhode Island RI;"
          "South Carolina SC;South Dakota SD;Tennessee TN;Texas TX;Utah UT;Vermont VT;Virginia VA;Washington WA;"
          "West Virginia WV;Wisconsin WI;Wyoming WY;District of Columbia DC;Puerto Rico PR",
    "CA": "Alberta AB;British Columbia BC;Manitoba MB;New Brunswick NB;Newfoundland and Labrador NL;Nova Scotia NS;"
          "Ontario ON;Prince Edward Island PE;Quebec QC;Québec QC;Saskatchewan SK;Northwest Territories NT;Nunavut NU;Yukon YT",
    "AU": "New South Wales NSW;Victoria VIC;Queensland QLD;Western Australia WA;South Australia SA;Tasmania TAS;"
          "Northern Territory NT;Australian Capital Territory ACT",
    "GB": "England;Scotland;Wales;Northern Ireland",
    "IN": "Andhra Pradesh;Karnataka;Kerala;Tamil Nadu;Telangana;Maharashtra;Gujarat;Rajasthan;Uttar Pradesh;Madhya Pradesh;"
          "West Bengal;Punjab;Haryana;Bihar;Odisha;Assam;Goa;Delhi;Jharkhand;Chhattisgarh;Uttarakhand;Himachal Pradesh",
    "BR": "Acre AC;Alagoas AL;Amapá AP;Amazonas AM;Bahia BA;Ceará CE;Distrito Federal DF;Espírito Santo ES;Goiás GO;"
          "Maranhão MA;Mato Grosso MT;Mato Grosso do Sul MS;Minas Gerais MG;Pará PA;Paraíba PB;Paraná PR;Pernambuco PE;"
          "Piauí PI;Rio de Janeiro RJ;Rio Grande do Norte RN;Rio Grande do Sul RS;Rondônia RO;Roraima RR;"
          "Santa Catarina SC;São Paulo SP;Sergipe SE;Tocantins TO",
    "MX": "Aguascalientes;Baja California;Campeche;Chiapas;Chihuahua;Coahuila;Colima;Durango;Guanajuato;Guerrero;Hidalgo;"
          "Jalisco;Michoacán;Morelos;Nayarit;Nuevo León;Oaxaca;Puebla;Querétaro;Quintana Roo;San Luis Potosí;Sinaloa;"
          "Sonora;Tabasco;Tamaulipas;Tlaxcala;Veracruz;Yucatán;Zacatecas",
    "DE": "Baden-Württemberg;Bayern;Bavaria;Brandenburg;Hessen;Hesse;Mecklenburg-Vorpommern;Niedersachsen;Lower Saxony;"
          "Nordrhein-Westfalen;North Rhine-Westphalia;Rheinland-Pfalz;Rhineland-Palatinate;Saarland;Sachsen;Saxony;"
          "Sachsen-Anhalt;Saxony-Anhalt;Schleswig-Holstein;Thüringen;Thuringia",
    "AT": "Burgenland;Kärnten;Carinthia;Niederösterreich;Oberösterreich;Salzburg;Steiermark;Styria;Tirol;Tyrol;Vorarlberg",
    "CH": "Aargau;Bern;Basel-Stadt;Basel-Landschaft;Fribourg;Geneva;Genève;Graubünden;Lucerne;Luzern;Ticino;Valais;Vaud;Zürich",
    "ES": "Andalucía;Andalusia;Aragón;Asturias;Cantabria;Cataluña;Catalonia;Galicia;Comunidad Valenciana;País Vasco;Basque Country",
    "AR": "Buenos Aires;Córdoba;Mendoza;Santa Fe;Tucumán;Salta",
    "PK": "Punjab;Sindh;Balochistan;Khyber Pakhtunkhwa;Islamabad Capital Territory",
    "NG": "Lagos State;Kano State;Rivers State;Oyo State;Abuja Federal Capital Territory",
    "ZA": "Gauteng;Western Cape;Eastern Cape;KwaZulu-Natal;Limpopo;Mpumalanga;Free State;North West",
}


def _fold(text):
    text = unicodedata.normalize("NFKD", str(text).casefold())
    return " ".join(re.sub(r"[^\w]+", " ", "".join(c for c in text if not unicodedata.combining(c))).split())


_NAMES, _ABBREVIATIONS = {}, {}
for _country, _text in _DATA.items():
    for _item in _text.split(";"):
        _words = _item.split()
        if len(_words) > 1 and re.fullmatch(r"[A-Z]{2,3}", _words[-1]) and _country in ("US", "CA", "AU"):
            _name, _abbr = " ".join(_words[:-1]), _words[-1]
            _ABBREVIATIONS.setdefault(_abbr, []).append((_country, _name))
        else:
            _name = _item
        _NAMES.setdefault(_fold(_name), []).append((_country, _name))


def read(text):
    """-> [(country code, subdivision name)] a trailing part such as "Connecticut" or "CT" may mean; [] when none.
    A postal abbreviation counts only in capitals, so "in" and "or" stay words."""
    word = str(text or "").strip().rstrip(".")
    if re.fullmatch(r"[A-Z]{2,3}", word):
        return list(_ABBREVIATIONS.get(word, []))
    return list(_NAMES.get(_fold(word), []))
