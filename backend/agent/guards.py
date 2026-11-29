"""Topic guard (free, keyword-based) and number guard (from Dalila).

topic_guard(message) -> "on" | "off" | "unsure"
- "on": procurement / AFI vocabulary -> agent
- "off": clearly off-topic and no procurement word -> polite refusal, no LLM call
- "unsure": the agent decides (prompt rule)

number_guard: every number shown to the user must come from a tool result or the user's own words.
"""
import re
import unicodedata

_ON = re.compile(
    r"\b(ao|appels?|offres?|march[eé]s?|soumission\w*|tenders?|procurement|d[eé]lais?|[eé]ch[eé]ances?|retards?|"
    r"alertes?|d[eé]clarations?|jalons?|projets?|entrepreneurs?|investisseurs?|lots?|attribu\w*|infructueux|"
    r"[eé]valuation|commissions?|ouverture|contr[oô]le|seuils?|ttc|proc[eé]dures?|simplifi[eé]e?s?|d[eé]cret|"
    r"articles?|art|onmp|haicop|tuneps|cahiers?|charges|cautionnement|r[eè]glement|d[eé]compte|paiement|"
    r"mandatement|avenant|r[eé]ception|validit[eé]|j120|t[aâ]ches?|agents?|approbation|approuv\w*|afi|"
    r"tableau|dashboard|statut|achats?|acheter|acqu[eé]rir|acquisitions?|commandes?|commander|fournitures?|"
    r"buy|buying|purchase|nechri|nchri|pcs?|ordinateurs?|laptops?|imprimantes?|travaux|construction|[eé]tudes?|"
    r"(?:ال|بال|و|ب|ف|لل)?(?:صفق\w*|عروض|طلب|آجال|اجال|أجل|اجل|تأخير|مشروع|مشاريع|لجن\w*|فصل|أمر|امر|"
    r"تونيبس|ضمان|ختم|إجراء\w*|اجراء\w*|مبسط\w*|أشغال|اشغال|دراس\w*|تزود|مقسط|قسط|استلام|تصريح|"
    r"مستثمر|مقاول\w*|عتب\w*|سقف|اقتناء|شراء|نشري|حواسيب|حاسوب\w*))\b", re.I)
_OFF = re.compile(
    r"\b(football|foot|match|messi|ronaldo|esperance|club africain|ligue|coupe du monde|election\w*|politi\w*|"
    r"guerre|religion|recette|cuisine|couscous|meteo|m[eé]t[eé]o|blague|joke|weather|recipe|poem|po[eè]me|"
    r"chanson|film|movie|"
    r"(?:ال|بال|و|ب|ف)?(?:كر[ةه]|مبارا[ةه]|انتخاب\w*|سياس\w*|حرب|طقس|نكت[ةه]|طبخ))\b", re.I)
_MATH = re.compile(r"\b\d+\s*[-+*/x×÷^]\s*\d+\b|\b(equation|d[eé]riv[eé]e|int[eé]grale|solve)\b", re.I)


def _clean(text: str) -> str:
    return unicodedata.normalize("NFC", text.lower())


def topic_guard(message: str) -> str:
    text = _clean(message)
    if _ON.search(text):
        return "on"
    if _OFF.search(text) or _MATH.search(text):
        return "off"
    return "unsure"


# ---------- number guard ----------
# Integers below 10 are ignored ("3 options", "étape 2"): too common to check, low risk.

_URL = re.compile(r"https?://\S+|www\.\S+")
_NUMBER = re.compile(r"(?<![\w.,])\d{1,3}(?:[   ]\d{3})+(?:[.,]\d+)?(?![\w])|(?<![\w])\d+(?:[.,]\d+)?")
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")


def extract_numbers(text: str) -> list[tuple[str, float]]:
    """-> [(as written, value)] outside links. '450 000' -> 450000, '70,5' -> 70.5."""
    text = _URL.sub(" ", text.translate(_AR_DIGITS))
    found = []
    for m in _NUMBER.finditer(text):
        raw = m.group(0)
        compact = re.sub(r"[   ]", "", raw).replace(",", ".")
        try:
            found.append((raw, float(compact)))
        except ValueError:
            continue
    return found


def _values(texts: list[str]) -> set[float]:
    values: set[float] = set()
    for t in texts:
        for _, v in extract_numbers(t):
            values.add(round(v, 3))
        for m in re.finditer(r"\d+", t.translate(_AR_DIGITS)):  # parts of dates / refs: "2026-10-18", "11/2026"
            values.add(float(m.group(0)))
    return values


def number_guard(answer: str, tool_outputs: list[str], allowed_texts: list[str]) -> list[str]:
    """-> numbers in `answer` not found in tool outputs or allowed texts. [] = OK."""
    allowed = _values(tool_outputs + allowed_texts)
    bad = []
    for raw, value in extract_numbers(answer):
        if value < 10 and value.is_integer():
            continue
        if round(value, 3) in allowed:
            continue
        # "100,000" / "100.000": English or dotted thousands, also read as 100000 if that is what the tools said
        if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", raw.strip()) and float(re.sub(r"[.,]", "", raw)) in allowed:
            continue
        bad.append(raw.strip())
    return bad
