from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from deepseek_tui.config_provider import terminal_config_dir


def session_dir() -> Path:
    return terminal_config_dir() / "sessions"


@dataclass(slots=True)
class SessionRecord:
    id: str
    created_at: str
    updated_at: str
    workspace: str
    title: str
    messages: list[dict[str, Any]]


def create_session(workspace: str, title: str, messages: list[dict[str, Any]] | None = None) -> SessionRecord:
    now = datetime.now(timezone.utc).isoformat()
    record = SessionRecord(
        id=str(uuid.uuid4()),
        created_at=now,
        updated_at=now,
        workspace=workspace,
        title=title,
        messages=messages or [],
    )
    save_session(record)
    return record


def save_session(record: SessionRecord) -> None:
    root = session_dir()
    root.mkdir(parents=True, exist_ok=True)
    (root / f"{record.id}.json").write_text(json.dumps(asdict(record), indent=2, ensure_ascii=False), encoding="utf-8")


def list_sessions() -> list[SessionRecord]:
    root = session_dir()
    if not root.exists():
        return []
    rows: list[SessionRecord] = []
    for path in sorted(root.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            rows.append(SessionRecord(**data))
        except (OSError, TypeError, json.JSONDecodeError):
            continue
    return sorted(rows, key=lambda item: item.updated_at, reverse=True)


def load_session(session_id: str | None = None, last: bool = False) -> SessionRecord | None:
    rows = list_sessions()
    if last:
        return rows[0] if rows else None
    if not session_id:
        return None
    matches = [row for row in rows if row.id.startswith(session_id)]
    return matches[0] if len(matches) == 1 else None


def fork_session(record: SessionRecord) -> SessionRecord:
    return create_session(record.workspace, f"{record.title} (fork)", list(record.messages))
