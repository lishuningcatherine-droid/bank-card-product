# Peer-chat card-pack prototype

A single static file (`index.html`): a one-question-at-a-time chat, then a pop-out card-pack report. It is a design
prototype, not part of the production web app (`web/`).

## Data

- **Sample mode (default):** with no `cards.data.js` next to `index.html`, it shows `SAMPLE_CARDS`, fictional
  Example Bank cards flagged `isPlaceholder`.
- **Real mode:** export the catalogue from a running bankrec API, then open `index.html` again:

  ```sh
  uv run python prototypes/peer-chat/export_cards.py                      # API at http://localhost:8000
  uv run python prototypes/peer-chat/export_cards.py --api http://127.0.0.1:8010
  ```

  The script writes the API's consumer credit-card `ProductView` records unchanged to `cards.data.js`
  (git-ignored: it is a dated snapshot). `adaptProduct()` in `index.html` maps each record to the `CARDS` shape.
  It shows only values the record holds, including the offer's verbatim text, its last-checked time and the official
  link. "Up to" offers count $0 and points are valued at 1.0¢.

## Where the logic lives (`index.html`)

| Piece | What it does |
|---|---|
| `QUESTIONS` | the five questions and their quick options |
| `analyzeTurn(stepIndex, userText)` | rule-based answer parsing → `{ reply, signals, effect, patch }`; swap for an LLM |
| `CARD_PACKS` + `rankPacks()` | pack weights per profile flag and a credit gate |
| `adaptProduct()` + `pickCards()` | real-catalogue mapping, per-pack fit, main/sub pick |

## Known gaps

- Issuers rarely publish a credit-score requirement, so the pack credit gate is an estimate by card type.
- Rotating-category and portal-only rates are not used for pack fit.
- The report is not saved anywhere; answers stay in the page.
