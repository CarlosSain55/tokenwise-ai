"""Shared text normalization for lexical relevance (English and Bahasa Melayu).

``tokenize`` keeps every word (used by Jaccard similarity). ``relevance_terms``
drops stopwords and applies light stemming so "libraries" matches "library",
"penggunaan" matches "menggunakan", and "Explain how X works" focuses on X.
"""

import re
from typing import Literal

Language = Literal["en", "ms"]

_WORD = re.compile(r"\b\w+\b")

_STOPWORD_TEXT_EN = """
a an the and or but if then else of to in on at by for with from into onto about as is
are was were be been being am do does did done doing have has had having i me my we our
you your he she it its they them their this that these those what which who whom whose
when where why how can could should would will shall may might must please kindly
explain describe tell show give list write provide help want need like also just very
really so such than too more most some any all each other
"""
# Function words, pronouns, question words and instruction verbs in Bahasa Melayu.
_STOPWORD_TEXT_MS = """
yang dan di ke dari daripada untuk bagi dengan ini itu ialah adalah pada dalam kepada
akan juga atau serta tetapi tapi jika kalau sekiranya maka lalu sahaja saja pun lah kah
saya aku anda awak kamu kami kita mereka ia dia beliau nya ada telah sudah sedang masih
boleh dapat mahu nak ingin hendak perlu harus mesti sila tolong mohon minta
terangkan jelaskan huraikan beri berikan senaraikan tulis tuliskan tunjukkan bantu
apa apakah bagaimana mengapa kenapa bila bilakah siapa mana manakah berapa
sangat amat lebih paling semua setiap sebuah seorang para oleh tentang mengenai
"""
STOPWORDS = frozenset((_STOPWORD_TEXT_EN + _STOPWORD_TEXT_MS).split())

# Words that strongly indicate each language (used only to pick the stemmer).
_MARKERS = {
    "en": frozenset(
        [
            "the",
            "and",
            "to",
            "of",
            "is",
            "are",
            "you",
            "your",
            "please",
            "with",
            "for",
            "that",
            "this",
            "what",
            "how",
            "it",
            "be",
        ]
    ),
    "ms": frozenset(
        [
            "yang",
            "dan",
            "untuk",
            "dengan",
            "ini",
            "itu",
            "tidak",
            "saya",
            "anda",
            "awak",
            "boleh",
            "dalam",
            "kepada",
            "ada",
            "akan",
            "juga",
            "sila",
            "tolong",
            "adalah",
            "ialah",
            "bagaimana",
            "kenapa",
            "mengapa",
            "terangkan",
            "berikan",
            "jangan",
            "dari",
            "daripada",
            "nak",
            "mahu",
            "tak",
        ]
    ),
}


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens, in order."""
    return _WORD.findall(text.casefold())


_LANGUAGE_WORDS = {
    "en": _MARKERS["en"] | frozenset(_STOPWORD_TEXT_EN.split()),
    "ms": _MARKERS["ms"]
    | frozenset(_STOPWORD_TEXT_MS.split())
    | frozenset(
        [
            "tentang",
            "cerita",
            "contoh",
            "cara",
            "kerana",
            "sebab",
            "bahasa",
            "jawapan",
            "soalan",
            "buat",
            "buatkan",
        ]
    ),
}


def detect_language(text: str) -> Language:
    """'ms' when Malay function words outnumber English ones, else 'en'."""
    words = tokenize(text)
    malay = sum(word in _LANGUAGE_WORDS["ms"] for word in words)
    english = sum(word in _LANGUAGE_WORDS["en"] for word in words)
    return "ms" if malay > english else "en"


def detect_corpus_language(query: str, documents: list[str]) -> Language:
    """One language for a query and its documents, so both are stemmed alike."""
    sample = query + " " + " ".join(documents)
    return detect_language(sample[:20_000])


# ---------------------------------------------------------------- English stemming

_SUFFIXES = (
    ("ational", "ate"),
    ("ization", "ize"),
    ("iveness", "ive"),
    ("fulness", "ful"),
    ("ousness", "ous"),
    ("ies", "y"),
    ("ied", "y"),
    ("ing", ""),
    ("ed", ""),
    ("es", ""),
    ("s", ""),
)


def stem(word: str) -> str:
    """Light English suffix stripping; conservative so short words stay intact."""
    if len(word) <= 3 or word.isdigit():
        return word
    for suffix, replacement in _SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            if suffix == "s" and word.endswith(("ss", "us", "is")):
                return word
            return word[: -len(suffix)] + replacement
    return word


# ---------------------------------------------------------------- Malay stemming

_MS_PARTICLES = ("nya", "lah", "kah", "tah", "pun")
_MS_SUFFIXES = ("kan", "an", "i")
_VOWELS = "aeiou"


def _ms_prefix(word: str) -> str:
    """Remove one Malay prefix, restoring the root's first letter where it was dropped.

    meny-+s, mem-+p, men-+t and peng/pen/pem follow the same rules. meng- before a
    vowel is ambiguous (mengambil<-ambil, mengira<-kira); the vowel form is used.
    """
    w = word
    # bel-/pel- appear only with the root "ajar" (belajar, pelajar, pelajaran).
    for p in ("bel", "pel"):
        if w.startswith(p + "ajar"):
            return w[len(p) :]
    # Roots must keep 4+ letters, so ordinary words that merely start like a prefix
    # stay whole (terima, berat, dinding is the accepted exception). se- is not
    # stripped (senarai, sekolah) and ke- only in the ke-...-an pair (kereta, kerja).
    for prefix in ("memper", "diper", "per", "ber", "ter", "di"):
        if w.startswith(prefix) and len(w) - len(prefix) >= 4:
            return w[len(prefix) :]
    if w.startswith("ke") and w.endswith("an") and len(w) >= 8:
        return w[2:]
    for p in ("meny", "peny"):
        if w.startswith(p) and len(w) - len(p) >= 3:
            return "s" + w[len(p) :]
    return _ms_prefix_candidates(w)[0]


def _ms_prefix_candidates(w: str) -> list[str]:
    """Possible roots after a nasal prefix, most likely first.

    Before a vowel, meN-/peN- may have absorbed the root's first letter or not:
    memukul<-pukul but memakan<-makan; menulis<-tulis but menanam<-tanam (n kept);
    mengira<-kira but mengambil<-ambil. All options are returned so the caller can
    pick the one that occurs in the text being searched.
    """
    for p in ("meng", "peng"):
        if w.startswith(p) and len(w) - len(p) >= 3:
            rest = w[len(p) :]
            return [rest, "k" + rest] if rest[0] in _VOWELS else [rest]
    for p in ("mem", "pem"):
        if w.startswith(p) and len(w) - len(p) >= 3:
            rest = w[len(p) :]
            if rest[0] in "bfv":
                return [rest]
            return ["p" + rest, "m" + rest] if rest[0] in _VOWELS else ["p" + rest]
    for p in ("men", "pen"):
        if w.startswith(p) and len(w) - len(p) >= 3:
            rest = w[len(p) :]
            if rest[0] in "cdjz":
                return [rest]
            return ["t" + rest, "n" + rest] if rest[0] in _VOWELS else ["t" + rest]
    for p in ("me", "pe"):
        if w.startswith(p) and len(w) - len(p) >= 4 and w[len(p)] not in _VOWELS:
            return [w[len(p) :]]
    return [w]


def _ms_unprefixed_candidates(word: str) -> list[str]:
    primary = _ms_prefix(word)
    for p in ("meng", "peng", "mem", "pem", "men", "pen"):
        if word.startswith(p) and primary != word:
            candidates = _ms_prefix_candidates(word)
            if primary in candidates:
                return candidates
    return [primary]


def _ms_finish(word: str, had_prefix: bool) -> str:
    """Strip a particle, then -kan/-an/-i (see stem_ms)."""
    for particle in _MS_PARTICLES:
        if word.endswith(particle) and len(word) - len(particle) >= 4:
            word = word[: -len(particle)]
            break
    for suffix in _MS_SUFFIXES:
        # Many roots end in -i (senarai, cari): treat it as a suffix only after a prefix.
        if suffix == "i" and not had_prefix:
            continue
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


def stem_ms(word: str, vocabulary: frozenset[str] | set[str] | None = None) -> str:
    """Light Malay stemming: one prefix, then a particle, then -kan/-an/-i.

    The prefix goes first so roots that end like a suffix or particle keep it
    (berjalan -> jalan, bertanya -> tanya). Suffixes go only if 4+ letters remain.
    For ambiguous nasal prefixes (memakan: pakan or makan?), the candidate root found
    in `vocabulary` (words of the text being searched) wins.
    """
    if len(word) <= 4 or word.isdigit():
        return word
    candidates = _ms_unprefixed_candidates(word)
    had_prefix = candidates[0] != word
    stems = [_ms_finish(candidate, had_prefix) for candidate in candidates]
    if vocabulary and len(stems) > 1:
        # A root that occurs as a word in the text wins, stemmed exactly as that word
        # is (menilai + "nilai" in the text -> "nilai", not "nila").
        for candidate in candidates:
            if candidate in vocabulary:
                return stem_ms(candidate)
        for stemmed in stems:
            if stemmed in vocabulary:
                return stemmed
    return stems[0]


def ms_vocabulary(text: str) -> frozenset[str]:
    """Words of a text plus their unambiguous stems, for choosing between roots."""
    words = set(tokenize(text))
    # Only unambiguous stems: an ambiguous word must not vote for its own default guess.
    unambiguous = {stem_ms(word) for word in words if len(_ms_unprefixed_candidates(word)) == 1}
    return frozenset(words | unambiguous)


def stemmer(language: Language, vocabulary: frozenset[str] | None = None):
    if language == "ms":
        return lambda word: stem_ms(word, vocabulary)
    return stem


def relevance_terms(
    text: str, language: Language = "en", vocabulary: frozenset[str] | None = None
) -> list[str]:
    """Stemmed content words used for BM25 and coverage."""
    stem_word = stemmer(language, vocabulary)
    return [stem_word(word) for word in tokenize(text) if word not in STOPWORDS]


def surface_forms(
    text: str, language: Language = "en", vocabulary: frozenset[str] | None = None
) -> dict[str, str]:
    """Map each relevance term to the first original word that produced it."""
    stem_word = stemmer(language, vocabulary)
    forms: dict[str, str] = {}
    for word in tokenize(text):
        if word not in STOPWORDS:
            forms.setdefault(stem_word(word), word)
    return forms


NEGATIONS = frozenset(
    {
        # English
        "not", "no", "never", "don", "dont", "without", "except", "avoid", "nor",
        # Bahasa Melayu
        "tidak", "tak", "jangan", "bukan", "tanpa", "kecuali", "elak", "elakkan",
        "usah", "belum", "takde", "tiada",
    }
)  # fmt: skip


def negation_mismatch(first: str, second: str) -> bool:
    """True when one text negates and the other does not (possible opposite meaning)."""
    return bool(NEGATIONS & set(tokenize(first))) != bool(NEGATIONS & set(tokenize(second)))
