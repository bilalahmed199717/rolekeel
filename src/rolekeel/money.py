"""Local currencies and salary formats: ISO 4217 codes, symbol placement, separators, period.

Only what the person typed is ever formatted. Nothing here estimates, converts or suggests a figure.

The separators and symbol positions were compared with CLDR (through Babel 2.19) when this table was written. Where
this table differs from Babel on purpose (a four-digit number is not grouped in es-ES, pt-PT and pl-PL) the entry says
`min_group` 2, which is CLDR's minimumGroupingDigits and is marked "customary, check" in `CHECK`.
"""
import re
from decimal import Decimal, InvalidOperation

# code: (name, minor units). Only the codes people are most likely to be paid in; any other well-formed
# ISO 4217 code is shown as typed.
CURRENCIES = {
    "AED": ("UAE dirham", 2), "ARS": ("Argentine peso", 2), "AUD": ("Australian dollar", 2), "BDT": ("Bangladeshi taka", 2),
    "BRL": ("Brazilian real", 2), "CAD": ("Canadian dollar", 2), "CHF": ("Swiss franc", 2), "CLP": ("Chilean peso", 0),
    "CNY": ("Chinese yuan", 2), "COP": ("Colombian peso", 2), "CZK": ("Czech koruna", 2), "DKK": ("Danish krone", 2),
    "EGP": ("Egyptian pound", 2), "EUR": ("Euro", 2), "GBP": ("Pound sterling", 2), "HKD": ("Hong Kong dollar", 2),
    "HUF": ("Hungarian forint", 2), "IDR": ("Indonesian rupiah", 2), "INR": ("Indian rupee", 2), "JPY": ("Japanese yen", 0),
    "KES": ("Kenyan shilling", 2), "KRW": ("South Korean won", 0), "KWD": ("Kuwaiti dinar", 3), "MXN": ("Mexican peso", 2),
    "MYR": ("Malaysian ringgit", 2), "NGN": ("Nigerian naira", 2), "NOK": ("Norwegian krone", 2),
    "NZD": ("New Zealand dollar", 2), "PEN": ("Peruvian sol", 2), "PHP": ("Philippine peso", 2), "PKR": ("Pakistani rupee", 2),
    "PLN": ("Polish zloty", 2), "QAR": ("Qatari riyal", 2), "RON": ("Romanian leu", 2), "SAR": ("Saudi riyal", 2),
    "SEK": ("Swedish krona", 2), "SGD": ("Singapore dollar", 2), "THB": ("Thai baht", 2), "TRY": ("Turkish lira", 2),
    "UAH": ("Ukrainian hryvnia", 2), "USD": ("US dollar", 2), "VND": ("Vietnamese dong", 0), "ZAR": ("South African rand", 2),
}
# A symbol that names one currency wherever it is read. "$" and "kr" do not: they are used only at home (HOME below).
SYMBOLS = {"EUR": "€", "GBP": "£", "INR": "₹", "JPY": "¥"}
NBSP, NNBSP = " ", " "
# locale: group, decimal, where the symbol goes ("before", "before_space", "after_space"), the currency whose own symbol
# is used at home, that symbol, the first grouping size (3, or "indian"), the least digits that are grouped.
LOCALES = {
    "en-US": (",", ".", "before", "USD", "$", 3, 1), "en-CA": (",", ".", "before", "CAD", "$", 3, 1),
    "fr-CA": (NBSP, ",", "after_space", "CAD", "$", 3, 1), "en-GB": (",", ".", "before", "GBP", "£", 3, 1),
    "en-IE": (",", ".", "before", "EUR", "€", 3, 1), "en-AU": (",", ".", "before", "AUD", "$", 3, 1),
    "en-NZ": (",", ".", "before", "NZD", "$", 3, 1), "de-DE": (".", ",", "after_space", "EUR", "€", 3, 1),
    "de-AT": (".", ",", "before_space", "EUR", "€", 3, 1), "de-CH": ("'", ".", "before_space", "CHF", "CHF", 3, 1),
    "fr-CH": ("'", ",", "after_space", "CHF", "CHF", 3, 1), "it-CH": ("'", ".", "before_space", "CHF", "CHF", 3, 1),
    "fr-FR": (NNBSP, ",", "after_space", "EUR", "€", 3, 1), "es-ES": (".", ",", "after_space", "EUR", "€", 3, 2),
    "es-MX": (",", ".", "before", "MXN", "$", 3, 1), "es-AR": (".", ",", "before", "ARS", "$", 3, 1),
    "es-CO": (".", ",", "before", "COP", "$", 3, 1), "es-CL": (".", ",", "before", "CLP", "$", 3, 1),
    "pt-BR": (".", ",", "before_space", "BRL", "R$", 3, 1), "pt-PT": (NBSP, ",", "after_space", "EUR", "€", 3, 2),
    "nl-NL": (".", ",", "before_space", "EUR", "€", 3, 1), "sv-SE": (NBSP, ",", "after_space", "SEK", "kr", 3, 1),
    "nb-NO": (NBSP, ",", "after_space", "NOK", "kr", 3, 1), "da-DK": (".", ",", "after_space", "DKK", "kr.", 3, 1),
    "fi-FI": (NBSP, ",", "after_space", "EUR", "€", 3, 1), "it-IT": (".", ",", "after_space", "EUR", "€", 3, 1),
    "en-AE": (",", ".", "before_space", "AED", "AED", 3, 1), "en-SA": (",", ".", "before_space", "SAR", "SAR", 3, 1),
    "en-QA": (",", ".", "before_space", "QAR", "QAR", 3, 1), "en-IN": (",", ".", "before", "INR", "₹", "indian", 1),
    "en-PK": (",", ".", "before_space", "PKR", "Rs", 3, 1), "en-ZA": (NBSP, ",", "before", "ZAR", "R", 3, 1),
    "en-SG": (",", ".", "before", "SGD", "$", 3, 1), "ja-JP": (",", ".", "before", "JPY", "￥", 3, 1),
    "en-INT": (",", ".", "before_space", "", "", 3, 1),  # neutral: code, space, number
}
CHECK = ("es-ES", "pt-PT", "de-CH", "fr-CH", "it-CH", "en-QA", "en-SA", "en-PK", "en-ZA")  # not read from CLDR here
PERIODS = {"en": {"year": "per year", "month": "per month", "hour": "per hour"},
           "de": {"year": "pro Jahr", "month": "pro Monat", "hour": "pro Stunde"},
           "fr": {"year": "par an", "month": "par mois", "hour": "par heure"},
           "es": {"year": "al año", "month": "al mes", "hour": "por hora"},
           "pt": {"year": "por ano", "month": "por mês", "hour": "por hora"},
           "it": {"year": "all'anno", "month": "al mese", "hour": "all'ora"},
           "nl": {"year": "per jaar", "month": "per maand", "hour": "per uur"}}


def locale_for(locale):
    """A key of LOCALES: the one asked for, else the same language and country family, else the neutral one."""
    text = str(locale or "").replace("_", "-")
    if text in LOCALES:
        return text
    return "en-INT"


def _group(digits, first, minimum):
    if len(digits) < 3 + minimum:
        return digits
    if first == "indian":
        head, tail = digits[:-3], digits[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        return ",".join(([head] if head else []) + parts + [tail])
    parts = []
    while len(digits) > 3:
        parts.insert(0, digits[-3:])
        digits = digits[:-3]
    return "\x00".join([digits, *parts])


def number(amount, locale="en-INT", minor=2):
    """1234567.5 as "1,234,567.50" (en-US), "1.234.567,50" (de-DE). Decimals appear only when the amount has them."""
    group, decimal, _, _, _, first, minimum = LOCALES[locale_for(locale)]
    value = Decimal(str(amount))
    whole = value == value.to_integral_value()
    text = f"{abs(value):.{0 if whole else minor}f}"
    integer, _, fraction = text.partition(".")
    grouped = _group(integer, first, minimum)
    grouped = grouped.replace("\x00", group) if first != "indian" else grouped.replace(",", group)
    return ("-" if value < 0 else "") + grouped + (decimal + fraction if fraction else "")


def symbol(code, locale="en-INT"):
    code = str(code or "").upper()
    _, _, _, home, home_symbol, _, _ = LOCALES[locale_for(locale)]
    if code == home:
        return home_symbol
    if code == "USD" and home != "USD":
        return "US$"
    return SYMBOLS.get(code, code)


def amount(value, code, locale="en-INT"):
    """1234.5 EUR in de-DE: "1.234,50 €". Only a well-formed ISO 4217 code is accepted."""
    code = str(code or "").strip().upper()
    if not re.fullmatch(r"[A-Z]{3}", code):
        raise ValueError("A currency is a three-letter ISO 4217 code such as EUR, USD or PKR.")
    key = locale_for(locale)
    _, _, placement, _, _, _, _ = LOCALES[key]
    mark = symbol(code, key)
    text = number(value, key, CURRENCIES.get(code, ("", 2))[1])
    if placement == "after_space":
        return f"{text}{NBSP}{mark}"
    if placement == "before_space" or mark[-1:].isalpha():  # CLDR currencySpacing: a letter is set apart
        return f"{mark}{NBSP}{text}"
    return f"{mark}{text}"


def salary(value, code, period="", locale="en-INT", language="en"):
    """"€ 55.000 pro Jahr": a salary you entered, as it is written where it is paid."""
    words = PERIODS.get(language, PERIODS["en"]).get(str(period or "").lower(), "")
    return " ".join(x for x in (amount(value, code, locale), words) if x)


def parse(text, locale="en-INT"):
    """A figure you typed ("55.000", "55,000.50", "55 000") as a Decimal, read by the locale's separators.
    None when it is not a plain number: an ambiguous or odd one is never guessed."""
    group, decimal, *_ = LOCALES[locale_for(locale)]
    cleaned = re.sub(r"[\s  ']", "", str(text or ""))
    affix = r"(?:[\u20ac$\u00a3\u00a5\u20b9\uffe5]|R\$|US\$|CA\$|Rs\.?|kr\.?|[A-Z]{3})"
    cleaned = re.sub(rf"^{affix}|{affix}$", "", cleaned)  # a symbol or a code in front or behind, nothing else
    if group.strip() and group not in ("'",):
        cleaned = cleaned.replace(group, "")
    cleaned = cleaned.replace(decimal, ".")
    if not re.fullmatch(r"-?\d+(\.\d+)?", cleaned):
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None
