"""Build the human scoring sheet from the primary model's verified evidence.

One row per (paper, attribute), showing the evidence and pages, with three empty
columns for two independent annotators and an adjudicator. Reported results use
score_final.

Usage:
  python build_scoring_sheet.py --config config.yaml
""""""Build a human scoring sheet from one model's verified evidence.

One row per (paper, attribute), showing the evidence and its file:page locations,
with empty columns for two annotators and an adjudicator. Reported results use
score_final. By default the primary model is used; --model builds a sheet from any
model, which is how you create the per-model sheets for the reproducibility check.

Usage:
  python build_scoring_sheet.py --config config.yaml
  python build_scoring_sheet.py --config config.yaml --model qwen3
"""

import os
import argparse
import yaml
import pandas as pd


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--model", default="", help="model name to build from (default: sonnet)")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.config))
    out_dir = cfg["paths"]["out_dir"]
    model = args.model or cfg["primary_model"]

    df = pd.read_csv(os.path.join(out_dir, "evidence_long.csv"))
    d = df[df["model"] == model].copy()
    if d.empty:
        raise SystemExit(f"No rows for model '{model}'. Run extract.py first.")

    cols = ["paper_id", "doi", "first_author_year", "title", "attr_id", "attr_name", "evidence", "locations"]
    d = d[cols].sort_values(["paper_id", "attr_id"])
    d["score_ann1"] = ""
    d["score_ann2"] = ""
    d["score_final"] = ""
    suffix = "" if model == cfg["primary_model"] else f"_{model}"
    path = os.path.join(out_dir, f"scoring_sheet{suffix}.csv")
    d.to_csv(path, index=False)
    print(f"Wrote {path} from model '{model}' ({len(d)} rows).")


if __name__ == "__main__":
    run()


import os
import argparse
import yaml
import pandas as pd


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.config))
    out_dir = cfg["paths"]["out_dir"]

    df = pd.read_csv(os.path.join(out_dir, "evidence_long.csv"))
    primary = cfg["primary_model"]
    d = df[df["model"] == primary].copy()
    if d.empty:
        raise SystemExit(f"No rows for primary model '{primary}'. Run extract.py first.")

    cols = ["paper_id", "doi", "first_author_year", "attr_id", "attr_name", "evidence", "pages"]
    d = d[cols].sort_values(["paper_id", "attr_id"])
    d["score_ann1"] = ""
    d["score_ann2"] = ""
    d["score_final"] = ""
    path = os.path.join(out_dir, "scoring_sheet.csv")
    d.to_csv(path, index=False)
    print(f"Wrote {path} from primary model '{primary}' ({len(d)} rows).")


if __name__ == "__main__":
    run()
