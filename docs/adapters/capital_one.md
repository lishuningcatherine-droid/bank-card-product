# Capital One adapter (`ingest/adapters/capital_one.py`)

- **Parser version:** `capital_one/1.0.0`
- **Built from:** 27 verbatim card pages retrieved from `www.capitalone.com` on 2026-10-13 (plain HTTP, robots
  checked, ≥ 3 s per host). Five are kept as fixtures in `tests/fixtures/capital_one/` (`RETRIEVED.txt`), covering the
  consumer showcase template, the promotional-h1 template (Venture) and the small-business template;
  `tests/adapters/test_capital_one.py` asserts values read by hand off each page.
- **Rules:** `config/banks/capital_one.rules.yaml` · **Bank config:** `config/banks/capital_one.yaml` ·
  **Sources:** `config/sources/capital_one.yaml` (22 card pages).

## How it reads a Capital One card page

| Field | Where |
|---|---|
| Name | The `h1`, unless it is a promotion (Venture: "Enjoy a $300 stays credit, plus earn 75K bonus miles") or is not visible; then the "… from Capital One" eyebrow line, then the document title when the page states it. The bank config declares `.eyebrow` as a product heading for the classifier. |
| Annual fee, APR, credit level, security deposit | Showcase pairs: `h3.showcase-headline` + `.showcase-body` ("Annual Fee" / "$395", "Purchase Rate", "Low intro APR", "Credit Level", "Security Deposit"). Small-business pages: lines "$395 annual fee", "24.74% variable APR.", "Enjoy a $0 annual fee for the first year, and then $95 after that.", or the FAQ answer "has an annual fee of $150". |
| Foreign transaction fee | "No foreign transaction fees" in a showcase pair or a line → 0; otherwise missing. |
| Earn rates | Rate headlines with their body ("10X" + "Miles on hotels & rental cars booked through Capital One Travel"), "Unlimited Rewards" bodies, and "Earn/Get unlimited N% / NX …" lines. "…, plus 1% cash back on all other purchases" is split. Rates booked through Capital One (Business) Travel are portal-only. |
| Welcome offer | "Earn a one-time $X cash bonus / N bonus miles … once/when you spend $Y …" stated in the static HTML. |
| Segment | Business when the page is under `/small-business/` (names such as "Spark Cash" do not say "Business"). |

## Known limitations

- **No rendering.** The page script loads card data from `card-apis.capitalone.com`; that host's robots.txt answers
  403, which the fetcher treats as disallow-all (DESIGN §24.5), so the renderer aborts the request and the app shows
  "Page Not Found". Sources are fetched with plain HTTP; offers stated in the static HTML are recorded (DESIGN §24.6).
  An offer shown only by the script is not seen.
- **Quicksilver** states neither its annual fee nor its APR in the static HTML → needs review (manual capture).
- Business cards and Platinum/QuicksilverOne/SavorOne do not state their foreign transaction fee on the page →
  Partially verified. Venture X Business and Spark Cash Plus are pay-in-full cards: no APR stated (correct).
- **Not registered:** Kohl's, Bass Pro Shops and Cabela's pages state nothing usable statically; T-Mobile and REI pay
  rewards in the retailer's own currency (would be mis-valued as cash back); the union-affinity `partner/up/…` pages.
- "for Good Credit" variants are separate products (no welcome bonus or intro APR); the fuzzy-duplicate pairs they
  form with the main cards are in the review queue, never auto-merged.
- Checking and savings (360 Checking, 360 Performance Savings) are offered but not yet ingested.

## Page design of 2026-11 (DESIGN §27.15)
Venture, Savor, Savor Rewards for Students and Platinum Secured pages (fixtures `*-2026-11-19.html`): no `h1`; the
card name is an uppercase label (`[class*="grv-tw-uppercase"]`, a bank heading selector), cased as the card art's
alt text; facts are `h3.grv-tw-utility-eyebrow-medium` labels ("Annual fee", "PURCHASE RATE") followed by their
value; footnote numbers follow sentences directly and are removed. Pages still using the earlier design
(Quicksilver for Students, Venture X) are read as before.


Platinum Secured on the 2026-11 design states its deposit as a feature heading and sentence (`h2` "Refundable
deposit", then "A $49, $99 or $200 minimum refundable deposit opens your account."); `_pairs` reads `h2` headings
followed by a `p` as fact pairs, and the deposit pair accepts that label (parser 1.2.0, 2026-12-28).

## Pages of 2026-12-28 (parser 1.3.0)
- Savor and Quicksilver for Students: "new cardmembers can earn an **elevated** $100 cash bonus once you spend $300
  within the first 3 months from account opening" is read as the offer; a footnote number glued to the last word
  ("opening3") is dropped.
- Venture X: the static page states only "Earn unlimited 2X miles and 75,000 bonus miles, plus enjoy a $300 annual
  travel credit"; the 10X/5X/2X figures are filled in by script from `card-apis.capitalone.com` (robots-blocked).
  A headline's bonus and perks are split off before rates are read, so the travel credit is not a travel rate. No
  rate is inferred; `base_rate` stays a parser regression (last-good values kept) until the owner decides.
- The pages now name "Venture X Rewards" and "Quicksilver Secured Rewards". Owner decision 2026-12-28: same cards,
  history kept. The sources set `product_key_name` ("Venture X", "Quicksilver Secured"), so the records keep their
  canonical keys; the published name follows the page (a name change, reviewed like any other change).

## 2026-12-30: Capital One Entertainment is a portal (parser 1.4.0)

"Earn 5% cash back with Capital One Travel and 8% cash back with Capital One Entertainment": the entertainment rate
is for purchases through the Capital One Entertainment platform (`portal_only`, `src/bankrec/parsers/rewards.py`
`_PORTAL`), not all entertainment. Before, Quicksilver Student read a flat 5% entertainment rate (owner review item
419) and Savor Student dropped its 8% next to the 3% entertainment rate.
