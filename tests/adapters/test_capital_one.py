"""Capital One adapter tests on verbatim official pages (tests/fixtures/capital_one/RETRIEVED.txt, 2026-10-13).

Every expected value below was read off the fixture's page text by hand.
"""

from decimal import Decimal

import pytest

from bankrec.classify.classifier import classify
from bankrec.dedup.canonical import canonical_key
from bankrec.ingest.common.html import parse_html
from bankrec.model import NullReason, PageType
from bankrec.registry.loader import load_registry
from tests.adapters._helpers import FIX, rates, run_adapter, run_official

C = FIX / "capital_one"


def test_venture_x_showcase_pairs() -> None:
    c = run_official("capital_one", "venture-x", "www-credit-cards-venture-x.html")
    assert c.parser_version == "capital_one/1.4.0"
    assert c.name == "Venture X"
    assert c.value("annual_fee_cents") == 39500
    assert (c.value("purchase_apr_min_pct"), c.value("purchase_apr_max_pct")) == (
        Decimal("19.74"),
        Decimal("28.74"),
    )
    assert c.value("credit_profile_guidance") == "Excellent"  # issuer-published "Credit Level"
    assert c.value("foreign_tx_fee_pct") == Decimal("0")
    assert c.value("reward_currency") == "miles" and c.value("base_rate") == Decimal("2")
    r = rates(c)
    assert r["other"] == ("2x", None)
    # 10X / 5X are "booked through Capital One Travel": portal-only, never applied to general spend.
    assert all(x.value.portal_only for x in c.reward_rates if x.value and x.value.category != "other")
    # The static page states no welcome offer (only a referral bonus, which is not one).
    assert not [o for o in c.offers if o.value]


def test_venture_name_from_eyebrow_and_static_offer() -> None:
    c = run_official("capital_one", "venture", "www-credit-cards-venture.html")
    # The h1 is a promotion ("Enjoy a $300 stays credit, plus earn 75K bonus miles"); the name is the eyebrow line.
    assert c.name == "Venture Rewards from Capital One"
    assert c.value("annual_fee_cents") == 9500
    assert c.value("foreign_tx_fee_pct") == Decimal("0")
    [o] = [o.value for o in c.offers if o.value]
    assert (o.amount_qualifier, o.amount_max, o.reward_unit) == ("exact", 75000, "miles")
    assert (o.requirement_min_cents, (o.qualification_window_count, o.qualification_window_unit)) == (
        400000,
        (3, "months"),
    )


def test_venture_classifies_as_product_with_heading_selector() -> None:
    reg = load_registry(require_sources=False)
    bank = reg.bank("capital_one")
    doc = parse_html((C / "www-credit-cards-venture.html").read_text())
    url = "https://www.capitalone.com/credit-cards/venture/"
    name = "Venture Rewards from Capital One"
    # Without the bank's heading selector the promotional h1 hides the product heading: not a product page.
    assert (
        classify(url, doc, name, source_kind="product_detail").page_type
        is not PageType.official_product_detail
    )
    cl = classify(
        url, doc, name, source_kind="product_detail", heading_selectors=bank.product_heading_selectors
    )
    assert cl.page_type is PageType.official_product_detail


def test_savor_intro_apr_and_multi_category_rate() -> None:
    c = run_official("capital_one", "savor", "www-credit-cards-savor.html")
    assert c.value("annual_fee_cents") == 0  # showcase headline "$0 annual fee"
    assert c.value("intro_purchase_apr_pct") == Decimal("0") and c.value("intro_purchase_apr_months") == 12
    assert c.value("intro_bt_apr_months") == 12
    assert (c.value("purchase_apr_min_pct"), c.value("purchase_apr_max_pct")) == (
        Decimal("18.74"),
        Decimal("28.74"),
    )
    r = rates(c)
    assert r["groceries"] == r["dining"] == r["entertainment"] == r["streaming"] == ("3pct", None)
    assert r["other"] == ("1pct", None)
    [o] = [o.value for o in c.offers if o.value]
    assert (o.amount_max, o.reward_unit, o.requirement_min_cents) == (20000, "cents", 50000)


def test_platinum_secured_deposit_and_no_rewards() -> None:
    c = run_official("capital_one", "platinum-secured", "www-credit-cards-platinum-secured.html")
    assert c.value("is_secured") is True
    assert c.value("secured_min_deposit_cents") == 4900  # "$49, $99 or $200 minimum refundable deposit"
    assert c.value("purchase_apr_min_pct") == c.value("purchase_apr_max_pct") == Decimal("29.24")
    assert c.reward_rates == [] and c.value("reward_currency") is None


def test_spark_cash_business_segment_and_intro_fee() -> None:
    c = run_official("capital_one", "spark-cash", "www-small-business-credit-cards-spark-cash.html")
    assert c.value("segment") == "business"  # /small-business/ page; the name "Spark Cash" does not say so
    # "Enjoy a $0 annual fee for the first year, and then $95 after that."
    assert (c.value("intro_annual_fee_cents"), c.value("annual_fee_cents")) == (0, 9500)
    assert c.value("purchase_apr_min_pct") == Decimal("24.74")
    assert c.value("base_rate") == Decimal("2") and c.value("reward_currency") == "cashback"
    [o] = [o.value for o in c.offers if o.value]
    assert (
        o.amount_max,
        o.reward_unit,
        o.requirement_min_cents,
        (o.qualification_window_count, o.qualification_window_unit),
    ) == (
        100000,
        "cents",
        1000000,
        (3, "months"),
    )


def test_logic_on_synthetic_placeholders() -> None:
    # Capital One's savings APY is client-rendered; a NaN placeholder must become missing (requires_render).
    s = run_adapter("capital_one", FIX / "example_bank" / "pages" / "savings_static_nan.html", "high-yield")
    assert s.fields["apy_pct"].null_reason is NullReason.requires_render


# ---- the page design seen from 2026-11 (fixtures *-2026-11-19.html): no h1, the card name in an uppercase label,
# facts as eyebrow h3 labels followed by their value, footnote numbers right after sentences. Values read by hand.


def test_new_design_classifies_as_product_page_not_faq() -> None:
    """The 2026-11-19 GitHub run rejected these pages as FAQ pages (no h1, an FAQ section with 5–6 questions)."""
    reg = load_registry(require_sources=False)
    bank = reg.bank("capital_one")
    for fixture, slug in (
        ("savor-student-2026-11-19.html", "savor-student"),
        ("platinum-secured-2026-11-19.html", "platinum-secured"),
        ("venture-2026-11-19.html", "venture"),
    ):
        src = next(s for s in reg.sources if s.bank_id == "capital_one" and s.slug == slug)
        doc = parse_html((C / fixture).read_text())
        assert not doc.h1
        if slug != "venture":  # (Venture's title names it; the two rejected pages' titles do not)
            bare = classify(str(src.source_url), doc, src.expected_entity, source_kind="product_detail")
            assert bare.page_type is PageType.faq  # what the run saw, without the label selector
        cl = classify(
            str(src.source_url),
            doc,
            src.expected_entity,
            source_kind="product_detail",
            heading_selectors=bank.product_heading_selectors,
        )
        assert cl.page_type is PageType.official_product_detail, (fixture, cl)


def test_new_design_venture() -> None:
    c = run_official("capital_one", "venture", "venture-2026-11-19.html")
    assert c.name == "Venture Rewards"  # the uppercase label; same canonical key as "… from Capital One"
    assert c.value("annual_fee_cents") == 9500  # "Annual fee" / "$95"
    assert (c.value("purchase_apr_min_pct"), c.value("purchase_apr_max_pct")) == (
        Decimal("19.74"),
        Decimal("28.74"),
    )  # "Purchase rate" / "19.74% - 28.74% variable APR"
    assert c.value("foreign_tx_fee_pct") == Decimal("0")
    [o] = [o.value for o in c.offers if o.value]
    assert (o.amount_max, o.reward_unit, o.requirement_min_cents) == (75000, "miles", 400000)
    assert (o.qualification_window_count, o.qualification_window_unit) == (3, "months")
    r = rates(c)
    assert r["other"] == ("2x", None) and "hotel" in str(r)
    # "Capital One Entertainment: Earn 5X miles on purchases and get cardholder-only access to VIP packages, ...,
    # dining and more" is a perk of that program, not a dining rate
    assert not any(k.startswith("dining") for k in r)


def test_new_design_savor_student_name_casing_and_footnotes() -> None:
    c = run_official("capital_one", "savor-student", "savor-student-2026-11-19.html")
    # the label is "savor rewards for students" in the HTML (CSS uppercases it); the card art's alt gives the casing
    assert c.name == "Savor Rewards for Students"
    assert c.value("annual_fee_cents") == 0
    assert (c.value("purchase_apr_min_pct"), c.value("purchase_apr_max_pct")) == (
        Decimal("18.74"),
        Decimal("28.74"),
    )
    [o] = [o for o in c.offers if o.value]
    assert (o.value.amount_max, o.value.requirement_min_cents) == (5000, 10000)
    assert o.value.verbatim_text.endswith("from account opening.")  # footnote "3" removed


def test_new_design_platinum_secured() -> None:
    c = run_official("capital_one", "platinum-secured", "platinum-secured-2026-11-19.html")
    assert c.name == "Platinum Secured"
    assert c.value("annual_fee_cents") == 0
    assert (
        c.value("purchase_apr_min_pct") == c.value("purchase_apr_max_pct") == Decimal("29.24")
    )  # "PURCHASE RATE"
    assert not [o for o in c.offers if o.value]
    # "Refundable deposit | A $49, $99 or $200 minimum refundable deposit opens your account." (h2 + p)
    assert c.value("secured_min_deposit_cents") == 4900


# ---- pages of 2026-12-28 (tests/fixtures/capital_one/RETRIEVED.txt)
@pytest.mark.parametrize("slug", ["savor-student", "quicksilver-student"])
def test_student_elevated_offer_2026_12(slug: str) -> None:
    c = run_official("capital_one", slug, f"{slug}-2026-12-28.html")
    [o] = [o for o in c.offers if o.value]
    v = o.value
    assert (v.amount_max, v.reward_unit, v.requirement_min_cents) == (10000, "cents", 30000)
    assert (v.qualification_window_count, v.qualification_window_unit) == (3, "months")
    # "earn an elevated $100 cash bonus once you spend $300 within the first 3 months from account opening" + "3"
    assert v.verbatim_text.endswith("from account opening")
    assert c.value("offer_capture") is True


def test_venture_x_2026_12_travel_credit_is_not_a_rate() -> None:
    c = run_official("capital_one", "venture-x", "venture-x-2026-12-28.html")
    # The static page states only "Earn unlimited 2X miles and 75,000 bonus miles, plus enjoy a $300 annual travel
    # credit"; its category rates are filled in by script from card-apis.capitalone.com (robots-blocked). No rate is
    # read from the perk, and none is guessed.
    assert not [r for r in c.reward_rates if r.value and r.value.category == "travel"]
    [o] = [o for o in c.offers if o.value]
    assert (o.value.amount_max, o.value.requirement_min_cents) == (75000, 400000)


@pytest.mark.parametrize(
    ("slug", "page_name", "old_key_name"),
    [
        ("quicksilver-secured", "Quicksilver Secured Rewards", "Quicksilver Secured from Capital One"),
        ("venture-x", "Venture X Rewards", "Venture X"),
    ],
)
def test_renamed_cards_2026_12_keep_their_key(slug: str, page_name: str, old_key_name: str) -> None:
    """Renamed on the page; the owner decided (2026-12-28) they are the same cards: the record keeps its key."""
    reg = load_registry(require_sources=False)
    bank = reg.bank("capital_one")
    src = next(s for s in reg.sources if s.bank_id == "capital_one" and s.slug == slug)
    doc = parse_html((C / f"{slug}-2026-12-28.html").read_text())
    cl = classify(
        str(src.source_url),
        doc,
        src.expected_entity,
        source_kind="product_detail",
        heading_selectors=bank.product_heading_selectors,
    )
    assert cl.page_type is PageType.official_product_detail, cl
    c = run_official("capital_one", slug, f"{slug}-2026-12-28.html")
    assert c.name == page_name
    key = canonical_key(
        "capital_one", "credit_card", "consumer", src.product_key_name or c.name, None, "Capital One"
    )
    assert key == canonical_key("capital_one", "credit_card", "consumer", old_key_name, None, "Capital One")


def test_quicksilver_secured_2026_12() -> None:
    c = run_official("capital_one", "quicksilver-secured", "quicksilver-secured-2026-12-28.html")
    assert c.value("annual_fee_cents") == 0
    assert c.value("is_secured") is True
    assert (
        c.value("secured_min_deposit_cents") == 20000
    )  # "A $200 minimum refundable deposit opens your account."
    assert [(r.value.category, str(r.value.rate)) for r in c.reward_rates if r.value] == [("other", "1.5")]


@pytest.mark.parametrize(
    ("slug", "fixture", "rate"),
    [
        ("quicksilver-student", "quicksilver-student-2026-12-28.html", "5"),
        ("savor-student", "savor-student-2026-12-28.html", "8"),
    ],
)
def test_capital_one_entertainment_is_a_portal_rate(slug: str, fixture: str, rate: str) -> None:
    """ "Earn 5% cash back with Capital One Travel and 5% cash back with Capital One Entertainment": the second rate
    is for purchases through the Capital One Entertainment platform, not all entertainment (owner review item 419;
    the Savor Student 8% was dropped next to its 3% entertainment rate)."""
    c = run_official("capital_one", slug, fixture)
    ent = [
        r.value
        for r in c.reward_rates
        if r.value and r.value.category == "entertainment" and r.value.portal_only
    ]
    assert [str(r.rate) for r in ent] == [rate]
    assert any(k.kind == "portal_only" and "Capital One Entertainment" in k.text for k in ent[0].conditions)
    assert not [
        r.value
        for r in c.reward_rates
        if r.value
        and r.value.category == "entertainment"
        and not r.value.portal_only
        and str(r.value.rate) == rate
    ]
