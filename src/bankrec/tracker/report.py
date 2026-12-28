"""Read-only listing of offer checks (``bankrec offers checks``): why a check failed, next to the card's state."""

from __future__ import annotations

from collections import Counter
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from bankrec.db import prod as P
from bankrec.db import staging as S


def check_lines(session: Session, since: datetime) -> list[str]:
    """One entry per check recorded since ``since``: card, outcome, time, source, campaign status, the recorded
    reason, the card's product state and any open parser regression on its sources; then the totals. Empty when
    there are none. Holds no database address and no capture conditions (the user agent carries the contact)."""
    rows = session.execute(
        select(P.CampaignCheck, P.Campaign)
        .join(P.Campaign, P.Campaign.id == P.CampaignCheck.campaign_id)
        .where(P.CampaignCheck.at >= since)
        .order_by(P.Campaign.card_key, P.CampaignCheck.at)
    ).all()
    if not rows:
        return []
    open_alerts = sorted(
        (a.source_id, str(a.payload.get("failure_kind") or a.kind))
        for a in session.scalars(select(S.Alert).where(S.Alert.state == "open"))
    )
    out: list[str] = []
    for k, c in rows:
        card = session.get(P.TrackedCard, c.card_key)
        product = session.get(P.Product, card.product_id) if card and card.product_id else None
        state = (
            f"offer reading {product.offer_status or '-'}, recheck {product.recheck_reason or '-'}"
            if product
            else "no published product"
        )
        sources = set(card.source_ids or []) if card else set()
        alerts = [f"{sid} {kind}" for sid, kind in open_alerts if sid in sources]
        out.append(f"{c.card_key}  {k.outcome}  {k.at.isoformat()}  {k.source_id or '-'}  ({c.status})")
        out.append(f"  {k.detail or '-'}")
        out.append(f"  product: {state}")
        if alerts:
            out.append(f"  open regression: {'; '.join(alerts)}")
    counts = Counter(k.outcome for k, _ in rows)
    out.append("totals: " + ", ".join(f"{o} {n}" for o, n in sorted(counts.items())))
    return out
