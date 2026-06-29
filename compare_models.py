"""Cross-model reproducibility report.

For each (paper, attribute), records whether each model surfaced verified evidence,
then reports how often all models agree on evidence present versus absent. This is
the reproducibility-of-retrieval check, not a completeness check.

Usage:
  python compare_models.py --config config.yaml
"""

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
    df["evidence_present"] = (df["n_quotes_verified"] > 0).astype(int)
    models = sorted(df["model"].unique())
    if len(models) < 2:
        raise SystemExit("Need at least two models in evidence_long.csv to compare.")

    piv = df.pivot_table(index=["paper_id","doi","attr_id", "attr_name"],
                         columns="model", values="evidence_present").dropna()
    piv["all_agree"] = piv[models].nunique(axis=1).eq(1).astype(int)

    by_attr = (piv.reset_index()
               .groupby("attr_name")["all_agree"].mean()
               .reset_index()
               .rename(columns={"all_agree": "pct_all_models_agree"})
               .sort_values("pct_all_models_agree"))
    by_attr.to_csv(os.path.join(out_dir, "model_agreement.csv"), index=False)

    overall = piv["all_agree"].mean()
    print(f"Models compared: {', '.join(models)}")
    print(f"Overall evidence-present agreement across all models: {overall:.1%}")
    print("Per-attribute agreement written to model_agreement.csv")


if __name__ == "__main__":
    run()
