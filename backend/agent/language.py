"""Language + script detection (8 languages) and arabizi -> Arabic letters. Keyword rules, no LLM call.

detect(message, history) -> (lang, script)
  lang:   fr, en, ar (standard Arabic), tn (Tunisian), dz (Algerian), ly (Libyan), de, tr
  script: latin | arabic   (Tunisian/Algerian/Libyan can be either: arabizi = latin)
"""
import re
from typing import Optional

_ARABIC_CHARS = re.compile(r"[؀-ۿ]")
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _words(*items: str) -> re.Pattern:
    return re.compile(r"(?<![\w])(" + "|".join(items) + r")(?![\w])", re.I)


# --- Arabic letters: dialect markers ---
_TN_AR = _words("نحب", "نحبش", "شنوة", "شنوا", "شنية", "برشا", "باش", "فما", "فمة", "فماش", "قداش", "توة", "ياسر",
                "مازال", "علاش", "وقتاش", "كيفاش", "بالڨدا", "نجم", "تنجم", "ماناش", "عندكمش", "يعيشك", "متاع", "متع")
_DZ_AR = _words("واش", "بزاف", "راني", "راك", "كاين", "كاش", "ديال", "دروك", "بصح", "نتاع", "شحال", "وين راه")
_LY_AR = _words("شن", "نبي", "نبو", "هلبه", "هلبا", "توا", "باهي", "علاش لا", "شنو", "وين", "مش", "كيف حالك")

# --- Latin letters ---
_ARABIZI_DIGIT_WORD = re.compile(r"(?<![\w])[a-z]*[23579][a-z]+[a-z0-9]*|[a-z]+[23579](?![\w])", re.I)
_TN_LAT = _words("n7eb", "nheb", "n7ebb", "chnowa", "chnoua", "chnia", "chniya", "9adech", "9adeh", "kadech", "famma",
                 "fama", "famech", "barcha", "behi", "bech", "mta3", "mte3", "3andkom", "3andek", "ya3tik", "choufli",
                 "ena", "enti", "inti", "tawa", "taw", "9at3a", "gat3a", "lmante9a", "mante9a", "soum", "mouch", "mich",
                 "kifech", "3lech", "win", "yesser", "brabi", "3aychek", "sa7a", "nlawej")
_DZ_LAT = _words("wesh", "wech", "bezzaf", "bzaf", "rani", "kayen", "kayn", "derwek", "drwk", "ntaa", "bessah",
                 "chhal", "chehal", "khoya", "sahbi")
_LY_LAT = _words("shen", "shenu", "nabi", "nabbi", "halba", "hlba", "bahi", "tawwa", "kifash")
_DE = _words("ich", "und", "der", "die", "das", "ist", "sind", "nicht", "ein", "eine", "wie", "was", "wo", "gibt",
             "es", "haben", "suche", "grundstück", "grundstueck", "preis", "fläche", "industriegebiet", "bitte", "danke",
             "hallo", "guten", "kostet", "mit", "für")
_TR = _words("ve", "bir", "bu", "için", "icin", "ne", "nedir", "var", "mı", "mi", "mu", "arsa", "fiyat", "fiyatı",
             "sanayi", "bölge", "bölgesi", "nerede", "kaç", "merhaba", "teşekkürler", "istiyorum", "arıyorum", "metrekare")
_EN = _words("the", "is", "are", "what", "where", "how", "i", "want", "need", "land", "price", "plot", "please", "hello",
             "hi", "which", "do", "you", "have", "much", "available", "can", "with", "near", "of", "in", "for")
_FR = _words("le", "la", "les", "un", "une", "des", "je", "vous", "est", "sont", "quel", "quelle", "quels", "prix",
             "terrain", "bonjour", "pour", "dans", "à", "au", "du", "de", "et", "combien", "cherche", "avez", "zone",
             "où", "merci", "salut", "comment", "lot", "lots")
_DE_CHARS = re.compile(r"[äöüß]", re.I)
_TR_CHARS = re.compile(r"[şğıİ]")


def _count(p: re.Pattern, text: str) -> int:
    return len(p.findall(text))


def detect_once(message: str) -> Optional[tuple[str, str]]:
    """-> (lang, script), or None if the message is too short to tell (e.g. 'ok', '?')."""
    text = message.strip()
    if _ARABIC_CHARS.search(text):
        scores = {"tn": _count(_TN_AR, text), "dz": _count(_DZ_AR, text), "ly": _count(_LY_AR, text)}
        best = max(scores, key=scores.get)
        return (best if scores[best] > 0 else "ar"), "arabic"

    low = text.lower()
    scores = {
        "tn": _count(_TN_LAT, low) * 2 + len(_ARABIZI_DIGIT_WORD.findall(low)),
        "dz": _count(_DZ_LAT, low) * 2,
        "ly": _count(_LY_LAT, low) * 2,
        "de": _count(_DE, low) + 3 * len(_DE_CHARS.findall(text)),
        "tr": _count(_TR, low) + 3 * len(_TR_CHARS.findall(text)),
        "en": _count(_EN, low),
        "fr": _count(_FR, low),
    }
    if scores["dz"] or scores["ly"]:  # dialect words win over the generic arabizi score
        scores["tn"] = max(0, scores["tn"] - 1)
    best = max(scores, key=scores.get)
    if scores[best] == 0:
        return None
    return best, "latin"


def detect(message: str, history: Optional[list[dict]] = None) -> tuple[str, str]:
    """Language of the message; for short/unclear messages, the last clear user message decides; default fr."""
    found = detect_once(message)
    if found:
        return found
    for h in reversed(history or []):
        if h.get("role") == "user":
            found = detect_once(h.get("content", ""))
            if found:
                return found
    return "fr", "latin"


LANG_NAMES = {
    "fr": "French", "en": "English", "ar": "Modern Standard Arabic", "tn": "Tunisian Arabic (Derja)",
    "dz": "Algerian Arabic (Darja)", "ly": "Libyan Arabic", "de": "German", "tr": "Turkish",
}


def reply_instruction(lang: str, script: str) -> str:
    """One explicit line for the system prompt (much more reliable than a general rule)."""
    name = LANG_NAMES.get(lang, "French")
    if lang in ("tn", "dz", "ly") and script == "latin":
        return (f"LANGUAGE: reply in {name} written ONLY in Latin letters with digits (arabizi: 3, 7, 9), like the user. "
                "No Arabic letters. Avoid French words when a Derja word exists. Keep zone names as written in the tools. "
                "Style only (N = numbers from tools): 'Famma N 9at3a mawjoudin f <zone>, soum el metre N dinar. "
                "El mesa7a mte3hom mel N m² l N m².'")
    if lang in ("tn", "dz", "ly"):
        return f"LANGUAGE: reply in {name} written in Arabic letters, like the user."
    if lang == "ar":
        return "LANGUAGE: reply in Modern Standard Arabic, Arabic letters."
    return f"LANGUAGE: reply in {name}. Keep references, names and article numbers as written in the tools."


# ---------- arabizi -> Arabic letters (for search; rough but consistent) ----------

_MULTI = [("ch", "ش"), ("sh", "ش"), ("gh", "غ"), ("kh", "خ"), ("th", "ث"), ("dh", "ذ"), ("ou", "و"), ("oo", "و"),
          ("ee", "ي"), ("aa", "ا"), ("ei", "ي"), ("ai", "اي")]
_SINGLE = {"2": "ء", "3": "ع", "5": "خ", "7": "ح", "8": "غ", "9": "ق", "a": "ا", "b": "ب", "t": "ت", "j": "ج",
           "d": "د", "r": "ر", "z": "ز", "s": "س", "f": "ف", "q": "ق", "k": "ك", "l": "ل", "m": "م", "n": "ن",
           "h": "ه", "w": "و", "y": "ي", "i": "ي", "e": "", "o": "و", "u": "و", "g": "ڨ", "v": "ف", "p": "ب", "x": "كس"}


def _word_to_arabic(word: str) -> str:
    out, i, w = [], 0, word.lower()
    while i < len(w):
        pair = w[i:i + 2]
        hit = next((ar for lat, ar in _MULTI if pair == lat), None)
        if hit:
            out.append(hit)
            i += 2
            continue
        ch = w[i]
        if ch == "e" and i == 0:
            out.append("ا")  # initial vowel
        elif ch in ("a", "e", "i", "o", "u") and 0 < i < len(w) - 1:
            out.append(_SINGLE[ch] if ch in ("i", "o", "u") else "")  # short a/e are not written
        else:
            out.append(_SINGLE.get(ch, ch))
        i += 1
    return "".join(out)


def arabizi_to_arabic(text: str) -> str:
    """'n7eb 9at3a f sfax' -> 'نحب قطعا ف سفاكس'. Only latin words are converted; numbers alone are kept."""
    def conv(m: re.Match) -> str:
        word = m.group(0)
        return word if word.isdigit() else _word_to_arabic(word)
    return re.sub(r"[A-Za-z0-9]+", conv, text.translate(_ARABIC_DIGITS))
