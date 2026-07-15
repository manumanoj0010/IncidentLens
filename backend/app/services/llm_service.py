"""
LLM service for IncidentLens.

Assembles context from hybrid retrieval, redacts sensitive data,
calls OpenAI, and parses structured responses with citations.
"""

import json
import uuid
import structlog

from openai import OpenAI
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.models import Incident, InvestigationQuery
from app.services.redaction_service import redact_events, redact_chunks
from app.services.retrieval_service import hybrid_retrieve

logger = structlog.get_logger()

CHAT_MODEL = "gpt-4o-mini"

SYSTEM_PROMPT = """You are IncidentLens, an AI assistant specialized in production incident investigation.
You help software engineers analyze production failures by examining logs, events, runbooks, architecture docs, and historical incidents.

RULES:
1. Base every claim on the evidence provided. Never guess or fabricate information.
2. Cite your sources using [Source: filename] or [Event: timestamp message] format.
3. If evidence is insufficient, say so clearly and suggest what additional data would help.
4. Structure your response with clear sections.
5. Always include a confidence assessment explaining WHY you have that level of confidence.
6. Never present guesses as facts.

RESPONSE FORMAT (use this structure):
**Answer:**
<Your analysis based on the evidence>

**Supporting Evidence:**
- <Evidence point 1> [Source: filename]
- <Evidence point 2> [Event: timestamp]

**Confidence:** <Low/Medium/Medium-High/High>
<Explain WHY: list what sources support the conclusion and what's missing>

**Missing Information:**
- <What additional data would strengthen the analysis>

**Recommended Next Checks:**
- <Actionable next steps the engineer should take>
"""


def get_openai_client() -> OpenAI | None:
    settings = get_settings()
    if not settings.openai_api_key:
        return None
    return OpenAI(api_key=settings.openai_api_key)


def build_context_message(
    incident: Incident,
    context: dict,
) -> str:
    """Build the context message from retrieved evidence."""
    parts: list[str] = []

    # Incident info
    parts.append(f"## Incident: {incident.title}")
    parts.append(f"Severity: {incident.severity.value}")
    parts.append(f"Status: {incident.status.value}")
    if incident.description:
        parts.append(f"Description: {incident.description}")
    if incident.service_affected:
        parts.append(f"Service: {incident.service_affected}")
    parts.append(f"Environment: {incident.environment}")
    parts.append("")

    # Events
    events = redact_events(context.get("events", []))
    if events:
        parts.append(f"## Timeline Events ({len(events)} events)")
        for ev in events[:30]:
            sev = f"[{ev['severity']}]" if ev.get("severity") else ""
            svc = f"({ev['service']})" if ev.get("service") else ""
            parts.append(f"- {ev['timestamp']} {sev} {svc} {ev['message']}")
        parts.append("")

    # Incident document chunks
    incident_chunks = redact_chunks(context.get("incident_chunks", []))
    if incident_chunks:
        parts.append(f"## Relevant Documents ({len(incident_chunks)} sections)")
        for ch in incident_chunks:
            parts.append(f"### From: {ch['filename']} ({ch['source_type']}) [similarity: {ch['similarity']}]")
            parts.append(ch["content"])
            parts.append("")

    # Cross-incident chunks
    cross_chunks = redact_chunks(context.get("cross_incident_chunks", []))
    if cross_chunks:
        parts.append(f"## Historical Context ({len(cross_chunks)} sections from other incidents)")
        for ch in cross_chunks:
            parts.append(f"### From: {ch['filename']} ({ch['source_type']}) [similarity: {ch['similarity']}]")
            parts.append(ch["content"])
            parts.append("")

    return "\n".join(parts)


def ask_investigation_question(
    db: Session,
    incident_id: uuid.UUID,
    user_id: uuid.UUID,
    question: str,
) -> dict:
    """
    Process an investigation question:
    1. Retrieve context via hybrid retrieval
    2. Redact sensitive data
    3. Call OpenAI with structured prompt
    4. Store the Q&A
    5. Return structured response
    """
    # Get incident
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        return {"error": "Incident not found"}

    # Retrieve context
    context = hybrid_retrieve(db, question, incident_id)

    # Build context message
    context_message = build_context_message(incident, context)

    # Call LLM
    client = get_openai_client()
    if not client:
        return _fallback_response(question, context)

    try:
        response = client.chat.completions.create(
            model=CHAT_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"## Evidence\n{context_message}\n\n## Question\n{question}"},
            ],
            temperature=0.2,
            max_tokens=2000,
        )

        answer = response.choices[0].message.content or "No response generated."

    except Exception as exc:
        logger.error("llm.api_error", error=str(exc))
        return _fallback_response(question, context)

    # Extract citations from the answer
    citations = _extract_citations(answer)
    confidence = _extract_confidence(answer)

    # Store the query
    query_record = InvestigationQuery(
        incident_id=incident_id,
        user_id=user_id,
        question=question,
        answer=answer,
        citations=json.dumps(citations),
        confidence=confidence,
        context_events_used=len(context.get("events", [])),
        context_chunks_used=len(context.get("incident_chunks", [])) + len(context.get("cross_incident_chunks", [])),
    )
    db.add(query_record)
    db.commit()
    db.refresh(query_record)

    return {
        "id": str(query_record.id),
        "question": question,
        "answer": answer,
        "citations": citations,
        "confidence": confidence,
        "context_events_used": query_record.context_events_used,
        "context_chunks_used": query_record.context_chunks_used,
        "created_at": query_record.created_at.isoformat(),
    }


def get_query_history(
    db: Session,
    incident_id: uuid.UUID,
    limit: int = 20,
) -> list[dict]:
    """Get investigation query history for an incident."""
    queries = (
        db.query(InvestigationQuery)
        .filter(InvestigationQuery.incident_id == incident_id)
        .order_by(InvestigationQuery.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": str(q.id),
            "question": q.question,
            "answer": q.answer,
            "citations": json.loads(q.citations) if q.citations else [],
            "confidence": q.confidence,
            "context_events_used": q.context_events_used,
            "context_chunks_used": q.context_chunks_used,
            "created_at": q.created_at.isoformat(),
        }
        for q in queries
    ]


# ---------- Helpers ----------


def _fallback_response(question: str, context: dict) -> dict:
    """Generate a response when OpenAI is unavailable, using retrieved context."""
    events = context.get("events", [])
    chunks = context.get("incident_chunks", [])

    parts = ["**Note:** AI model unavailable. Showing retrieved evidence instead.\n"]

    if events:
        parts.append(f"**Retrieved {len(events)} relevant events:**")
        for ev in events[:10]:
            sev = f"[{ev['severity']}]" if ev.get("severity") else ""
            parts.append(f"- {ev['timestamp']} {sev} {ev['message']}")
        parts.append("")

    if chunks:
        parts.append(f"**Retrieved {len(chunks)} relevant document sections:**")
        for ch in chunks[:5]:
            parts.append(f"- From {ch['filename']}: {ch['content'][:200]}...")
        parts.append("")

    if not events and not chunks:
        parts.append("No relevant evidence found. Try uploading more data.")

    return {
        "id": "",
        "question": question,
        "answer": "\n".join(parts),
        "citations": [],
        "confidence": None,
        "context_events_used": len(events),
        "context_chunks_used": len(chunks),
        "created_at": "",
    }


def _extract_citations(answer: str) -> list[str]:
    """Extract [Source: ...] and [Event: ...] citations from the answer."""
    import re
    pattern = r"\[(?:Source|Event|From):\s*([^\]]+)\]"
    matches = re.findall(pattern, answer)
    return list(dict.fromkeys(matches))  # Deduplicate while preserving order


def _extract_confidence(answer: str) -> str | None:
    """Extract confidence level from the answer."""
    import re
    pattern = r"\*\*Confidence:\*\*\s*(Low|Medium|Medium-High|High)"
    match = re.search(pattern, answer, re.IGNORECASE)
    return match.group(1) if match else None
