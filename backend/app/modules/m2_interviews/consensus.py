"""AI Engine for Module 2: Interview Panel Consensus & Sentiment Alignment."""

from __future__ import annotations

import statistics
from typing import Any

POSITIVE_CUES: frozenset[str] = frozenset(
    {
        "strong",
        "excellent",
        "impressed",
        "cleanly",
        "solid",
        "great",
        "clear",
        "confident",
        "recommend",
        "deep",
        "thoughtful",
        "collaborative",
    }
)

NEGATIVE_CUES: frozenset[str] = frozenset(
    {
        "concern",
        "concerns",
        "red flag",
        "struggled",
        "weak",
        "lacked",
        "lacking",
        "unable",
        "poor",
        "unclear",
        "hesitant",
        "not ready",
        "risk",
        "miss",
        "missed",
    }
)


def check_single_scorecard_flag(
    technical_score: int,
    communication_score: int,
    culture_score: int,
    feedback_text: str,
) -> str | None:
    """Detect numeric-score vs. written-feedback sentiment contradiction."""
    avg_score = (technical_score + communication_score + culture_score) / 3.0
    text_lower = feedback_text.lower()

    pos_hits = sum(1 for cue in POSITIVE_CUES if cue in text_lower)
    neg_hits = sum(1 for cue in NEGATIVE_CUES if cue in text_lower)

    if avg_score >= 4.0 and neg_hits > pos_hits:
        return "SENTIMENT_MISMATCH"
    if avg_score <= 2.5 and pos_hits > neg_hits and pos_hits >= 2:
        return "CALIBRATION_CHECK"
    return None


def analyze_panel_consensus(scorecards: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate inter-rater agreement, rubric averages, and sentiment flags."""
    if not scorecards:
        return {
            "scorecard_count": 0,
            "avg_technical": 0.0,
            "avg_communication": 0.0,
            "avg_culture": 0.0,
            "overall_avg": 0.0,
            "consensus_status": "NO_REVIEWS",
            "flags": [],
            "reasons": ["No panel scorecards have been submitted yet."],
        }

    tech_scores = [int(sc["technical_score"]) for sc in scorecards]
    comm_scores = [int(sc["communication_score"]) for sc in scorecards]
    cult_scores = [int(sc["culture_score"]) for sc in scorecards]

    avg_tech = round(statistics.mean(tech_scores), 2)
    avg_comm = round(statistics.mean(comm_scores), 2)
    avg_cult = round(statistics.mean(cult_scores), 2)
    overall_avg = round((avg_tech + avg_comm + avg_cult) / 3.0, 2)

    flags: list[str] = []
    reasons: list[str] = []

    if len(scorecards) >= 2:
        for label, values in (
            ("technical", tech_scores),
            ("communication", comm_scores),
            ("culture", cult_scores),
        ):
            spread = max(values) - min(values)
            stdev = statistics.pstdev(values)
            if spread >= 2 or stdev >= 1.0:
                if "SCORE_DIVERGENCE" not in flags:
                    flags.append("SCORE_DIVERGENCE")
                reasons.append(
                    f"Panel divergence detected on {label} rubric (range {min(values)}-{max(values)})."
                )

    for sc in scorecards:
        existing_flag = sc.get("ai_flag") or check_single_scorecard_flag(
            int(sc["technical_score"]),
            int(sc["communication_score"]),
            int(sc["culture_score"]),
            str(sc.get("feedback_text", "")),
        )
        if existing_flag and existing_flag not in flags:
            flags.append(existing_flag)
            reasons.append(
                f"{existing_flag} flagged on {sc.get('round_name', 'Interview')} "
                f"by {sc.get('interviewer_name', 'Panelist')}."
            )

    if "SCORE_DIVERGENCE" in flags or "SENTIMENT_MISMATCH" in flags:
        consensus_status = "NEEDS_CALIBRATION"
    elif overall_avg >= 4.3:
        consensus_status = "STRONG_HIRE"
        reasons.append(
            f"Consistent panel alignment with {overall_avg}/5.0 overall average."
        )
    elif overall_avg >= 3.5:
        consensus_status = "LEAN_HIRE"
        reasons.append(
            f"Positive panel consensus ({overall_avg}/5.0 overall average)."
        )
    else:
        consensus_status = "NO_HIRE"
        reasons.append(
            f"Below hiring bar ({overall_avg}/5.0 overall average across {len(scorecards)} round(s))."
        )

    return {
        "scorecard_count": len(scorecards),
        "avg_technical": avg_tech,
        "avg_communication": avg_comm,
        "avg_culture": avg_cult,
        "overall_avg": overall_avg,
        "consensus_status": consensus_status,
        "flags": flags,
        "reasons": reasons,
    }
