"""Draw a random validation subsample and write a blank full-text scoring sheet.

Each sampled paper is written as one row. The 18 rubric attributes are expanded
across columns so an annotator can fill score/evidence/notes by reading each full
PDF, WITHOUT looking at the model-retrieved evidence. Comparing these scores with
the pipeline's scores measures whether retrieval missed evidence (recall), which
the main pipeline cannot check on itself.

Usage:
  python make_validation_sample.py --config config.yaml --n 30 --seed 42
  python make_validation_sample.py --config config.yaml --n 30 --stratum modality
"""

import os
import argparse
import yaml
import pandas as pd
from rubric import RUBRIC


BASE_COLS = ["paper_id", "doi", "first_author_year", "title"]


def excel_column_name(index):
    name = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        name = chr(65 + remainder) + name
    return name


def score_sum_formula(csv_row_number, cols):
    score_cells = [
        f"{excel_column_name(cols.index(f'score_{attr_id}') + 1)}{csv_row_number}"
        for attr_id, _principle, _attr_name, _criterion in RUBRIC
    ]
    return f"=SUM({','.join(score_cells)})"


def make_wide_validation_rows(sample):
    cols = validation_columns(include_score_sum=False)
    rows = []
    for row_index, (_, paper) in enumerate(sample.iterrows(), start=2):
        row = {col: paper[col] if col in sample.columns else "" for col in BASE_COLS}
        for attr_id, _principle, attr_name, _criterion in RUBRIC:
            row[f"attr_{attr_id}"] = attr_id
            row[f"attr_name_{attr_id}"] = attr_name
            row[f"evidence_{attr_id}"] = ""
            row[f"locations_{attr_id}"] = ""
            row[f"score_{attr_id}"] = ""
            row[f"notes_{attr_id}"] = ""
        row["score_sum"] = score_sum_formula(row_index, cols)
        rows.append(row)
    return rows


def validation_columns(include_score_sum=True, base_cols=None):
    cols = (base_cols or BASE_COLS).copy()
    for attr_id, _principle, _attr_name, _criterion in RUBRIC:
        cols.extend([
            f"attr_{attr_id}",
            f"attr_name_{attr_id}",
            f"evidence_{attr_id}",
            f"locations_{attr_id}",
            f"score_{attr_id}",
            f"notes_{attr_id}",
        ])
    if include_score_sum:
        cols.append("score_sum")
    return cols


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--stratum", default="", help="optional column in papers.csv to stratify by (e.g. modality)")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))
    out_dir = cfg["paths"]["out_dir"]
    papers = pd.read_csv(cfg["paths"]["papers_csv"])

    if args.stratum and args.stratum in papers.columns:
        frac = args.n / len(papers)
        parts = []
        for _, g in papers.groupby(args.stratum):
            k = max(1, round(len(g) * frac))
            parts.append(g.sample(min(k, len(g)), random_state=args.seed))
        pooled = pd.concat(parts)
        sample = pooled.sample(min(args.n, len(pooled)), random_state=args.seed)
    else:
        sample = papers.sample(min(args.n, len(papers)), random_state=args.seed)

    path = os.path.join(out_dir, "manual_extraction_sample.csv")
    rows = make_wide_validation_rows(sample)
    pd.DataFrame(rows, columns=validation_columns()).to_csv(path, index=False)
    ids = ", ".join(str(x) for x in sorted(sample["paper_id"]))
    print(f"Sampled {len(sample)} papers (seed {args.seed}): {ids}")
    print(
        f"Wrote {path}. Fill score_1 through score_{len(RUBRIC)} (0/1) from the "
        "full PDFs in data/papers, blind to the model evidence. score_sum is the sum of those scores."
    )


if __name__ == "__main__":
    run()
