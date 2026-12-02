"""Unit and API tests for Module 2 panel consensus & offer conversion."""

from app.modules.m2_interviews.consensus import (
    analyze_panel_consensus,
    check_single_scorecard_flag,
)


def test_sentiment_mismatch_flagged_on_high_score_negative_text() -> None:
    flag = check_single_scorecard_flag(
        5, 4, 4, "Strong candidate overall, but major red flag and struggled badly."
    )
    assert flag == "SENTIMENT_MISMATCH"


def test_panel_consensus_detects_score_divergence() -> None:
    result = analyze_panel_consensus(
        [
            {
                "interviewer_name": "Devon",
                "round_name": "System Design",
                "technical_score": 5,
                "communication_score": 5,
                "culture_score": 4,
                "feedback_text": "Excellent architecture and clear tradeoff discussion.",
            },
            {
                "interviewer_name": "Alex",
                "round_name": "Coding",
                "technical_score": 2,
                "communication_score": 4,
                "culture_score": 4,
                "feedback_text": "Struggled with concurrency primitives.",
            },
        ]
    )
    assert "SCORE_DIVERGENCE" in result["flags"]
    assert result["consensus_status"] == "NEEDS_CALIBRATION"


def test_panel_consensus_strong_hire_when_aligned() -> None:
    result = analyze_panel_consensus(
        [
            {
                "interviewer_name": "Devon",
                "round_name": "System Design",
                "technical_score": 5,
                "communication_score": 5,
                "culture_score": 5,
                "feedback_text": "Strong systems design and clear communication.",
            }
        ]
    )
    assert result["consensus_status"] == "STRONG_HIRE"
    assert result["flags"] == []
