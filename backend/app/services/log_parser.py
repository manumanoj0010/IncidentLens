"""
Log parser service for IncidentLens.

Supports multiple log formats:
- Standard syslog-style
- JSON structured logs
- Timestamp + level + message
- ISO 8601 timestamps
- Common application log patterns
"""

import json
import re
import uuid
from datetime import datetime, timezone
from typing import TypedDict

from sqlalchemy.orm import Session

from app.models.models import Event, Source

# ---------- Types ----------


class ParsedEvent(TypedDict):
    timestamp: datetime
    severity: str | None
    service: str | None
    message: str
    trace_id: str | None
    host: str | None
    raw_line: str


# ---------- Regex Patterns ----------

# ISO8601: 2024-01-15T08:38:12.345Z or 2024-01-15 08:38:12,345
ISO_TIMESTAMP = r"(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}[.,]?\d*Z?(?:[+-]\d{2}:?\d{2})?)"

# Syslog-style: Jan 15 08:38:12
SYSLOG_TIMESTAMP = r"([A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})"

# Log levels
LEVEL_PATTERN = r"\b(DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL|CRITICAL|TRACE)\b"

# Service/component in brackets: [payroll-worker] or [main]
SERVICE_PATTERN = r"\[([a-zA-Z0-9_\-./]+)\]"

# Trace ID patterns: trace_id=abc123, traceId: abc123, X-Request-ID: abc123
TRACE_PATTERN = r"(?:trace[_-]?id|request[_-]?id|correlation[_-]?id|X-Request-ID)[=: ]+([a-zA-Z0-9\-]+)"

# Host pattern: host=ip-10-0-1-5 or hostname: web-01
HOST_PATTERN = r"(?:host|hostname|server)[=: ]+([a-zA-Z0-9\-_.]+)"

# Combined pattern for common log format
# Example: 2024-01-15T08:38:12.345Z [ERROR] [payroll-worker] Connection timeout
COMBINED_PATTERN = re.compile(
    rf"^{ISO_TIMESTAMP}\s+(?:\[?({LEVEL_PATTERN[2:-2]})\]?\s+)?(?:\[([^\]]+)\]\s+)?(.+)$",
    re.IGNORECASE,
)


# ---------- Parsing Functions ----------


def parse_log_content(content: str, source: Source) -> list[ParsedEvent]:
    """Parse log content and return structured events."""
    lines = content.strip().split("\n")
    events: list[ParsedEvent] = []

    for line in lines:
        line = line.strip()
        if not line:
            continue

        event = _parse_line(line)
        if event:
            events.append(event)

    return events


def _parse_line(line: str) -> ParsedEvent | None:
    """Try to parse a single log line."""
    # Try JSON first
    if line.startswith("{"):
        event = _parse_json_line(line)
        if event:
            return event

    # Try combined pattern
    event = _parse_structured_line(line)
    if event:
        return event

    # Try syslog format
    event = _parse_syslog_line(line)
    if event:
        return event

    # Fallback: any line with a timestamp
    event = _parse_fallback(line)
    return event


def _parse_json_line(line: str) -> ParsedEvent | None:
    """Parse a JSON-structured log line."""
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        return None

    # Look for timestamp in common fields
    ts_str = data.get("timestamp") or data.get("time") or data.get("@timestamp") or data.get("ts")
    if not ts_str:
        return None

    timestamp = _parse_timestamp(str(ts_str))
    if not timestamp:
        return None

    # Extract fields
    severity = data.get("level") or data.get("severity") or data.get("log_level")
    service = data.get("service") or data.get("logger") or data.get("component") or data.get("app")
    message = data.get("message") or data.get("msg") or data.get("log") or str(data)
    trace_id = data.get("trace_id") or data.get("traceId") or data.get("request_id")
    host = data.get("host") or data.get("hostname") or data.get("server")

    return ParsedEvent(
        timestamp=timestamp,
        severity=_normalize_severity(str(severity)) if severity else None,
        service=str(service) if service else None,
        message=str(message),
        trace_id=str(trace_id) if trace_id else None,
        host=str(host) if host else None,
        raw_line=line,
    )


def _parse_structured_line(line: str) -> ParsedEvent | None:
    """Parse a structured log line with ISO timestamp."""
    match = COMBINED_PATTERN.match(line)
    if not match:
        return None

    ts_str = match.group(1)
    level = match.group(2)
    service = match.group(3)
    message = match.group(4) if match.group(4) else line

    timestamp = _parse_timestamp(ts_str)
    if not timestamp:
        return None

    # Try to extract trace_id and host from message
    trace_id = _extract_pattern(TRACE_PATTERN, message)
    host = _extract_pattern(HOST_PATTERN, message)

    # If no service from brackets, try to find one in message
    if not service:
        svc_match = re.search(SERVICE_PATTERN, message)
        if svc_match:
            service = svc_match.group(1)

    return ParsedEvent(
        timestamp=timestamp,
        severity=_normalize_severity(level) if level else None,
        service=service,
        message=message.strip(),
        trace_id=trace_id,
        host=host,
        raw_line=line,
    )


def _parse_syslog_line(line: str) -> ParsedEvent | None:
    """Parse syslog-style log lines."""
    syslog_match = re.match(
        rf"^{SYSLOG_TIMESTAMP}\s+(\S+)\s+(\S+?)(?:\[\d+\])?:\s+(.+)$",
        line,
    )
    if not syslog_match:
        return None

    ts_str = syslog_match.group(1)
    host = syslog_match.group(2)
    service = syslog_match.group(3)
    message = syslog_match.group(4)

    timestamp = _parse_timestamp(ts_str)
    if not timestamp:
        return None

    # Extract level from message
    level_match = re.search(LEVEL_PATTERN, message, re.IGNORECASE)
    severity = _normalize_severity(level_match.group(1)) if level_match else None

    return ParsedEvent(
        timestamp=timestamp,
        severity=severity,
        service=service,
        message=message.strip(),
        trace_id=_extract_pattern(TRACE_PATTERN, message),
        host=host,
        raw_line=line,
    )


def _parse_fallback(line: str) -> ParsedEvent | None:
    """Fallback parser - just look for a timestamp anywhere."""
    ts_match = re.search(ISO_TIMESTAMP, line)
    if not ts_match:
        return None

    timestamp = _parse_timestamp(ts_match.group(1))
    if not timestamp:
        return None

    level_match = re.search(LEVEL_PATTERN, line, re.IGNORECASE)
    severity = _normalize_severity(level_match.group(1)) if level_match else None

    return ParsedEvent(
        timestamp=timestamp,
        severity=severity,
        service=None,
        message=line,
        trace_id=_extract_pattern(TRACE_PATTERN, line),
        host=_extract_pattern(HOST_PATTERN, line),
        raw_line=line,
    )


# ---------- Helpers ----------


def _parse_timestamp(ts_str: str) -> datetime | None:
    """Parse a timestamp string into a datetime object."""
    formats = [
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S,%f",
        "%Y-%m-%d %H:%M:%S",
    ]

    for fmt in formats:
        try:
            dt = datetime.strptime(ts_str, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            continue

    # Try syslog format (add current year)
    try:
        dt = datetime.strptime(ts_str, "%b %d %H:%M:%S")
        dt = dt.replace(year=datetime.now().year, tzinfo=timezone.utc)
        return dt
    except ValueError:
        pass

    return None


def _normalize_severity(level: str | None) -> str | None:
    """Normalize severity level to standard values."""
    if not level:
        return None
    level = level.upper().strip()
    mapping = {
        "DEBUG": "DEBUG",
        "TRACE": "DEBUG",
        "INFO": "INFO",
        "WARN": "WARN",
        "WARNING": "WARN",
        "ERROR": "ERROR",
        "FATAL": "FATAL",
        "CRITICAL": "FATAL",
    }
    return mapping.get(level, level)


def _extract_pattern(pattern: str, text: str) -> str | None:
    """Extract first match of pattern from text."""
    match = re.search(pattern, text, re.IGNORECASE)
    return match.group(1) if match else None


# ---------- Database Storage ----------


def store_events(
    db: Session,
    events: list[ParsedEvent],
    incident_id: uuid.UUID,
    source_id: uuid.UUID,
) -> int:
    """Store parsed events in the database. Returns count of events stored."""
    db_events = [
        Event(
            incident_id=incident_id,
            source_id=source_id,
            timestamp=ev["timestamp"],
            severity=ev["severity"],
            service=ev["service"],
            message=ev["message"],
            trace_id=ev["trace_id"],
            host=ev["host"],
            raw_line=ev["raw_line"],
        )
        for ev in events
    ]
    db.add_all(db_events)
    db.commit()
    return len(db_events)
