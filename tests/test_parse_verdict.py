import pytest

from common.contract import CriticFormatError, parse_verdict


def test_good_approved():
    verdict = parse_verdict(
        '{"verdict": "APPROVED", "redo": "none", "scores": {"on_brief": 4, "brand_voice": 5, "image_match": 3}, "feedback": "On brief."}'
    )
    assert verdict.verdict == "APPROVED"
    assert verdict.redo == "none"


def test_good_needs_revision():
    verdict = parse_verdict(
        '{"verdict": "NEEDS_REVISION", "redo": "copy", "scores": {"on_brief": 2, "brand_voice": 3, "image_match": 4}, "feedback": "Caption 2 is off."}'
    )
    assert verdict.verdict == "NEEDS_REVISION"
    assert verdict.redo == "copy"


def test_json_inside_a_fence():
    text = """```json
{"verdict": "APPROVED", "redo": "none", "scores": {"on_brief": 5, "brand_voice": 5, "image_match": 4}, "feedback": "Ship it."}
```"""
    verdict = parse_verdict(text)
    assert verdict.verdict == "APPROVED"
    assert verdict.feedback == "Ship it."


def test_missing_field():
    with pytest.raises(CriticFormatError):
        parse_verdict(
            '{"verdict": "APPROVED", "redo": "none", "scores": {"on_brief": 4, "brand_voice": 5, "image_match": 3}}'
        )


def test_score_out_of_range():
    with pytest.raises(CriticFormatError):
        parse_verdict(
            '{"verdict": "NEEDS_REVISION", "redo": "copy", "scores": {"on_brief": 6, "brand_voice": 3, "image_match": 3}, "feedback": "Too high."}'
        )


def test_unknown_verdict():
    with pytest.raises(CriticFormatError):
        parse_verdict(
            '{"verdict": "MAYBE", "redo": "none", "scores": {"on_brief": 4, "brand_voice": 5, "image_match": 3}, "feedback": "Unclear."}'
        )


def test_approved_that_still_asks_for_a_redo():
    with pytest.raises(CriticFormatError):
        parse_verdict(
            '{"verdict": "APPROVED", "redo": "copy", "scores": {"on_brief": 4, "brand_voice": 5, "image_match": 3}, "feedback": "Change caption 1."}'
        )


def test_plain_text():
    with pytest.raises(CriticFormatError):
        parse_verdict("This is not a verdict.")


def test_feedback_object_becomes_one_sentence():
    verdict = parse_verdict(
        '{"verdict": "NEEDS_REVISION", "redo": "copy", "scores": {"on_brief": 4, "brand_voice": 4, "image_match": 3}, "feedback": {"on_brief": "All captions stay on the product.", "image_match": "No picture to judge."}}'
    )
    assert verdict.feedback == "All captions stay on the product. No picture to judge."


def test_zero_image_score_becomes_the_lowest_score():
    verdict = parse_verdict(
        '{"verdict": "APPROVED", "redo": "none", "scores": {"on_brief": 5, "brand_voice": 4, "image_match": 0}, "feedback": "No picture yet."}'
    )
    assert verdict.scores.image_match == 1


def test_redo_words_are_accepted_in_any_case():
    verdict = parse_verdict(
        '{"verdict": "NEEDS_REVISION", "redo": " Image ", "scores": {"on_brief": 4, "brand_voice": 4, "image_match": 3}, "feedback": "Change the picture."}'
    )
    assert verdict.redo == "image"


def test_score_error_is_a_sentence():
    with pytest.raises(CriticFormatError, match="Scores must be whole numbers from 1 to 5."):
        parse_verdict(
            '{"verdict": "NEEDS_REVISION", "redo": "copy", "scores": {"on_brief": 6, "brand_voice": 3, "image_match": 3}, "feedback": "Too high."}'
        )
