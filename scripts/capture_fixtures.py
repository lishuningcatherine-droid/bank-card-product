"""Capture verbatim official pages as parser test fixtures (tests/fixtures/<bank>/<slug>-<date>.html).

Uses the pipeline's own Fetcher: robots.txt is checked first, >= 3 s between requests per host, the honest
User-Agent with BANKREC_CONTACT_EMAIL, no cookies, no login. Raw response bytes are written unmodified and a
provenance line is appended to tests/fixtures/<bank>/RETRIEVED.txt. No database is touched.

    BANKREC_CONTACT_EMAIL=you@example.com uv run python scripts/capture_fixtures.py \\
        capital_one:venture-x capital_one:savor-student discover:it-student-cash-back

Sources with requires_render: true are rendered with the pipeline's own Renderer (headless Chromium; the same
robots.txt rule also applies to the page's own background requests) and saved as <slug>-<date>.rendered.html.
That needs Chromium once: uv run playwright install chromium
"""

from __future__ import annotations

import sys
from datetime import UTC
from pathlib import Path
from typing import Any

from bankrec.ingest.fetch import Fetcher
from bankrec.registry.loader import load_registry
from bankrec.settings import get_settings

FIX = Path(__file__).resolve().parent.parent / "tests" / "fixtures"


def main(ids: list[str]) -> int:
    if not ids:
        print(__doc__)
        return 2
    settings = get_settings()
    if "example" in settings.contact_email or not settings.contact_email:
        print("set BANKREC_CONTACT_EMAIL to a real address first (it goes into the User-Agent)")
        return 2
    reg = load_registry(require_sources=False)
    by_id = {s.source_id: s for s in reg.sources}
    fetcher = Fetcher(settings)
    shared: dict[str, Any] = {}

    def renderer() -> Any:  # one browser for the whole command, started only when a source needs it
        if "renderer" not in shared:
            from playwright.sync_api import sync_playwright

            from bankrec.ingest.render import Renderer

            shared["ctx"] = sync_playwright().start()
            browser = shared["ctx"].chromium.launch(
                headless=True, executable_path=settings.chromium_executable
            )
            shared["browser"] = browser
            shared["renderer"] = Renderer(settings, browser, fetcher.robots, fetcher.limiter)
        return shared["renderer"]

    failed = 0
    try:
        for sid in ids:
            src = by_id.get(sid)
            if src is None:
                print(f"{sid}: unknown source id")
                failed += 1
                continue
            bank = reg.bank(src.bank_id)
            r = renderer().render(src, bank) if src.requires_render else fetcher.fetch(src, bank)
            if r.failure is not None or r.status != 200 or not r.body:
                print(f"{sid}: not saved ({r.failure.value if r.failure else r.status}) {r.detail}")
                failed += 1
                continue
            day = r.retrieved_at.astimezone(UTC).strftime("%Y-%m-%d")
            suffix = ".rendered.html" if src.requires_render else ".html"
            out = FIX / src.bank_id / f"{src.slug}-{day}{suffix}"
            out.write_bytes(r.body)
            when = r.retrieved_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            line = f"{out.name} | {r.url} | {r.final_url} | {r.status} | {r.content_type} | {len(r.body)} | {when}\n"
            with (FIX / src.bank_id / "RETRIEVED.txt").open("a", encoding="utf-8") as fh:
                fh.write(line)
            print(f"{sid}: saved {out.relative_to(FIX.parent.parent)} ({len(r.body):,} bytes)")
    finally:
        fetcher.close()
        if "browser" in shared:
            shared["browser"].close()
            shared["ctx"].stop()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
