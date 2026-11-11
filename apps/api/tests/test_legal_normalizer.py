"""Unit tests for Bengali legal text normalization."""

from services.ingestion.legal_normalizer import normalize_bengali_legal_text


def test_normalize_empty_text():
    assert normalize_bengali_legal_text("") == ""
    assert normalize_bengali_legal_text(None) == ""


def test_normalize_dari_and_numerals():
    # Pipe or exclamation after Bengali text replaced with Dari
    raw = "বাংলাদেশ সরকার | এটি বিধি দ্বারা নির্ধারিত !"
    normalized = normalize_bengali_legal_text(raw)
    assert "বাংলাদেশ সরকার।" in normalized
    assert "নির্ধারিত।" in normalized

    # English 'O' / 'o' in Bengali numeral sequence repaired to zero
    assert "২০২০" in normalize_bengali_legal_text("২০২O")
    assert "২০২৪" in normalize_bengali_legal_text("২o২৪")
    assert "২০০৪" in normalize_bengali_legal_text("২০o৪")

    # Rosy OCR artifact replaced with ২০১৯
    assert "২০১৯" in normalize_bengali_legal_text("গেজেট Rosy")


def test_normalize_legal_clauses_and_subbullets():
    raw_subclauses = "গে) তৃতীয় দফা\nচে) ষষ্ঠ দফা\n৬৩) পঞ্চম দফা"
    normalized = normalize_bengali_legal_text(raw_subclauses)
    assert "(গ) তৃতীয় দফা" in normalized
    assert "(চ) ষষ্ঠ দফা" in normalized
    assert "(ঙ) পঞ্চম দফা" in normalized

    # Missing open bracket repair
    assert "(ক) প্রথম শর্ত" in normalize_bengali_legal_text("ক) প্রথম শর্ত")
    assert "(খ) দ্বিতীয় শর্ত" in normalize_bengali_legal_text("খ) দ্বিতীয় শর্ত")


def test_words_ending_in_bracket_not_corrupted_issue_47():
    """Verify issue #47: words ending in ')' must not have their last consonant bracketed."""
    cases = [
        "সর্বোচ্চ ০৮ (আট) বছর",
        "(উপসচিব), উপপরিচালক",
        "অভ্যন্তরীণ (ইন-হাউজ) প্রশিক্ষণ",
        "০১ (এক) বছর",
        "পেশাগত প্রশিক্ষণ) গ্রহণ",
    ]
    for case in cases:
        normalized = normalize_bengali_legal_text(case)
        assert normalized == case, f"Expected {case!r}, got {normalized!r}"


def test_normalize_administrative_list_numbers():
    raw_list = """S| প্রথম ব্যক্তি
২। দ্বিতীয় ব্যক্তি
ol তৃতীয় ব্যক্তি
81 চতুর্থ ব্যক্তি
8) চতুর্থ বিকল্প
ul ষষ্ঠ ব্যক্তি
>| নবম ব্যক্তি
so! দশম ব্যক্তি
১১। একাদশ ব্যক্তি"""
    normalized = normalize_bengali_legal_text(raw_list)
    assert "১। প্রথম ব্যক্তি" in normalized
    assert "২। দ্বিতীয় ব্যক্তি" in normalized
    assert "৩। তৃতীয় ব্যক্তি" in normalized
    assert "৪। চতুর্থ ব্যক্তি" in normalized
    assert "৪) চতুর্থ বিকল্প" in normalized
    assert "৬। ষষ্ঠ ব্যক্তি" in normalized
    assert "৯। নবম ব্যক্তি" in normalized
    assert "১০। দশম ব্যক্তি" in normalized
    assert "১১। একাদশ ব্যক্তি" in normalized


def test_normalize_administrative_lexicon():
    raw = "ডিল্লোমেটিক কোরের প্রধান এবং সচিবঝ/সচিব মহোদয়।"
    normalized = normalize_bengali_legal_text(raw)
    assert "ডিপ্লোমেটিক কোরের প্রধান" in normalized
    assert "সচিব/সচিব" in normalized

    assert "ক্ষুদ্র নৃ-গোষ্ঠী" in normalize_bengali_legal_text("RE TOMY কল্যাণ তহবিল")
    assert "০৯ আগস্ট" in normalize_bengali_legal_text("তারিখ: od TPG ২০২৩")


def test_normalize_english_text_not_mutated():
    # Pure English text containing words like Rosy, ol, 81 must NOT be rewritten
    english_raw = "Rosy lives at 81 Main Street. She has an ol friend."
    assert normalize_bengali_legal_text(english_raw) == english_raw

    # English name inside mixed context without Bengali adjacency must not turn into 2019
    mixed = "Official contact is Ms. Rosy Akter for the department."
    assert "Rosy" in normalize_bengali_legal_text(mixed)
    assert "২০১৯" not in normalize_bengali_legal_text(mixed)


def test_no_redos_on_repeated_newlines():
    # Issue #55: ReDoS prevention with crafted newline inputs
    import time

    crafted = "ক" + "\n" * 20000
    t0 = time.time()
    normalize_bengali_legal_text(crafted)
    elapsed = time.time() - t0
    assert elapsed < 0.2, f"Normalization took too long ({elapsed}s), possible ReDoS"
