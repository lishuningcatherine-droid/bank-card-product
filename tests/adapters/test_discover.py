"""Discover adapter tests on verbatim official pages (tests/fixtures/discover/RETRIEVED.txt, 2026-11-09)."""

from decimal import Decimal

from tests.adapters._helpers import rates, run_official


def test_it_cash_back() -> None:
    c = run_official("discover", "it-cash-back", "it-cash-back.html")
    assert c.parser_version == "discover/1.1.0"
    assert c.name == "Discover it Cash Back Credit Card"
    assert c.value("annual_fee_cents") == 0  # "No annual fee"
    assert (c.value("purchase_apr_min_pct"), c.value("purchase_apr_max_pct")) == (
        Decimal("18.74"),
        Decimal("28.74"),
    )
    r = rates(c)
    assert r["rotating"] == (
        "5pct",
        None,
    )  # "... at different places you shop each quarter ... when you activate."
    assert r["other"] == ("1pct", None)
    [o] = [o.value for o in c.offers if o.value]
    # the footnote with the full terms, never the FAQ's "So if you earn $50 cash back, we'll give you another $50."
    assert (o.amount_max, o.reward_unit, o.requirement_min_cents, o.qualification_window_count) == (
        20000,
        "cents",
        50000,
        3,
    )
    assert "in the past 48 months" in o.verbatim_text


def test_it_miles_has_no_fixed_offer() -> None:
    c = run_official("discover", "it-miles", "it-miles.html")
    assert c.name == "Discover it Miles Credit Card"
    assert rates(c)["other"] == ("1.5x", None)
    # the first-year miles match states no amount: not a fixed-amount offer
    assert c.offers == []


def test_it_student_cash_back_has_no_fixed_offer() -> None:
    c = run_official("discover", "it-student-cash-back", "it-student-cash-back.html")
    assert c.value("annual_fee_cents") == 0
    assert rates(c)["rotating"] == ("5pct", None)
    # the first-year Cashback Match states no amount: not a fixed-amount offer
    assert c.offers == []


def test_it_student_2026_12_name_without_h1_and_statement_credit_offer() -> None:
    """The page design of 2026-12-29 has no h1 (the name is the hero's eyebrow h2) and states the offer as "Earn a
    $100 statement credit when you open a Discover it Student Cash Back card and spend $300 in the first 3 months"."""
    c = run_official("discover", "it-student-cash-back", "it-student-cash-back-2026-12-29.rendered.html")
    assert c.name == "Discover it Student Cash Back"  # same name, and so the same key, as the earlier h1
    assert c.value("segment") == "consumer" and c.value("annual_fee_cents") == 0
    [o] = [o.value for o in c.offers if o.value]
    assert (o.amount_max, o.reward_unit, o.requirement_min_cents) == (10000, "cents", 30000)
    assert (o.qualification_window_count, o.qualification_window_unit) == (3, "months")
    assert [(r.value.category, str(r.value.rate)) for r in c.reward_rates if r.value] == [
        ("rotating", "5"),
        ("other", "1"),
    ]
