"""Page text stored in the database (owner decision 2026-12-30, DESIGN §27.17).

Snapshot files were written to the capturing machine's disk; a GitHub runner's disk is discarded after the run, so
reviews of candidates from scheduled runs could not check their evidence. snapshot_texts holds each distinct page
text once (zlib-compressed, keyed by its SHA-256); page_snapshots.text_sha256 points to it. NULL for snapshots
captured before this revision whose text was never loaded (`bankrec db store-snapshot-texts`).
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: str | Sequence[str] | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "snapshot_texts",
        sa.Column("text_sha256", sa.String(64), nullable=False),
        sa.Column("body", sa.LargeBinary(), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("stored_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("text_sha256", name="pk_snapshot_texts"),
        schema="staging",
    )
    op.add_column("page_snapshots", sa.Column("text_sha256", sa.String(64)), schema="staging")


def downgrade() -> None:
    op.drop_column("page_snapshots", "text_sha256", schema="staging")
    op.drop_table("snapshot_texts", schema="staging")
