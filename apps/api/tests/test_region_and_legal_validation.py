"""Unit tests for Region-Level Script Detection and Legal Entity Validation."""

from services.ingestion.legal_normalizer import validate_legal_entities
from services.ingestion.region_routing import classify_region_script, segment_page_into_regions


def test_classify_region_bengali_with_english_acronyms():
    # Bengali sentence with English acronyms (MoPA, GOB) should remain classified as 'bn'
    text = "মাননীয় সচিব মহোদয়ের নির্দেশক্রমে জনপ্রশাসন মন্ত্রণালয়ের (MoPA) সার্কুলার জারি করা হলো।"
    script = classify_region_script(text)
    assert script == "bn"


def test_classify_region_pure_english():
    text = "Government of the People's Republic of Bangladesh, Ministry of Public Administration."
    script = classify_region_script(text)
    assert script == "en"


def test_classify_region_table_and_stamp():
    assert classify_region_script("কিছু লেখা", is_table=True) == "table"
    assert classify_region_script("স্বাক্ষরিত", is_stamp_or_sig=True) == "non_text"


def test_classify_region_legacy_bijoy():
    text = "Avgv‡`i RvZxq msm` feb"
    script = classify_region_script(text)
    assert script == "legacy_bijoy"


def test_segment_page_into_regions():
    tokens = [
        {
            "text": "বাংলাদেশ",
            "conf": 95.0,
            "left": 10,
            "top": 10,
            "width": 50,
            "height": 20,
            "line_key": (1, 1, 1),
        },
        {
            "text": "সরকার",
            "conf": 92.0,
            "left": 65,
            "top": 10,
            "width": 40,
            "height": 20,
            "line_key": (1, 1, 1),
        },
        {
            "text": "Notification",
            "conf": 89.0,
            "left": 10,
            "top": 50,
            "width": 80,
            "height": 20,
            "line_key": (2, 1, 1),
        },
    ]
    regions = segment_page_into_regions(tokens)
    assert len(regions) == 2
    assert regions[0].script == "bn"
    assert regions[1].script == "en"
    assert regions[0].bbox == [10, 10, 105, 30]


def test_validate_legal_entities():
    sample_text = (
        "স্মারক নম্বর: ০৫.০০.০০০০.১৩৩.২৫.০০১.২২-১০৪ "
        "তারিখ: ৯ এপ্রিল ২০২৬ এবং Order No: 05.04.0000.009.08.005.17"
    )
    tokens = [
        {
            "text": "০৫.০০.০০০০.১৩৩.২৫.০০১.২২-১০৪",
            "conf": 95.0,
            "left": 20,
            "top": 30,
            "width": 150,
            "height": 15,
        },
        {"text": "৯", "conf": 62.0, "left": 180, "top": 30, "width": 10, "height": 15},
        {"text": "এপ্রিল", "conf": 65.0, "left": 195, "top": 30, "width": 40, "height": 15},
        {"text": "২০২৬", "conf": 60.0, "left": 240, "top": 30, "width": 35, "height": 15},
    ]
    results = validate_legal_entities(sample_text, tokens=tokens, min_confidence=70.0)
    assert len(results) >= 2
    memo_entities = [e for e in results if e.entity_type == "memo_number"]
    date_entities = [e for e in results if e.entity_type == "date"]

    assert len(memo_entities) >= 1
    assert len(date_entities) >= 1

    # Date token has average confidence < 70, so it should be flagged for review
    flagged_date = next((d for d in date_entities if "এপ্রিল" in d.raw_value), None)
    assert flagged_date is not None
    assert flagged_date.flagged_for_review is True
    assert flagged_date.warning == "Low confidence date token"
