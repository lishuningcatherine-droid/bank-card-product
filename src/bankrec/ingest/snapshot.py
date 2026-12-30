"""Content-addressed snapshots and change-detection hashing (DESIGN §21.2)."""

from __future__ import annotations

import hashlib
import json
import re
import zlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

VOLATILE = [
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",  # uuids
    r"\b[0-9a-f]{24,}\b",  # long hex tokens / nonces
    r"\b\d{10,13}\b",  # unix timestamps
    r"reference #\s*[\w.]+",
    r"\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:am|pm)?\s*(?:et|est|edt|pt|ct|utc)?\b",
    r"©\s*\d{4}(?:\s*-\s*\d{4})?",
]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def content_hash(text: str, extra_volatile: list[str] | None = None) -> str:
    """Hash of normalized visible text: whitespace collapsed, volatile tokens removed."""
    t = text.lower()
    for pat in VOLATILE + (extra_volatile or []):
        t = re.sub(pat, " ", t, flags=re.IGNORECASE)
    t = re.sub(r"\s+", " ", t).strip()
    return sha256(t.encode("utf-8"))


@dataclass
class StoredSnapshot:
    snapshot_id: str
    raw_path: Path
    text_path: Path
    raw_sha256: str
    content_sha256: str


def store(
    data_dir: Path,
    run_id: str,
    body: bytes,
    text: str,
    ext: str,
    *,
    supporting: list[dict[str, object]] | None = None,
    extra_volatile: list[str] | None = None,
) -> StoredSnapshot:
    raw_sha = sha256(body)
    d = data_dir / "raw" / run_id
    d.mkdir(parents=True, exist_ok=True)
    raw_path = d / f"{raw_sha}.{ext}"
    text_path = d / f"{raw_sha}.txt"
    if not raw_path.exists():
        raw_path.write_bytes(body)
    if not text_path.exists():
        text_path.write_text(text, encoding="utf-8")
    if supporting:
        (d / f"{raw_sha}.xhr.json").write_text(json.dumps(supporting, indent=1), encoding="utf-8")
    return StoredSnapshot(
        f"{run_id}/{raw_sha}", raw_path, text_path, raw_sha, content_hash(text, extra_volatile)
    )


# ---------------------------------------------------------------------------------- page text in the database
# Snapshot files stay on the machine that captured them, and a GitHub runner's disk is discarded after the run. The
# page text is also kept in staging.snapshot_texts (once per distinct text), so evidence checks work anywhere.


def put_text(session: Any, text: str, now: datetime) -> str:
    """Store ``text`` once (zlib-compressed) and return its SHA-256."""
    from sqlalchemy.dialects.postgresql import insert

    from bankrec.db import staging as S

    data = text.encode("utf-8")
    key = sha256(data)
    session.execute(
        insert(S.SnapshotText)
        .values(text_sha256=key, body=zlib.compress(data, 9), size=len(data), stored_at=now)
        .on_conflict_do_nothing(index_elements=["text_sha256"])
    )
    return key


def snapshot_text(session: Any, snap: Any) -> str | None:
    """The page text of a ``page_snapshots`` row: from the database, else from the file on this machine."""
    from sqlalchemy import select

    from bankrec.db import staging as S

    if snap is None:
        return None
    if snap.text_sha256:
        row = session.get(S.SnapshotText, snap.text_sha256)
        if row is not None:
            return zlib.decompress(row.body).decode("utf-8")
    p = Path(snap.text_path)
    if p.exists():
        return p.read_text(encoding="utf-8", errors="ignore")
    # The same page captured again with the same content hash (the text without its volatile parts, so the same
    # evidence): a snapshot whose text was lost on a runner is checked against that capture's stored text.
    same = session.scalar(
        select(S.SnapshotText)
        .join(S.PageSnapshot, S.PageSnapshot.text_sha256 == S.SnapshotText.text_sha256)
        .where(
            S.PageSnapshot.source_id == snap.source_id,
            S.PageSnapshot.content_sha256 == snap.content_sha256,
        )
        .order_by(S.PageSnapshot.retrieved_at.desc())
        .limit(1)
    )
    return zlib.decompress(same.body).decode("utf-8") if same is not None else None
