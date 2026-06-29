"""Draw a random validation subsample and write a blank full-text scoring sheet.

An annotator fills score_fulltext by reading each full PDF, attribute by attribute,
WITHOUT looking at the model-retrieved evidence. Comparing these scores with the
pipeline's scores measures whether retrieval missed evidence (recall), which the
main pipeline cannot check on itself.

Usage:
  python make_validation_sample.py --config config.yaml --n 30 --seed 42
  python make_validation_sample.py --config config.yaml --n 30 --stratum modality
"""

import os
import argparse
import yaml
import pandas as pd
from rubric import RUBRIC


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

    rows = []
    for _, p in sample.iterrows():
        for i, _prin, name, _crit in RUBRIC:
            rows.append({
                "paper_id": p["paper_id"],
                "first_author_year": p.get("first_author_year", ""),
                "attr_id": i,
                "attr_name": name,
                "score_fulltext": "",
                "notes": "",
            })

    path = os.path.join(out_dir, "validation_blank.csv")
    pd.DataFrame(rows).to_csv(path, index=False)
    ids = ", ".join(str(x) for x in sorted(sample["paper_id"]))
    print(f"Sampled {len(sample)} papers (seed {args.seed}): {ids}")
    print(f"Wrote {path}. Fill score_fulltext (0/1) from the full PDFs, blind to the model evidence.")


if __name__ == "__main__":
    run()
