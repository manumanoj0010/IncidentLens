"""
Incident report generation service for IncidentLens.

Generates structured postmortem reports with:
- Executive Summary
- Timeline
- Impact
- Root Cause (Hypothesis)
- Supporting Evidence
- Resolution
- Preventive Actions
- Lessons Learned
"""

import json
import uuid
import structlog

from openai import OpenAI
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.models import Event, Hypothesis, Incident, IncidentReport, Source
from app.services.redaction_service import redact

logger = structlog.get_logger()

REPORT_PROMPT = """You are generating a production incident postmortem report.
Based on the incident data and evidence provided, generate a structured report.

Respond in the following exact JSON format:
```json
{
  "executive_summary": "2-3 sentence high-level summary for leadership",
  "timeline_summary": "Chronological bullet points of key events",
  "impact": "What was affected, who was impacted, duration",
  "root_cause": "The identified or most likely root cause",
  "supporting_evidence": "Key evidence points that support the root cause",
  "resolution": "How the incident was resolved or current status",
  "preventive_actions": "Bullet list of actions to prevent recurrence",
  "lessons_learned": "Key takeaways from this incident"
}
```

Be concise but thorough. Use bullet points where appropriate. Only output the JSON."""


def generate_report(
    db: Session,
    incident_id: uuid.UUID,
    user_id: uuid.UUID,
) -> dict:
    """Generate a full incident report."""
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        return {"error": "Incident not found"}

    # Gather all evidence
    events = (
        db.query(Event)
        .filter(Event.incident_id == incident_id)
        .order_by(Event.timestamp.asc())
        .limit(50)
        .all()
    )

    sources = db.query(Source).filter(Source.incident_id == incident_id).all()

    hypotheses = (
        db.query(Hypothesis)
        .filter(Hypothesis.incident_id == incident_id)
        .order_by(Hypothesis.confidence_score.desc())
        .all()
    )

    leading_hypothesis = next((h for h in hypotheses if h.is_leading), hypotheses[0] if hypotheses else None)

    # Build context for LLM
    context_parts = _build_report_context(incident, events, sources, hypotheses, leading_hypothesis)

    # Generate with LLM or fallback
    settings = get_settings()
    if settings.openai_api_key:
        sections = _generate_with_llm(context_parts)
    else:
        sections = _generate_fallback(incident, events, leading_hypothesis)

    # Build full markdown
    full_markdown = _build_markdown(incident, sections)

    # Store report
    report = IncidentReport(
        incident_id=incident_id,
        generated_by=user_id,
        executive_summary=sections["executive_summary"],
        timeline_summary=sections["timeline_summary"],
        impact=sections["impact"],
        root_cause=sections["root_cause"],
        supporting_evidence=sections["supporting_evidence"],
        resolution=sections["resolution"],
        preventive_actions=sections["preventive_actions"],
        lessons_learned=sections["lessons_learned"],
        full_markdown=full_markdown,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return {
        "id": str(report.id),
        "incident_id": str(incident_id),
        "executive_summary": sections["executive_summary"],
        "timeline_summary": sections["timeline_summary"],
        "impact": sections["impact"],
        "root_cause": sections["root_cause"],
        "supporting_evidence": sections["supporting_evidence"],
        "resolution": sections["resolution"],
        "preventive_actions": sections["preventive_actions"],
        "lessons_learned": sections["lessons_learned"],
        "full_markdown": full_markdown,
        "created_at": report.created_at.isoformat(),
    }


def get_reports(db: Session, incident_id: uuid.UUID) -> list[dict]:
    """Get all reports for an incident."""
    reports = (
        db.query(IncidentReport)
        .filter(IncidentReport.incident_id == incident_id)
        .order_by(IncidentReport.created_at.desc())
        .all()
    )
    return [
        {
            "id": str(r.id),
            "incident_id": str(r.incident_id),
            "executive_summary": r.executive_summary,
            "timeline_summary": r.timeline_summary,
            "impact": r.impact,
            "root_cause": r.root_cause,
            "supporting_evidence": r.supporting_evidence,
            "resolution": r.resolution,
            "preventive_actions": r.preventive_actions,
            "lessons_learned": r.lessons_learned,
            "full_markdown": r.full_markdown,
            "created_at": r.created_at.isoformat(),
        }
        for r in reports
    ]


def get_report(db: Session, report_id: uuid.UUID) -> dict | None:
    """Get a single report by ID."""
    r = db.query(IncidentReport).filter(IncidentReport.id == report_id).first()
    if not r:
        return None
    return {
        "id": str(r.id),
        "incident_id": str(r.incident_id),
        "executive_summary": r.executive_summary,
        "timeline_summary": r.timeline_summary,
        "impact": r.impact,
        "root_cause": r.root_cause,
        "supporting_evidence": r.supporting_evidence,
        "resolution": r.resolution,
        "preventive_actions": r.preventive_actions,
        "lessons_learned": r.lessons_learned,
        "full_markdown": r.full_markdown,
        "created_at": r.created_at.isoformat(),
    }


# ---------- Internal ----------


def _build_report_context(
    incident: Incident,
    events: list[Event],
    sources: list[Source],
    hypotheses: list[Hypothesis],
    leading: Hypothesis | None,
) -> str:
    parts = []
    parts.append(f"Incident: {incident.title}")
    parts.append(f"Severity: {incident.severity.value}")
    parts.append(f"Status: {incident.status.value}")
    parts.append(f"Service: {incident.service_affected or 'Unknown'}")
    parts.append(f"Environment: {incident.environment}")
    if incident.description:
        parts.append(f"Description: {incident.description}")
    parts.append("")

    if events:
        parts.append(f"Timeline ({len(events)} events):")
        for ev in events[:30]:
            sev = f"[{ev.severity}]" if ev.severity else ""
            svc = f"({ev.service})" if ev.service else ""
            parts.append(f"  {ev.timestamp.isoformat()} {sev} {svc} {redact(ev.message)}")
        parts.append("")

    if leading:
        parts.append(f"Leading Hypothesis: {leading.title}")
        parts.append(f"  Confidence: {leading.confidence_level} ({leading.confidence_score}%)")
        parts.append(f"  Description: {leading.description}")
        parts.append(f"  Supporting: {leading.supporting_evidence}")
        parts.append(f"  Missing: {leading.missing_evidence}")
        parts.append("")

    if sources:
        parts.append(f"Evidence Sources ({len(sources)}):")
        for s in sources:
            parts.append(f"  - {s.filename} ({s.source_type.value}) {'✓' if s.processed else '○'}")

    return "\n".join(parts)


def _generate_with_llm(context: str) -> dict:
    """Generate report sections using OpenAI."""
    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key)

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": REPORT_PROMPT},
                {"role": "user", "content": context},
            ],
            temperature=0.2,
            max_tokens=2500,
        )

        content = response.choices[0].message.content or "{}"
        content = content.strip()
        if content.startswith("```"):
            content = content.split("\n", 1)[1] if "\n" in content else content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()

        sections = json.loads(content)
        # Ensure all keys exist
        required = [
            "executive_summary", "timeline_summary", "impact",
            "root_cause", "supporting_evidence", "resolution",
            "preventive_actions", "lessons_learned",
        ]
        for key in required:
            if key not in sections:
                sections[key] = "Not available"

        return sections

    except Exception as exc:
        logger.error("report.llm_error", error=str(exc))
        return {
            "executive_summary": "Report generation failed. Please try again.",
            "timeline_summary": "See timeline view for events.",
            "impact": "Unable to assess.",
            "root_cause": "Unable to determine.",
            "supporting_evidence": "See evidence sources.",
            "resolution": "In progress.",
            "preventive_actions": "Pending analysis.",
            "lessons_learned": "Pending analysis.",
        }


def _generate_fallback(
    incident: Incident,
    events: list[Event],
    leading: Hypothesis | None,
) -> dict:
    """Generate report without LLM using available data."""
    # Timeline
    timeline_lines = []
    for ev in events[:20]:
        sev = f"[{ev.severity}]" if ev.severity else ""
        timeline_lines.append(f"- {ev.timestamp.strftime('%H:%M:%S')} {sev} {ev.message[:100]}")
    timeline = "\n".join(timeline_lines) if timeline_lines else "No events recorded."

    # Root cause
    if leading:
        root_cause = f"{leading.title}\n\n{leading.description}\n\nConfidence: {leading.confidence_level} ({leading.confidence_score}%)"
        evidence = leading.supporting_evidence
    else:
        root_cause = "Root cause has not been determined. Generate hypotheses for analysis."
        evidence = "No hypotheses generated yet."

    return {
        "executive_summary": (
            f"Production incident: {incident.title}. "
            f"Severity: {incident.severity.value}. Status: {incident.status.value}. "
            f"Service affected: {incident.service_affected or 'Unknown'}."
        ),
        "timeline_summary": timeline,
        "impact": f"Service: {incident.service_affected or 'Unknown'}\nEnvironment: {incident.environment}\nSeverity: {incident.severity.value}",
        "root_cause": root_cause,
        "supporting_evidence": evidence,
        "resolution": f"Current status: {incident.status.value}",
        "preventive_actions": "- Review deployment procedures\n- Add monitoring for early detection\n- Update runbooks",
        "lessons_learned": "- Conduct thorough investigation\n- Document findings\n- Share with team",
    }


def _build_markdown(incident: Incident, sections: dict) -> str:
    """Build full markdown report."""
    return f"""# Incident Report: {incident.title}

**Severity:** {incident.severity.value}  
**Status:** {incident.status.value}  
**Service:** {incident.service_affected or "Unknown"}  
**Environment:** {incident.environment}  
**Generated:** Auto-generated by IncidentLens

---

## Executive Summary

{sections["executive_summary"]}

---

## Timeline

{sections["timeline_summary"]}

---

## Impact

{sections["impact"]}

---

## Root Cause

{sections["root_cause"]}

---

## Supporting Evidence

{sections["supporting_evidence"]}

---

## Resolution

{sections["resolution"]}

---

## Preventive Actions

{sections["preventive_actions"]}

---

## Lessons Learned

{sections["lessons_learned"]}
"""
