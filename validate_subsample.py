"""Compare full-text validation scores with the pipeline's evidence-based scores.

Set A = pipeline scores  (scoring_sheet.csv, column score_final), scored from model evidence.
Set B = full-text scores (validation_blank.csv, column score_fulltext), scored blind from the PDF.

Reports raw agreement, Cohen's kappa, and recall = P(A=1 | B=1): of the attributes that are
truly met according to the full text, the fraction the pipeline also marked met. A low recall
on an attribute means retrieval missed evidence there, which is the failure mode this check exists
to catch. (Over-scoring, A=1 while B=0, should be rare because every quote is verified.)

Usage:
  python validate_subsample.py --config config.yaml
"""

import os
import argparse
import yaml
import pandas as pd


def cohen_kappa(a, b):
    n = len(a)
    if n == 0:
        return float("nan")
    po = (a == b).mean()
    pa1, pb1 = a.mean(), b.mean()
    pe = pa1 * pb1 + (1 - pa1) * (1 - pb1)
    return round((po - pe) / (1 - pe), 4) if pe < 1 else 1.0


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.config))
    out = cfg["paths"]["out_dir"]

    A = pd.read_csv(os.path.join(out, "scoring_sheet.csv"))[
        ["paper_id", "attr_id", "attr_name", "score_final"]].rename(columns={"score_final": "A"})
    B = pd.read_csv(os.path.join(out, "validation_blank.csv"))[
        ["paper_id", "attr_id", "score_fulltext"]].rename(columns={"score_fulltext": "B"})

    m = A.merge(B, on=["paper_id", "attr_id"], how="inner").dropna(subset=["A", "B"])
    if m.empty:
        raise SystemExit("No overlapping filled rows. Fill score_final and score_fulltext first.")
    m["A"] = m["A"].astype(int)
    m["B"] = m["B"].astype(int)

    met = m[m["B"] == 1]
    overall = {
        "n_judgements": len(m),
        "raw_agreement": round((m["A"] == m["B"]).mean(), 4),
        "cohen_kappa": cohen_kappa(m["A"], m["B"]),
        "recall_on_met": round((met["A"] == 1).mean(), 4) if len(met) else float("nan"),
        "n_false_negatives": int(((m["B"] == 1) & (m["A"] == 0)).sum()),
    }
    print("Overall:", overall)

    rows = []
    for name, g in m.groupby("attr_name"):
        gm = g[g["B"] == 1]
        rows.append({
            "attr_name": name,
            "n": len(g),
            "raw_agreement": round((g["A"] == g["B"]).mean(), 3),
            "n_truly_met": int((g["B"] == 1).sum()),
            "recall": round((gm["A"] == 1).mean(), 3) if len(gm) else float("nan"),
        })
    report = pd.DataFrame(rows).sort_values("recall")
    report.to_csv(os.path.join(out, "validation_report.csv"), index=False)
    print("Per-attribute report written to validation_report.csv")


if __name__ == "__main__":
    run()
