"""Build a wide human scoring sheet from one model's verified evidence.

Each paper is written as one row. The 18 rubric attributes are expanded across
columns using the same layout as make_validation_sample.py:
attr_1, attr_name_1, evidence_1, locations_1, score_1, notes_1, ..., score_sum.

Usage:
  python build_scoring_sheet.py --config config.yaml
  python build_scoring_sheet.py --config config.yaml --model qwen3
"""

import argparse
import os

import pandas as pd
import yaml

from make_validation_sample import score_sum_formula, validation_columns
from rubric import RUBRIC


BASE_COLS = ["paper_id", "doi", "first_author_year", "title", "model"]


def csv_value(value):
    return "" if pd.isna(value) else value


def blank_wide_row(paper, csv_row_number, cols_without_score_sum):
    row = {col: csv_value(paper[col]) if col in paper.index else "" for col in BASE_COLS}
    for attr_id, _principle, attr_name, _criterion in RUBRIC:
        row[f"attr_{attr_id}"] = attr_id
        row[f"attr_name_{attr_id}"] = attr_name
        row[f"evidence_{attr_id}"] = ""
        row[f"locations_{attr_id}"] = ""
        row[f"score_{attr_id}"] = ""
        row[f"notes_{attr_id}"] = ""
    row["score_sum"] = score_sum_formula(csv_row_number, cols_without_score_sum)
    return row


def build_wide_scoring_sheet(evidence):
    cols_without_score_sum = validation_columns(include_score_sum=False, base_cols=BASE_COLS)
    rows = []

    paper_cols = [col for col in BASE_COLS if col in evidence.columns]
    for csv_row_number, (_paper_key, group) in enumerate(
        evidence.sort_values(["paper_id", "attr_id"]).groupby(paper_cols, sort=False, dropna=False),
        start=2,
    ):
        row = blank_wide_row(group.iloc[0], csv_row_number, cols_without_score_sum)
        for _, attr in group.iterrows():
            attr_id = int(attr["attr_id"])
            row[f"attr_{attr_id}"] = attr_id
            row[f"attr_name_{attr_id}"] = csv_value(attr.get("attr_name", row[f"attr_name_{attr_id}"]))
            row[f"evidence_{attr_id}"] = csv_value(attr.get("evidence", ""))
            row[f"locations_{attr_id}"] = csv_value(attr.get("locations", attr.get("pages", "")))
        rows.append(row)

    return pd.DataFrame(rows, columns=validation_columns(base_cols=BASE_COLS))


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--model", default="", help="model name to build from (default: primary_model)")
    args = ap.parse_args()

    with open(args.config) as f:
        cfg = yaml.safe_load(f)

    out_dir = cfg["paths"]["out_dir"]
    model = args.model or cfg["primary_model"]
    evidence_path = os.path.join(out_dir, "evidence_long.csv")

    df = pd.read_csv(evidence_path)
    d = df[df["model"] == model].copy()
    if d.empty:
        raise SystemExit(f"No rows for model '{model}'. Run extract.py first.")

    required = {"paper_id", "doi", "first_author_year", "title", "model", "attr_id", "attr_name", "evidence"}
    missing = sorted(required - set(d.columns))
    if missing:
        raise SystemExit(f"{evidence_path} is missing required columns: {', '.join(missing)}")

    sheet = build_wide_scoring_sheet(d)
    suffix = "" if model == cfg["primary_model"] else f"_{model}"
    path = os.path.join(out_dir, f"scoring_sheet{suffix}.csv")
    sheet.to_csv(path, index=False)
    print(f"Wrote {path} from model '{model}' ({len(sheet)} papers, {len(sheet.columns)} columns).")


if __name__ == "__main__":
    run()
