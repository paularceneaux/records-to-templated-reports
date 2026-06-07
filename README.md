# Records to Templated Reports

A deterministic reporting layer that joins already-clean records to their source
documents, then renders one report per recipient in **each recipient's own
format** as drafts a human reviews before sending.

The problem it comes from is a familiar one in finance and grant reporting: the
data is already in good shape. Transactions are categorized in the accounting
system; the receipts and source documents are scanned and filed a folder away.
What is missing is the connective layer between those clean inputs and the six or
eight report layouts different funders or vendors each expect, each on its own
short window. So the same clean data gets reshaped by hand into format after
format every cycle. This is that missing layer.

```
  Categorized records        Scanned source docs
        │                          │
        └──────────┬───────────────┘
                   ▼
              JOIN by doc_id   ──  every line carries its proof;
                   │               unmatched lines are surfaced, not dropped
                   ▼
              FILTER per recipient (category / grant code / date window)
                   │
                   ▼
              RENDER each recipient's template  ──>  one report file each
```

There is deliberately **no LLM**. Reporting against clean financial data should
be exact and auditable, so the join, the filtering, and the layout are all plain
Python you can read line for line.

## What it shows

- **Record-to-source join** — each reported line is tied to its scanned proof
  document, and lines with no match are flagged, never silently lost
- **Per-recipient selection** — filter by category, grant code, and date window
  from a small config, so each funder sees only their slice
- **One dataset, many formats** — a `detailed` layout and a `summary` (rolled up
  by category) layout from the same lines, picked per recipient
- **Drafts for review** — reports are written to files for a human to check
  before they go out

## Quick start

Runs fully offline, standard library only:

```bash
python generate_reports.py \
    --transactions data/transactions.example.json \
    --documents data/documents.example.json \
    --recipients recipients.example.json \
    --out-dir out
```

The example data is built to exercise the edges: three recipients each on a
different filter, two layout formats, and one transaction whose source document
is intentionally missing so you can see the `MISSING SOURCE DOC` marker and the
warning instead of a silent drop.

Output goes to `out/` as one `.txt` per recipient.

## Adapting it

The transaction, document, and recipient schemas are simple JSON
(`data/*.example.json`, `recipients.example.json`). Add a layout by extending
`render_report()`, or new filters in `select_for_recipient()`. This is an
illustration of the join-and-template pattern, not a production reporting system.

## License

MIT — see [LICENSE](LICENSE).
