import re

BAD_WORDS = [
    # User-specified roots & exact variants
    "dnx",
    "din",
    "dinax",
    "dinaxuy",
    "dinahuy",
    "dinaxui",
    "dinahui",
    "idinaxuy",
    "idinahuy",
    "idinax",
    "idinah",
    "naxuy",
    "nahuy",
    "naxui",
    "nahui",
    "naxxuy",
    "nahxuy",
    "naxuya",
    "nahuya",
    "nax",
    "nx",
    "xuy",
    "huy",
    "xui",
    "hui",
    "xuyna",
    "huyna",
    "xuynya",
    "huynya",
    "oxuy",
    "ohuy",
    "axuy",
    "ahuy",
    # onangni / onani / onagi / oneni & phonetic/dialect variants
    "onangni",
    "onengni",
    "onaingni",
    "onangizni",
    "onangani",
    "onagani",
    "onani",
    "oneni",
    "onagi",
    "onayni",
    "oneyni",
    "onashini",
    # poshol / pashol variants
    "poshol",
    "pashol",
    "posholnaxuy",
    "pasholnaxuy",
    "posholnahuy",
    "pasholnahuy",
    # skiy / sik variants
    "skiy",
    "skey",
    "skay",
    "skish",
    "skaman",
    "skib",
    "skayin",
    "sik",
    "siki",
    "sikey",
    "sikay",
    "sikim",
    "sikish",
    "siktir",
    "sikaman",
    "sikib",
    "sikti",
    "sikdi",
    "sikdim",
    # xxx & common gamer chat profanities
    "xxx",
    "blya",
    "blyat",
    "blyad",
    "suka",
    "cyka",
    "pidr",
    "pidar",
    "pidaraz",
    "pidaras",
    "gandon",
    "gondon",
    "dalbayob",
    "dalboyob",
    "dolboyob",
    "dalbayop",
    "jalab",
    "jalap",
    "jallab",
    "qotoq",
    "qotaq",
    "kotak",
    "kotoq",
    "ko't",
    "kot",
    "eblan",
    "yeban",
    "haromi",
    "xaromi",
    "chmo",
]

# Longest words first so compound words match before shorter substrings.
_BAD_WORDS_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_])(?:"
    + "|".join(re.escape(w) for w in sorted(BAD_WORDS, key=len, reverse=True))
    + r")(?![A-Za-z0-9_])",
    flags=re.IGNORECASE,
)
_XXX_RUN_PATTERN = re.compile(r"(?<![A-Za-z0-9_])x{3,}(?![A-Za-z0-9_])", flags=re.IGNORECASE)
_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9'‘’ʻ]+")


def _collapse_repeats(token: str) -> str:
    # Collapse 2+ consecutive identical characters (e.g. onenniii -> oneni, naxuyyy -> naxuy)
    return re.sub(r"(.)\1+", r"\1", token)


def mask_profanity(text: str) -> tuple[str, bool]:
    """Replace forbidden words and their common variants with '###'."""
    if not text:
        return text, False

    was_masked = False

    def _replace_match(_match):
        nonlocal was_masked
        was_masked = True
        return "###"

    cleaned = _XXX_RUN_PATTERN.sub(_replace_match, text)
    cleaned = _BAD_WORDS_PATTERN.sub(_replace_match, cleaned)

    # Also catch stretched spellings like "onenniii", "pashoool", "naxuyyyy"
    def _replace_stretched(match):
        nonlocal was_masked
        token = match.group(0)
        collapsed = _collapse_repeats(token)
        if collapsed != token and _BAD_WORDS_PATTERN.fullmatch(collapsed):
            was_masked = True
            return "###"
        return token

    cleaned = _TOKEN_PATTERN.sub(_replace_stretched, cleaned)
    return cleaned, was_masked
