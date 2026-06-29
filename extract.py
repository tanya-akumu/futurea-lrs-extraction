"""Extract rubric evidence from local PDFs across one or more models.

Per (model, paper): resolve the PDF(s) by DOI, extract text, split to fit the model
context, retrieve evidence for all 18 attributes, verify every quote against the PDF,
and write a self-contained per-paper JSON. The CSVs are then assembled from those JSONs.

Resumable: a (paper, model) whose JSON already exists is skipped, so an interrupted
run continues where it stopped. Use --overwrite to redo, --assemble-only to rebuild
the CSVs from existing JSONs without calling any model.

No scoring is done here. Authors score from the evidence (see build_scoring_sheet.py).

Usage:
  python extract.py --config config.yaml
  python extract.py --config config.yaml --models sonnet --limit 5
  python extract.py --config config.yaml --assemble-only
"""

import os
import json
import glob
import argparse
from datetime import datetime, timezone

import yaml
import pandas as pd

from rubric import RUBRIC
import prompt as P
import pdf_utils as PU
import models as M


def load_cfg(path):
    with open(path) as f:
        return yaml.safe_load(f)


def merge_chunk_results(results):
    merged = {str(i): {"quotes": [], "model_score": 0} for i, *_ in RUBRIC}
    for res in results:
        if not res:
            continue
        for k, v in res.get("attributes", {}).items():
            if k not in merged or not isinstance(v, dict):
                continue
            ev = v.get("evidence", [])
            if isinstance(ev, str):
                ev = [ev]
            for q in ev:
                if isinstance(q, str) and q.strip() and q.strip().upper() != "NOT FOUND":
                    merged[k]["quotes"].append(q.strip())
            try:
                merged[k]["model_score"] = max(merged[k]["model_score"], int(v.get("model_score", 0) or 0))
            except (TypeError, ValueError):
                pass
    for k in merged:
        seen, uniq = set(), []
        for q in merged[k]["quotes"]:
            if q not in seen:
                seen.add(q)
                uniq.append(q)
        merged[k]["quotes"] = uniq
    return merged


def raw_path(raw_dir, doi, mname):
    return os.path.join(raw_dir, f"{PU.sanitize_doi(doi)}__{mname}.json")


def process_paper(cfg, mcfg, mname, system, row, raw_dir, overwrite):
    doi = row["doi"]
    rp = raw_path(raw_dir, doi, mname)
    if os.path.exists(rp) and not overwrite:
        return "skip-done"
    pdfs = PU.resolve_pdfs(cfg["paths"]["pdf_dir"], doi)
    if not pdfs:
        return "skip-nopdf"

    units = PU.extract_units(pdfs)
    if not any(u["norm"] for u in units):
        return "skip-notext"   # likely a scanned PDF with no text layer
    chunks = PU.chunk_units(units, mcfg["max_context_chars"], cfg.get("chunk_overlap_chars", 600))

    results = [M.call_model(cfg, mcfg, system, P.build_user(row["paper_id"], doi, ch))[0] for ch in chunks]
    merged = merge_chunk_results(results)

    out = {
        "paper_id": int(row["paper_id"]),
        "doi": doi,
        "first_author_year": row.get("first_author_year", ""),
        "title": row.get("title", ""),
        "model": mname,
        "model_string": mcfg["model"],
        "source_files": sorted({u["file"] for u in units}),
        "n_chunks": len(chunks),
        "extraction_timestamp": datetime.now(timezone.utc).isoformat(),
        "attributes": {},
    }
    for i, prin, name, _crit in RUBRIC:
        k = str(i)
        quotes = merged[k]["quotes"]
        kept, locs = [], set()
        for q in quotes:
            ok, ls = PU.verify_quote(q, units)
            if ok:
                kept.append(q)
                locs.update(ls)
        out["attributes"][k] = {
            "principle": prin, "name": name,
            "evidence": kept, "locations": sorted(locs),
            "n_returned": len(quotes), "n_verified": len(kept),
            "model_score_provisional": merged[k]["model_score"],
        }
    with open(rp, "w") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    return "done"


def assemble(cfg):
    out_dir = cfg["paths"]["out_dir"]
    raw_dir = os.path.join(out_dir, "raw")
    rows, verif = [], {}
    for fn in sorted(glob.glob(os.path.join(raw_dir, "*.json"))):
        d = json.load(open(fn))
        m = d["model"]
        v = verif.setdefault(m, {"model": m, "model_string": d.get("model_string", ""),
                                 "n_papers": 0, "n_quotes_returned": 0, "n_quotes_verified": 0})
        v["n_papers"] += 1
        for k, a in d["attributes"].items():
            v["n_quotes_returned"] += a["n_returned"]
            v["n_quotes_verified"] += a["n_verified"]
            rows.append({
                "paper_id": d["paper_id"], "doi": d["doi"],
                "first_author_year": d.get("first_author_year", ""), "title": d.get("title", ""),
                "model": m, "attr_id": int(k), "principle": a["principle"], "attr_name": a["name"],
                "evidence": " || ".join(a["evidence"]), "locations": "; ".join(a["locations"]),
                "n_quotes_returned": a["n_returned"], "n_quotes_verified": a["n_verified"],
                "model_score_provisional": a["model_score_provisional"],
                "extraction_model": d.get("model_string", ""),
                "extraction_timestamp": d.get("extraction_timestamp", ""),
            })
    for v in verif.values():
        v["verified_rate"] = round(v["n_quotes_verified"] / v["n_quotes_returned"], 4) if v["n_quotes_returned"] else 0.0
    pd.DataFrame(rows).to_csv(os.path.join(out_dir, "evidence_long.csv"), index=False)
    pd.DataFrame(list(verif.values())).to_csv(os.path.join(out_dir, "verification_report.csv"), index=False)
    print(f"Assembled {len(rows)} rows from {raw_dir} into evidence_long.csv and verification_report.csv")


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--models", default="")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--assemble-only", action="store_true")
    args = ap.parse_args()

    cfg = load_cfg(args.config)
    out_dir = cfg["paths"]["out_dir"]
    raw_dir = os.path.join(out_dir, "raw")
    os.makedirs(raw_dir, exist_ok=True)

    if args.assemble_only:
        assemble(cfg)
        return

    papers = pd.read_csv(cfg["paths"]["papers_csv"])
    if args.limit:
        papers = papers.head(args.limit)
    system = P.build_system()
    model_names = [m.strip() for m in args.models.split(",") if m.strip()] or list(cfg["models"].keys())

    tally = {}
    for mname in model_names:
        mcfg = cfg["models"][mname]
        for _, row in papers.iterrows():
            try:
                status = process_paper(cfg, mcfg, mname, system, row, raw_dir, args.overwrite)
            except Exception as e:  # noqa: BLE001
                status = f"error: {type(e).__name__}"
                print(f"[{mname}] paper {row['paper_id']} ({row['doi']}): {e}", flush=True)
            tally[status] = tally.get(status, 0) + 1
            print(f"[{mname}] paper {row['paper_id']}: {status}", flush=True)

    print("Summary:", tally)
    assemble(cfg)


if __name__ == "__main__":
    run()