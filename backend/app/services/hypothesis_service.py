"""
Hypothesis generation service for IncidentLens.

Generates root-cause hypotheses by analyzing retrieved evidence
and scoring them with the confidence engine.
"""

import json
import uuid
import structlog

from openai import OpenAI
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.models import Event, Hypothesis, Incident, Source
from app.services.confidence_engine import compute_confidence, identify_missing_evidence
from app.services.redaction_service import redact
from app.services.retrieval_service import hybrid_retrieve, find_similar_incidents

logger = structlog.get_logger()

HYPOTHESIS_PROMPT = """You are analyzing a production incident to generate root-cause hypotheses.

Based on the evidence below, generate 1-3 root-cause hypotheses. For each hypothesis, provide:
1. A short title (one line)
2. A description explaining the theory
3. Which evidence supports it
4. What evidence is missing that would confirm or deny it

Respond in JSON format:
```json
[
  {
    "title": "Short hypothesis title",
    "description": "Detailed explanation of this hypothesis based on the evidence",
    "supporting_evidence": ["evidence point 1", "evidence point 2"],
    "missing_evidence": ["what would confirm this", "what would deny this"]
  }
]
```

Only output the JSON array, no other text."""


def generate_hypotheses(
    db: Session,
    incident_id: uuid.UUID,
) -> list[dict]:
    """
    Generate root-cause hypotheses for an incident.
    Combines LLM analysis with confidence scoring.
    """
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        return []

    # Retrieve context
    context = hybrid_retrieve(db, f"What caused {incident.title}?", incident_id)

    # Get source types present
    sources = db.query(Source).filter(Source.incident_id == incident_id).all()
    source_types = {s.source_type.value for s in sources}

    # Check for similar incidents
    similar = find_similar_incidents(db, incident_id, limit=3)
    has_similar = len(similar) > 0

    # Get event count
    event_count = db.query(func.count(Event.id)).filter(Event.incident_id == incident_id).scalar() or 0

    # Try LLM-based hypothesis generation
    settings = get_settings()
    raw_hypotheses = []

    if settings.openai_api_key:
        raw_hypotheses = _generate_with_llm(incident, context)

    # Fallback: generate rule-based hypotheses
    if not raw_hypotheses:
        raw_hypotheses = _generate_rule_based(incident, context, event_count)

    # Score each hypothesis with the confidence engine
    results = []
    for i, hyp in enumerate(raw_hypotheses[:3]):
        supporting_sources = [
            {"source_type": st} for st in source_types
        ]

        confidence = compute_confidence(
            supporting_sources=supporting_sources,
            missing_sources=hyp.get("missing_evidence", []),
            event_count=event_count,
            chunk_count=len(context.get("incident_chunks", [])),
            has_timeline_correlation=event_count >= 3,
            has_similar_incident=has_similar,
        )

        # Store in database
        db_hypothesis = Hypothesis(
            incident_id=incident_id,
            title=hyp["title"],
            description=hyp["description"],
            confidence_level=confidence["level"],
            confidence_score=confidence["score"],
            supporting_evidence=json.dumps(hyp.get("supporting_evidence", [])),
            missing_evidence=json.dumps(hyp.get("missing_evidence", [])),
            is_leading=(i == 0),
            status="proposed",
        )
        db.add(db_hypothesis)
        db.flush()

        results.append({
            "id": str(db_hypothesis.id),
            "title": hyp["title"],
            "description": hyp["description"],
            "confidence_level": confidence["level"],
            "confidence_score": confidence["score"],
            "confidence_explanation": confidence["explanation"],
            "supporting_evidence": hyp.get("supporting_evidence", []),
            "missing_evidence": hyp.get("missing_evidence", []),
            "is_leading": i == 0,
            "status": "proposed",
        })

    db.commit()
    return results


def get_hypotheses(db: Session, incident_id: uuid.UUID) -> list[dict]:
    """Get all hypotheses for an incident."""
    hypotheses = (
        db.query(Hypothesis)
        .filter(Hypothesis.incident_id == incident_id)
        .order_by(Hypothesis.confidence_score.desc())
        .all()
    )
    return [
        {
            "id": str(h.id),
            "title": h.title,
            "description": h.description,
            "confidence_level": h.confidence_level,
            "confidence_score": h.confidence_score,
            "supporting_evidence": json.loads(h.supporting_evidence),
            "missing_evidence": json.loads(h.missing_evidence),
            "is_leading": h.is_leading,
            "status": h.status,
            "created_at": h.created_at.isoformat(),
        }
        for h in hypotheses
    ]


def update_hypothesis_status(
    db: Session,
    hypothesis_id: uuid.UUID,
    status: str,
) -> dict | None:
    """Update hypothesis status (proposed, investigating, confirmed, rejected)."""
    h = db.query(Hypothesis).filter(Hypothesis.id == hypothesis_id).first()
    if not h:
        return None

    h.status = status

    # If confirming, make it the leading hypothesis and un-lead others
    if status == "confirmed":
        db.query(Hypothesis).filter(
            Hypothesis.incident_id == h.incident_id,
            Hypothesis.id != h.id,
        ).update({"is_leading": False})
        h.is_leading = True

    db.commit()
    db.refresh(h)

    return {
        "id": str(h.id),
        "title": h.title,
        "description": h.description,
        "confidence_level": h.confidence_level,
        "confidence_score": h.confidence_score,
        "supporting_evidence": json.loads(h.supporting_evidence),
        "missing_evidence": json.loads(h.missing_evidence),
        "is_leading": h.is_leading,
        "status": h.status,
        "created_at": h.created_at.isoformat(),
    }


# ---------- Internal ----------


def _generate_with_llm(incident: Incident, context: dict) -> list[dict]:
    """Generate hypotheses using OpenAI."""
    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key)

    # Build evidence summary
    evidence_parts = [f"Incident: {incident.title} ({incident.severity.value})"]
    if incident.description:
        evidence_parts.append(f"Description: {incident.description}")

    events = context.get("events", [])
    if events:
        evidence_parts.append(f"\nTimeline ({len(events)} events):")
        for ev in events[:20]:
            sev = f"[{ev['severity']}]" if ev.get("severity") else ""
            evidence_parts.append(f"  {ev['timestamp']} {sev} {ev['message']}")

    chunks = context.get("incident_chunks", [])
    if chunks:
        evidence_parts.append(f"\nRelevant Documents ({len(chunks)} sections):")
        for ch in chunks[:5]:
            evidence_parts.append(f"  From {ch['filename']}: {redact(ch['content'][:300])}")

    evidence_text = "\n".join(evidence_parts)

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": HYPOTHESIS_PROMPT},
                {"role": "user", "content": evidence_text},
            ],
            temperature=0.3,
            max_tokens=1500,
        )

        content = response.choices[0].message.content or "[]"
        # Strip markdown code fences if present
        content = content.strip()
        if content.startswith("```"):
            content = content.split("\n", 1)[1] if "\n" in content else content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()

        hypotheses = json.loads(content)
        if isinstance(hypotheses, list):
            return hypotheses
    except Exception as exc:
        logger.error("hypothesis.llm_error", error=str(exc))

    return []


def _generate_rule_based(
    incident: Incident,
    context: dict,
    event_count: int,
) -> list[dict]:
    """Fallback: generate hypotheses from pattern matching when LLM is unavailable."""
    hypotheses = []

    events = context.get("events", [])
    error_events = [e for e in events if e.get("severity") in ("ERROR", "FATAL")]
    warn_events = [e for e in events if e.get("severity") == "WARN"]

    # Hypothesis 1: Based on error patterns
    if error_events:
        first_error = error_events[0]
        hypotheses.append({
            "title": f"Failure originated in {first_error.get('service', 'unknown service')}",
            "description": f"The first error occurred at {first_error['timestamp']}: {first_error['message'][:200]}. "
                          f"This may indicate the root cause originated in this service or its dependencies.",
            "supporting_evidence": [
                f"First error at {first_error['timestamp']}",
                f"{len(error_events)} error events found",
            ],
            "missing_evidence": [
                "Deployment records to check for recent changes",
                "Dependency health checks",
            ],
        })

    # Hypothesis 2: Based on timeline correlation
    if len(events) >= 3:
        hypotheses.append({
            "title": "Cascading failure from upstream dependency",
            "description": f"The timeline shows {len(events)} events with potential cascade pattern. "
                          f"Early warnings may indicate an upstream service or infrastructure issue.",
            "supporting_evidence": [
                f"{len(events)} events in timeline",
                f"{len(warn_events)} warnings preceded errors" if warn_events else "No early warnings detected",
            ],
            "missing_evidence": [
                "Upstream service logs",
                "Infrastructure metrics",
                "Network connectivity data",
            ],
        })

    # Hypothesis 3: Generic fallback
    if not hypotheses:
        hypotheses.append({
            "title": f"Investigation needed for {incident.title}",
            "description": "Insufficient evidence to form a specific hypothesis. "
                          "Additional log data and documentation would help identify the root cause.",
            "supporting_evidence": [
                f"{event_count} events available",
            ],
            "missing_evidence": [
                "Application logs",
                "Deployment history",
                "Alert data",
                "Runbook documentation",
            ],
        })

    return hypotheses
