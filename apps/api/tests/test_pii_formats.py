"""Synthetic PII candidates; format recognition never establishes document validity."""

import pytest
from app.main import app
from fastapi.testclient import TestClient

from services.pii.analyzer import detect
from services.pii.anonymizer import redact


@pytest.mark.parametrize(
    "value",
    [
        "01712345678",
        "০১৭১২৩৪৫৬৭৮",
        "01712-345678",
        "+880 1712 345678",
        "+88-01712-345678",
        "01712\u200b345678",
        "০১৭১২\u200d৩৪৫৬৭৮",
        "０１７１２３４５６７８",
        "+８８０ １７１２ ３４５６７８",
        "01712\ufeff345678",
        "01712–345678",
        "01712‑345678",
        "01712.345678",
        "01712/345678",
        "(017) 12345678",
        "+88 (01712) 345678",
        "[017] 12345678",
        "(+880) 1712345678",
        "01712\ufe0f345678",
    ],
)
def test_phone_formats_and_original_offsets(value):
    text = f"বাংলা ﬃ contact: {value}; done."
    result = redact(text)
    assert result["text"] == "বাংলা ﬃ contact: [BD_PHONE]; done."
    assert result["spans"] == [
        {
            "start": text.index(value),
            "end": text.index(value) + len(value),
            "entity": "BD_PHONE",
        }
    ]
    assert "human review required" in result["warning"]


@pytest.mark.parametrize(
    "value,entity",
    [
        ("1234 5678 90", "BD_NID_CANDIDATE"),
        ("১২৩৪-৫৬৭৮-৯০", "BD_NID_CANDIDATE"),
        ("1234567890123", "BD_NID_CANDIDATE"),
        ("1234 5678 9012 34567", "BD_NID_CANDIDATE"),
        ("123456789012", "BD_TIN_CANDIDATE"),
        ("１２３４-５６７８-９０１２", "BD_TIN_CANDIDATE"),
        ("A1234567", "BD_PASSPORT_CANDIDATE"),
        ("BW 1234567", "BD_PASSPORT_CANDIDATE"),
        ("e১২৩৪৫৬৭", "BD_PASSPORT_CANDIDATE"),
        ("ＡＢ１２３４５６７", "BD_PASSPORT_CANDIDATE"),
        ("1234\u200b5678\u206090", "BD_NID_CANDIDATE"),
    ],
)
def test_identity_formats(value, entity):
    text = f"Identity: {value}."
    result = redact(text)
    assert result["text"] == f"Identity: [{entity}]."
    (span,) = result["spans"]
    assert text[span["start"] : span["end"]] == value


@pytest.mark.parametrize(
    "text",
    [
        "123456789",
        "123456789012345678",
        "1234 5678 9012 345678",
        "01712\n345678",
        "01212345678",
        "ABC1234567",
        "Budget 2026; amount 2500; page 12.",
        "1234\n567890",
    ],
)
def test_incomplete_or_overlong_numbers_are_not_truncated(text):
    assert redact(text)["text"] == text


@pytest.mark.parametrize(
    "text,expected",
    [
        ("NID1234567890", "NID[BD_NID_CANDIDATE]"),
        ("TIN123456789012", "TIN[BD_TIN_CANDIDATE]"),
        ("মোবাইল০১৭১২৩৪৫৬৭৮", "মোবাইল[BD_PHONE]"),
    ],
)
def test_existing_numeric_recognition_next_to_labels_is_preserved(text, expected):
    assert redact(text)["text"] == expected


def test_multiple_entities_preserve_email_priority_and_unrelated_unicode():
    text = "ﬃ mail 01712345678@example.test; phone 01712-345678; TIN 123456789012."
    result = redact(text)
    assert result["text"] == "ﬃ mail [EMAIL]; phone [BD_PHONE]; TIN [BD_TIN_CANDIDATE]."
    spans = result["spans"]
    assert all(a["end"] <= b["start"] for a, b in zip(spans, spans[1:]))
    assert detect("") == []
    with pytest.raises(ValueError, match="20,000"):
        detect("x" * 20001)


@pytest.mark.parametrize("prefix", ["ref 2023 ", "Room 12 "])
def test_phone_after_independent_number(prefix):
    assert redact(prefix + "01712345678")["text"] == prefix + "[BD_PHONE]"


def test_bracket_obfuscated_email_offsets():
    assert redact("Mail a.b [at] gov [dot] bd.")["text"] == "Mail [EMAIL]."


def test_api_redacts_issue_36_examples_through_real_mcp(mcp_http):
    text = (
        "Phone 01712-345678; international +880 1712 345678; NID 1234 5678 90; "
        "TIN 123456789012; passport BW1234567; Unicode ０１７１２３４５６７８."
    )
    with TestClient(app) as client:
        response = client.post("/api/pii/redact", json={"text": text})
    assert response.status_code == 200
    body = response.json()
    assert len(body["spans"]) == 6
    assert "01712" not in body["text"] and "１２" not in body["text"]
    for span in body["spans"]:
        assert text[span["start"] : span["end"]]
