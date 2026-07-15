"""
Confidence engine for IncidentLens.

Instead of just saying "High confidence," this engine explains WHY
a hypothesis has a certain confidence level by scoring the evidence.
"""

import structlog

logger = structlog.get_logger()

# Evidence type weights for confidence scoring
EVIDENCE_WEIGHTS = {
    "application_log": 20,
    "worker_log": 20,
    "alert": 15,
    "deployment": 25,
    "runbook": 10,
    "architecture_doc": 5,
    "incident_report": 15,
    "event_correlation": 20,
    "timeline_match": 15,
}

# Maximum possible score (sum of all weights)
MAX_SCORE = sum(EVIDENCE_WEIGHTS.values())


def compute_confidence(
    supporting_sources: list[dict],
    missing_sources: list[str],
    event_count: int,
    chunk_count: int,
    has_timeline_correlation: bool = False,
    has_similar_incident: bool = False,
) -> dict:
    """
    Compute a confidence score and explanation for a hypothesis.

    Returns:
        {
            "level": "Medium-High",
            "score": 72,
            "explanation": "...",
            "supporting": [...],
            "missing": [...],
        }
    """
    score = 0
    explanations: list[str] = []
    contributing: list[str] = []

    # Score based on evidence types present
    source_types_present = {s.get("source_type") for s in supporting_sources}

    for source_type, weight in EVIDENCE_WEIGHTS.items():
        if source_type == "event_correlation":
            if event_count >= 5:
                score += weight
                contributing.append(f"Event correlation ({event_count} events)")
            elif event_count >= 2:
                score += weight // 2
                contributing.append(f"Partial event correlation ({event_count} events)")
        elif source_type == "timeline_match":
            if has_timeline_correlation:
                score += weight
                contributing.append("Timeline events correlate with hypothesis")
        elif source_type in source_types_present:
            score += weight
            label = source_type.replace("_", " ").title()
            contributing.append(f"{label} evidence")

    # Bonus for similar historical incidents
    if has_similar_incident:
        score = min(score + 10, MAX_SCORE)
        contributing.append("Similar historical incident found")

    # Bonus for document context
    if chunk_count >= 3:
        score = min(score + 5, MAX_SCORE)
        contributing.append(f"Rich document context ({chunk_count} relevant sections)")

    # Compute percentage
    pct = round((score / MAX_SCORE) * 100)

    # Determine level
    level = _score_to_level(pct)

    # Build explanation
    if contributing:
        explanations.append("Supported by: " + ", ".join(contributing))
    if missing_sources:
        explanations.append("Missing: " + ", ".join(missing_sources))

    return {
        "level": level,
        "score": pct,
        "explanation": " | ".join(explanations) if explanations else "Insufficient evidence",
        "supporting": contributing,
        "missing": missing_sources,
    }


def _score_to_level(score: int) -> str:
    """Convert numeric score to descriptive level."""
    if score >= 80:
        return "High"
    elif score >= 60:
        return "Medium-High"
    elif score >= 40:
        return "Medium"
    elif score >= 20:
        return "Medium-Low"
    else:
        return "Low"


def identify_missing_evidence(
    source_types_present: set[str],
    event_count: int,
) -> list[str]:
    """Identify what evidence types are missing that would strengthen analysis."""
    missing = []

    critical_types = {
        "application_log": "Application logs",
        "deployment": "Deployment records",
        "alert": "Alert data",
    }

    helpful_types = {
        "worker_log": "Worker/background job logs",
        "runbook": "Runbook documentation",
        "architecture_doc": "Architecture documentation",
        "incident_report": "Historical incident reports",
    }

    for stype, label in critical_types.items():
        if stype not in source_types_present:
            missing.append(label)

    for stype, label in helpful_types.items():
        if stype not in source_types_present:
            missing.append(label)

    if event_count < 5:
        missing.append("More log events (only {} found)".format(event_count))

    return missing
