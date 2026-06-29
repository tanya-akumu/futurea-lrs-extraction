"""PDF resolution, text extraction, normalization, and quote verification.

PDFs are resolved by DOI, matching the project convention: the "/" in a DOI is
replaced by "_". A paper is either a single file  data/papers/<doi>.pdf  or a
folder  data/papers/<doi>/  containing the main PDF plus any supplementary PDFs,
all of which are read and concatenated.

verify_quote returns (verified, locations) where each location is "<filename>:p<n>",
so a reviewer can open the right file at the right page. The page is computed here
by matching the quote against the text, not taken from the model.
"""

import os
import re
import glob
import unicodedata
import fitz  # PyMuPDF


def sanitize_doi(doi):
    return str(doi).strip().replace("/", "_")


def resolve_pdfs(pdf_dir, doi):
    """Return PDF paths for a DOI: a single file, or all PDFs in a per-DOI folder."""
    stem = sanitize_doi(doi)
    single = os.path.join(pdf_dir, f"{stem}.pdf")
    folder = os.path.join(pdf_dir, stem)
    if os.path.isfile(single):
        return [single]
    if os.path.isdir(folder):
        return sorted(glob.glob(os.path.join(folder, "*.pdf")))
    return []


def normalize(s):
    s = unicodedata.normalize("NFKC", s)
    for a, b in [("\u2018", "'"), ("\u2019", "'"), ("\u201c", '"'), ("\u201d", '"'),
                 ("\u2013", "-"), ("\u2014", "-"), ("\u2212", "-"), ("\u00a0", " ")]:
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip().lower()


def _alnum(s):
    return re.sub(r"[^a-z0-9]", "", s)


def extract_units(pdf_paths):
    """Per-page units across all PDFs for a paper: {file, page, text, norm, alnum}."""
    units = []
    for path in pdf_paths:
        name = os.path.basename(path)
        doc = fitz.open(path)
        for i in range(len(doc)):
            text = doc[i].get_text("text")
            nrm = normalize(text)
            units.append({"file": name, "page": i + 1, "text": text,
                          "norm": nrm, "alnum": _alnum(nrm)})
        doc.close()
    return units


def verify_quote(quote, units, min_len=12):
    """Check a quote against units; return (verified, ['<file>:p<n>', ...])."""
    q = normalize(quote)
    if len(q) < min_len:
        return False, []
    locs = [f'{u["file"]}:p{u["page"]}' for u in units if q in u["norm"]]
    if locs:
        return True, locs
    qa = _alnum(q)
    if qa:
        locs = [f'{u["file"]}:p{u["page"]}' for u in units if qa in u["alnum"]]
    return (len(locs) > 0), locs


def chunk_units(units, max_chars, overlap_chars=600):
    """Concatenate units with [[file=.. page=..]] markers and split to fit a budget."""
    full = ""
    for u in units:
        full += f'\n[[file={u["file"]} page={u["page"]}]]\n{u["text"]}'
    if len(full) <= max_chars:
        return [full]
    chunks, start = [], 0
    while start < len(full):
        end = min(start + max_chars, len(full))
        chunks.append(full[start:end])
        if end == len(full):
            break
        start = max(end - overlap_chars, start + 1)
    return chunks