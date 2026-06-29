"""Smoke test: run the first N papers through every configured model and report health.

For each (model, paper) it checks that the PDF resolves by DOI, that text was
extracted, that the model returned parseable JSON, and how many quotes verified.
Writes to outputs/smoke_raw, separate from the real run, so your main outputs are
untouched.

Usage:
  python test_run.py --config config.yaml --n 3
"""

import os
import json
import argparse
import yaml
import pandas as pd

from rubric import RUBRIC
import prompt as P
import pdf_utils as PU
import extract as E


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--n", type=int, default=3)
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))
    papers = pd.read_csv(cfg["paths"]["papers_csv"]).head(args.n)
    smoke_dir = os.path.join(cfg["paths"]["out_dir"], "smoke_raw")
    os.makedirs(smoke_dir, exist_ok=True)
    system = P.build_system()
    print(f"Prompt hash: {P.prompt_hash()} | attributes: {len(RUBRIC)} | papers: {len(papers)}")

    ok = True
    for mname, mcfg in cfg["models"].items():
        print(f"\n=== model: {mname} ({mcfg['model']}) ===")
        for _, row in papers.iterrows():
            doi = row["doi"]
            pdfs = PU.resolve_pdfs(cfg["paths"]["pdf_dir"], doi)
            if not pdfs:
                print(f"  paper {row['paper_id']} {doi}: NO PDF  <- check data/papers/ and DOI naming")
                ok = False
                continue
            units = PU.extract_units(pdfs)
            chars = sum(len(u["text"]) for u in units)
            files = sorted({u["file"] for u in units})
            if chars == 0:
                print(f"  paper {row['paper_id']} {doi}: PDF has no text layer (scanned?) <- needs OCR")
                ok = False
                continue
            try:
                E.process_paper(cfg, mcfg, mname, system, row, smoke_dir, overwrite=True)
            except Exception as e:  # noqa: BLE001
                print(f"  paper {row['paper_id']} {doi}: MODEL CALL FAILED: {e}")
                ok = False
                continue
            d = json.load(open(E.raw_path(smoke_dir, doi, mname)))
            nret = sum(a["n_returned"] for a in d["attributes"].values())
            nver = sum(a["n_verified"] for a in d["attributes"].values())
            print(f"  paper {row['paper_id']}: {len(pdfs)} pdf(s) {files}, {len(units)} pages, "
                  f"{chars} chars, {d['n_chunks']} chunk(s), quotes verified {nver}/{nret}")

    print("\nTEST RUN", "PASSED" if ok else "HAD ISSUES (see above)")


if __name__ == "__main__":
    run()