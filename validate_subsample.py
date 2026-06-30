"""Compare full-text validation scores with the pipeline's evidence-based scores.

Set A = pipeline scores from scoring_sheet.csv, scored from model evidence.
Set B = full-text scores from manual_extraction_sample.csv, scored blind from the PDF.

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

from rubric import RUBRIC


ATTR_IDS = [attr_id for attr_id, _principle, _name, _criterion in RUBRIC]


def cohen_kappa(a, b):
    n = len(a)
    if n == 0:
        return float("nan")
    po = (a == b).mean()
    pa1, pb1 = a.mean(), b.mean()
    pe = pa1 * pb1 + (1 - pa1) * (1 - pb1)
    return round((po - pe) / (1 - pe), 4) if pe < 1 else 1.0


def wide_scores_to_long(df, score_col_name):
    rows = []
    missing_score_cols = [f"score_{attr_id}" for attr_id in ATTR_IDS if f"score_{attr_id}" not in df.columns]
    if missing_score_cols:
        raise SystemExit(f"Missing score columns: {', '.join(missing_score_cols)}")

    for _, paper in df.iterrows():
        for attr_id in ATTR_IDS:
            score_col = f"score_{attr_id}"
            name_col = f"attr_name_{attr_id}"
            score = paper[score_col]
            rows.append({
                "paper_id": paper["paper_id"],
                "attr_id": attr_id,
                "attr_name": paper[name_col] if name_col in df.columns else "",
                score_col_name: score,
            })
    return pd.DataFrame(rows)


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--scoring-sheet", default="scoring_sheet.csv")
    ap.add_argument("--validation-sheet", default="manual_extraction_sample.csv")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.config))
    out = cfg["paths"]["out_dir"]

    A = wide_scores_to_long(pd.read_csv(os.path.join(out, args.scoring_sheet)), "A")
    B = wide_scores_to_long(pd.read_csv(os.path.join(out, args.validation_sheet)), "B")

    m = A.merge(B, on=["paper_id", "attr_id"], how="inner").dropna(subset=["A", "B"])
    if m.empty:
        raise SystemExit("No overlapping filled rows. Fill score_1 through score_18 in both sheets first.")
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
