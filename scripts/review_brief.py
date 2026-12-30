"""Compact view of review items: what changed, without snapshots or duplicate proposals.

    uv run bankrec review show 415 | python3 scripts/review_brief.py

Reads one or more `bankrec review show` JSON documents from stdin. Reads nothing else and writes nothing.
"""

from __future__ import annotations

import json
import sys
from typing import Any

TERMS = ("category", "rate", "rate_unit", "cap_cents", "cap_period", "portal_only", "ends_on")
OFFER = ("offer_type", "amount_min", "amount_max", "reward_unit", "requirement_min_cents", "verbatim_text")


def _rate(r: dict[str, Any]) -> str:
    return "/".join(str(r.get(k)) for k in TERMS if r.get(k) not in (None, False))


def _offer(x: Any) -> Any:
    return {k: x.get(k) for k in OFFER if x.get(k) is not None} if isinstance(x, dict) else x


def brief(d: dict[str, Any]) -> list[str]:
    out = [f"## {d['id']} {d['canonical_key']}"]
    for c in d["context"].get("changes", []):
        if c["field"] == "reward_rates":
            a = {_rate(r) for r in c["old"] or []}
            b = {_rate(r) for r in c["new"] or []}
            tail = "(wording only)" if a == b else ""
            out.append(f"  reward_rates: removed {sorted(a - b)} added {sorted(b - a)} {tail}".rstrip())
        else:
            old = json.dumps(_offer(c["old"]), ensure_ascii=False)[:200]
            new = json.dumps(_offer(c["new"]), ensure_ascii=False)[:200]
            out.append(f"  {c['field']} {c['rule']} | {old} -> {new}")
    for x in d.get("candidates", []):
        out.append(f"  page offers: {[o['verbatim_text'][:180] for o in x.get('offers', [])]}")
    return out


def main() -> None:
    dec, text, i = json.JSONDecoder(), sys.stdin.read(), 0
    while i < len(text):
        if text[i].isspace():
            i += 1
            continue
        d, i = dec.raw_decode(text, i)
        print("\n".join(brief(d)))


if __name__ == "__main__":
    main()
