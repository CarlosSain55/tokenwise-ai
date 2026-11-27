"""Bahasa Melayu support: compression, concise answers, negation, ranking."""

import pytest

from app.engine.bm25 import rank_contexts
from app.engine.brevity import CONCISE_INSTRUCTION, CONCISE_INSTRUCTION_MS, add_concise_instruction
from app.engine.compression import compress
from app.engine.quality import evaluate_selection
from app.engine.text import detect_language, negation_mismatch, stem_ms
from app.engine.tokenizer import count_tokens
from app.features.optimization.schemas import OptimizationRequest
from app.features.optimization.service import analyze_prompt

CHATTY_MS = (
    "Assalamualaikum! Boleh tak awak tolong terangkan apa itu fungsi async dalam Python? "
    "Sila berikan contoh yang mudah. Terima kasih banyak!"
)


# ---------------------------------------------------------------- language detection


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("Sila terangkan apa itu fungsi async dalam Python", "ms"),
        ("Tulis cerita pendek tentang kucing.", "ms"),
        ("Tolong explain API rate limit sebab saya baru belajar.", "ms"),  # mixed
        ("Please explain async functions in Python", "en"),
        ("Write a short story about a cat.", "en"),
    ],
)
def test_detect_language(text, language):
    assert detect_language(text) == language


# ---------------------------------------------------------------- stemming


@pytest.mark.parametrize(
    ("words", "root"),
    [
        (["menggunakan", "penggunaan", "guna"], "guna"),
        (["menulis", "tulisan", "penulis"], "tulis"),
        (["membaca", "bacaan", "pembaca"], "baca"),
        (["berjalan", "perjalanan", "dijalankan", "jalan"], "jalan"),
        (["belajar", "pelajar", "pelajaran"], "ajar"),
        (["bertanya", "pertanyaan", "tanya"], "tanya"),
        (["keterangan", "diterangkan"], "terang"),
        (["senarai", "senaraikan"], "senarai"),
    ],
)
def test_malay_stemming_groups_word_families(words, root):
    assert {stem_ms(word) for word in words} == {root}


@pytest.mark.parametrize("word", ["terima", "berat", "kereta", "kerja", "senarai", "cari"])
def test_malay_roots_that_look_affixed_stay_whole(word):
    assert stem_ms(word) == word


# ---------------------------------------------------------------- compression


def test_malay_filler_is_removed_and_content_kept():
    result = compress(CHATTY_MS, "balanced")
    text = result.text
    assert text == "Terangkan apa itu fungsi async dalam Python? Berikan contoh yang mudah."
    assert count_tokens(text, "gpt-4o") < count_tokens(CHATTY_MS, "gpt-4o") * 0.6
    assert result.changes["filler_phrases"] >= 4


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (
            "Saya nak awak tulis email rasmi. Pastikan bahawa ia sopan dan juga ringkas.",
            "Tulis email rasmi. Pastikan ia sopan dan ringkas.",
        ),
        (
            "Mohon senaraikan lima idea dalam usaha untuk menjaga kesihatan.",
            "Senaraikan lima idea untuk menjaga kesihatan.",
        ),
        ("Sekiranya hujan, bawa payung.", "Jika hujan, bawa payung."),
        (
            "Tolong explain API rate limit. Terima kasih terlebih dahulu.",
            "Explain API rate limit.",
        ),
    ],
)
def test_malay_rules(before, after):
    assert compress(before, "balanced").text == after


@pytest.mark.parametrize(
    "text",
    [
        "Guna Python 3.12.\nJangan guna Python 3.12.",  # opposite instructions
        "Kalau boleh, gunakan jadual.",  # optional request must stay optional
        "Boleh guna Excel?",  # "Can I use Excel?", not an instruction to the model
        "Saya minta maaf atas kelewatan.",  # "minta" is content here
    ],
)
def test_malay_meaning_is_preserved(text):
    assert compress(text, "aggressive").text == text


def test_malay_negation_is_recognized():
    assert negation_mismatch("Guna library luar.", "Jangan guna library luar.")
    assert negation_mismatch("Guna jadual.", "Tanpa jadual.")
    assert not negation_mismatch("Guna jadual.", "Gunakan jadual.")


# ---------------------------------------------------------------- concise answers


def test_concise_instruction_matches_prompt_language():
    assert add_concise_instruction("Terangkan apa itu async.")[0].endswith(CONCISE_INSTRUCTION_MS)
    assert add_concise_instruction("Explain what async is.")[0].endswith(CONCISE_INSTRUCTION)


@pytest.mark.parametrize(
    "prompt",
    [
        "Terangkan async dalam tiga ayat.",
        "Jawab ya atau tidak: adakah 97 nombor perdana?",
        "Huraikan secara terperinci.",
        "Ringkaskan artikel ini.",
        "Senaraikan tidak lebih daripada 5 perkara.",
    ],
)
def test_malay_length_rules_skip_the_concise_line(prompt):
    assert add_concise_instruction(prompt) == (prompt, False)


def test_service_reports_language_and_adds_malay_line():
    result = analyze_prompt(OptimizationRequest(prompt=CHATTY_MS, concise_answer=True))
    assert result.language == "ms"
    assert result.optimized_text.endswith(CONCISE_INSTRUCTION_MS)
    assert result.optimized_tokens < result.original_tokens


# ---------------------------------------------------------------- context ranking


def test_malay_ranking_matches_word_families():
    contexts = [
        "Pangkalan data menyimpan rekod pelanggan.",
        "Penggunaan fungsi async membolehkan tugasan berjalan serentak.",
        "CSS mengawal reka bentuk laman web.",
    ]
    ranked = rank_contexts("Bagaimana menggunakan fungsi async?", contexts)
    assert ranked[0].index == 1
    assert ranked[0].bm25_score > 0


def test_malay_quality_coverage_uses_stems():
    result = evaluate_selection(
        query="Terangkan penggunaan async",
        contexts=["Cara menggunakan async dalam Python."],
        selected_indices=[0],
    )
    assert result.missing_query_terms == []
    assert result.query_term_coverage == 100.0


@pytest.mark.parametrize(
    ("word", "corpus", "root"),
    [
        ("memakan", "makanan sihat", "makan"),  # m-root
        ("memukul", "pukulan kuat", "pukul"),  # p-root
        ("mengira", "kira jumlah", "kira"),  # k-root
        ("mengambil", "ambil buku", "ambil"),  # vowel root
        ("menanam", "tanaman padi", "tanam"),  # t-root
        ("menilai", "nilai markah", "nilai"),  # n-root
    ],
)
def test_ambiguous_prefix_uses_the_searched_text(word, corpus, root):
    from app.engine.text import ms_vocabulary

    assert stem_ms(word, ms_vocabulary(corpus)) == root


def test_malay_ranking_resolves_ambiguous_roots():
    contexts = [
        "Senarai makanan sihat untuk sarapan.",
        "Cara membaiki kereta yang rosak.",
    ]
    ranked = rank_contexts("Apa yang patut saya makan?", contexts)
    assert ranked[0].index == 0 and ranked[0].bm25_score > 0
    ranked = rank_contexts("Bila sesuai memakan buah?", ["Makanan ringan.", "Kereta rosak."])
    assert ranked[0].index == 0 and ranked[0].bm25_score > 0
