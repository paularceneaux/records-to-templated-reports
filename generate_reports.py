#!/usr/bin/env python3
"""Join categorized records to their source documents, then render one report
per recipient in each recipient's own format.

The problem this comes from: the data is already clean. Transactions are already
categorized in the accounting system; the receipts and source documents are
already scanned and filed. What is missing is the connective layer between those
clean inputs and the handful of report templates different funders or vendors
each expect, each on its own format and on a tight window. People end up
hand-reshaping the same clean data into six or eight layouts every cycle.

This script is that connective layer:

  1. JOIN     - match each transaction to its scanned source document by a
                shared key (e.g. a document id), so every reported line carries
                proof. Lines that cannot be matched are reported, not dropped.

  2. FILTER   - select the transactions each recipient should see (by category,
                grant code, date window) from a small recipient config.

  3. RENDER   - lay the selected lines into each recipient's template and write
                one report file per recipient.

No LLM. This is deterministic reporting you can audit line for line.

Reference implementation with TOY data (`data/`) and TOY recipient configs
(`recipients.example.json`). Illustrative, not a turnkey reporting product.

Usage:
    python generate_reports.py \\
        --transactions data/transactions.example.json \\
        --documents data/documents.example.json \\
        --recipients recipients.example.json \\
        --out-dir out
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date


def join_documents(transactions: list[dict], documents: list[dict]) -> tuple[list[dict], list[dict]]:
    """Attach each transaction's source document by doc_id. Returns
    (joined, unmatched) where unmatched lines are surfaced, never silently lost."""
    doc_index = {str(d["doc_id"]): d for d in documents}
    joined, unmatched = [], []
    for tx in transactions:
        doc_id = str(tx.get("doc_id", ""))
        doc = doc_index.get(doc_id)
        row = dict(tx)
        if doc is None:
            row["source_document"] = None
            unmatched.append(row)
        else:
            row["source_document"] = doc.get("filename", doc_id)
        joined.append(row)
    return joined, unmatched


def _in_window(tx_date: str, start: str | None, end: str | None) -> bool:
    if not tx_date:
        return False
    d = date.fromisoformat(tx_date)
    if start and d < date.fromisoformat(start):
        return False
    if end and d > date.fromisoformat(end):
        return False
    return True


def select_for_recipient(joined: list[dict], cfg: dict) -> list[dict]:
    """Filter joined lines down to what one recipient should receive."""
    categories = set(cfg.get("categories", [])) or None
    grant_code = cfg.get("grant_code")
    start = cfg.get("start_date")
    end = cfg.get("end_date")

    out = []
    for tx in joined:
        if categories is not None and tx.get("category") not in categories:
            continue
        if grant_code is not None and tx.get("grant_code") != grant_code:
            continue
        if (start or end) and not _in_window(tx.get("date", ""), start, end):
            continue
        out.append(tx)
    return out


def render_report(recipient: str, lines: list[dict], cfg: dict) -> str:
    """Render one recipient's report. The 'format' key picks the layout, so each
    recipient gets the structure they actually accept."""
    fmt = cfg.get("format", "detailed")
    total = round(sum(float(l["amount"]) for l in lines), 2)
    header = (f"REPORT FOR: {recipient}\n"
              f"Period: {cfg.get('start_date', 'n/a')} to {cfg.get('end_date', 'n/a')}\n"
              f"Lines: {len(lines)}   Total: ${total:,.2f}\n")

    if fmt == "summary":
        # Totals rolled up by category only.
        by_cat: dict[str, float] = {}
        for l in lines:
            by_cat[l["category"]] = round(by_cat.get(l["category"], 0.0) + float(l["amount"]), 2)
        body = "\n".join(f"  {cat}: ${amt:,.2f}" for cat, amt in sorted(by_cat.items()))
        return f"{header}\nBY CATEGORY:\n{body}\n"

    # detailed: one line each, with the source document attached as proof.
    rows = []
    for l in lines:
        src = l.get("source_document") or "(MISSING SOURCE DOC)"
        rows.append(f"  {l['date']}  {l['category']:<18}  ${float(l['amount']):>10,.2f}  [{src}]")
    body = "\n".join(rows) if rows else "  (no matching transactions)"
    return f"{header}\nDETAIL:\n{body}\n"


def slugify(name: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in name.lower()).strip("_")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--transactions", required=True)
    ap.add_argument("--documents", required=True)
    ap.add_argument("--recipients", required=True)
    ap.add_argument("--out-dir", default="out", help="Directory for rendered reports")
    args = ap.parse_args()

    with open(args.transactions, encoding="utf-8") as fh:
        transactions = json.load(fh)
    with open(args.documents, encoding="utf-8") as fh:
        documents = json.load(fh)
    with open(args.recipients, encoding="utf-8") as fh:
        recipients = json.load(fh)

    joined, unmatched = join_documents(transactions, documents)
    if unmatched:
        print(f"WARNING: {len(unmatched)} transaction(s) have no source document; "
              f"they will render with a MISSING SOURCE DOC marker.", file=sys.stderr)

    os.makedirs(args.out_dir, exist_ok=True)
    written = []
    for cfg in recipients:
        name = cfg["recipient"]
        lines = select_for_recipient(joined, cfg)
        report = render_report(name, lines, cfg)
        path = os.path.join(args.out_dir, f"{slugify(name)}.txt")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(report)
        written.append((name, len(lines), path))

    for name, n, path in written:
        print(f"  {name}: {n} line(s) -> {path}")
    print(f"\nWrote {len(written)} report(s). Drafts for human review before sending.",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
