# FUTURE-AI LRS evidence extraction

Reproducible evidence retrieval for the FUTURE-AI-aligned meta-analysis in *AI for medical image analysis in low-resource settings*. This repository extracts, from locally stored PDFs, the verbatim passages that bear on each of 18 rubric attributes, so that scoring can be done by Authors and audited by reviewers.

## What this does and does not do

This code **retrieves evidence**. It does not assign final scores. For every paper and every attribute it returns the verbatim passage that a human would use to judge the attribute, together with the file and page on which that passage appears. Authors then read the evidence and assign the score; two annotators score independently and a third resolves disagreements.

## Files and PDFs

`data/papers.csv` is the manifest with columns `paper_id, doi, first_author_year, title`. PDFs live in `data/papers/`, named by the DOI with "/" replaced by "_". A paper is resolved one of two ways:

- single file: `data/papers/10.1016_j.example.2024.123.pdf`
- folder of files: `data/papers/10.1016_j.example.2024.123/` containing the main PDF and any supplementary PDFs

If a paper has supplementary material, put the supplement PDF in the folder alongside the main PDF. The pipeline reads every PDF in the folder and concatenates the text, so supplementary evidence is searched too, and each verified quote is located by its own file and page (for example `..._suppl.pdf:p2`). You do not need to merge or compress anything: the model reads extracted text, not the PDF bytes, so file size does not affect what fits in context, and image compression does not change the text layer.

## How a reviewer audits a record

1. Open `outputs/evidence_long.csv`.
2. Pick any row. It names the paper, the attribute, the model, the verbatim quote, and the location as `<file>:p<n>`.
3. Open that file at that page and search for the quoted text.

The location is computed by this code, by matching the quote against the PDF text, not reported by the model. Any quote that does not appear is discarded before it reaches the CSV. `outputs/verification_report.csv` reports, per model, the share of returned quotes that verified.

## Reproducibility across models

The same prompt runs through Claude Sonnet and the open models Qwen3 and Gemma 3 via Ollama. `compare_models.py` reports how often the models agree that verified evidence exists for each attribute. Agreement shows the extraction does not depend on a single proprietary model. It checks reproducibility of retrieval, not completeness: if all models miss the same passage, agreement is still high. Completeness is checked by the validation subsample below.

To compare final human scores across models, build a scoring sheet from each model with `build_scoring_sheet.py --model <name>` and have an annotator score each. If the scores agree regardless of the source model, the closed-versus-open distinction does not affect the result.

## Full-text validation subsample

This checks the one thing the pipeline cannot check on itself: whether retrieval missed evidence that exists. An annotator scores a random subsample from the full PDF, blind to the model evidence, and the scores are compared with the pipeline's.

```bash
python make_validation_sample.py --config config.yaml --n 30 --seed 42 --stratum modality
# annotator fills score_fulltext (0/1) in outputs/validation_blank.csv from the full PDFs
python validate_subsample.py --config config.yaml
```

`validate_subsample.py` reports raw agreement, Cohen's kappa, and recall (of attributes truly met per the full text, the fraction the pipeline also marked met). `--stratum modality` uses an optional `modality` column in `data/papers.csv`; without it the sample is uniform.

## Layout

```
rubric.py                 18 attributes and their criteria (single source of truth)
prompt.py                 builds the retrieval prompt from the rubric
pdf_utils.py              DOI resolution, text extraction, quote verification
models.py                 Anthropic (cached) and Ollama dispatch with retry/backoff
extract.py                main: PDFs x models -> verified evidence -> CSVs (resumable)
build_scoring_sheet.py    human scoring sheet from a chosen model's evidence
compare_models.py         cross-model agreement report
make_validation_sample.py draw a subsample and write a blank full-text sheet
validate_subsample.py     compare full-text scores with pipeline scores
smoke_test.py             run the first N papers and report load health
config.example.yaml       copy to config.yaml and edit
data/papers.csv           paper_id, doi, first_author_year, title
data/papers/              PDFs named by sanitized DOI (gitignored)
outputs/                  evidence_long.csv, scoring_sheet.csv, reports
```

## Setup

```bash
pip install -r requirements.txt
cp config.example.yaml config.yaml          # then edit paths and model strings
export ANTHROPIC_API_KEY=sk-...
ollama pull qwen3:14b && ollama pull gemma3:12b
```

Confirm the current Sonnet model string at https://docs.claude.com and set it in `config.yaml`.

## Run

```bash
python smoke_test.py --config config.yaml --n 3          # check loading before the full run
python extract.py --config config.yaml                   # all models, all papers (resumable)
python extract.py --config config.yaml --assemble-only   # rebuild CSVs from existing JSONs
python build_scoring_sheet.py --config config.yaml       # human scoring sheet (primary model)
python compare_models.py --config config.yaml            # cross-model agreement
```

Extraction is resumable: each (paper, model) writes its own JSON under `outputs/raw/`, and a re-run skips any that already exist, so an interrupted run continues where it stopped. Use `--overwrite` to redo, and `--limit N` to process the first N papers.

## Notes and limits

- The Sonnet call caches the system prompt across papers, which lowers cost and latency on a long run. Both backends run at temperature 0, and rate-limit or transient errors are retried with exponential backoff.
- The model reads extracted text, not the PDF file, so large PDFs do not cause the upload or rate errors seen when a PDF is sent to the API directly. Compression is unnecessary; if you compress for disk reasons, image compression leaves the text layer intact.
- Quotes are kept short by instruction (the shortest passage that supports the criterion).
- Verification is per page; a quote that spans a page break may fail to verify and is dropped rather than mis-attributed.
- Scanned PDFs without a text layer are skipped with `skip-notext`; they need OCR first.
- PDFs are not redistributed here for copyright reasons. The shared artefacts are the short verbatim excerpts, their locations, and the code.