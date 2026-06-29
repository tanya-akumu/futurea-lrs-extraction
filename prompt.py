"""Builds the retrieval prompt from the rubric. The model returns evidence only.

The page location is NOT requested from the model; it is computed by the harness
by matching each verified quote back to the PDF, so it cannot be fabricated.
"""

import hashlib
from rubric import RUBRIC

SYSTEM_TEMPLATE = """You are an evidence-retrieval assistant for a systematic review. \
You are given text from one research paper, which may be the whole paper or a portion of it, \
and a list of 18 attributes. For each attribute, find the passage in the given text that a human \
reviewer would use to decide whether the attribute is met. You do not decide the final score; humans do.

Rules:
1. Quotes must be copied verbatim from the given text. Do not paraphrase, summarise, translate, or correct text inside a quote.
2. Return the shortest passage that supports the criterion, usually a single sentence. If two short separated passages are needed, return each as its own string.
3. If the given text contains no evidence for an attribute, set "evidence" to ["NOT FOUND"] and "model_score" to 0. Do not guess and do not use outside knowledge.
4. "model_score" is a provisional 0 or 1 based only on the quoted text. It is reviewed by humans and is not the final score.
5. Treat evidence that is not present in the text as not met.
6. Return one JSON object and nothing else. No text before or after it.

Attributes (number. name (principle) -- met when: criterion):
{attributes}

Output exactly this JSON structure (all 18 keys present):
{{"paper_id":"<id>","doi":"<doi>","attributes":{{"1":{{"evidence":["..."],"model_score":0}},"2":{{"evidence":["..."],"model_score":0}},"...":{{}},"18":{{"evidence":["..."],"model_score":0}}}}}}
"""


def attributes_block():
    return "\n".join(f"{i}. {name} ({prin}) -- met when: {crit}" for i, prin, name, crit in RUBRIC)


def build_system():
    return SYSTEM_TEMPLATE.format(attributes=attributes_block())


def build_user(paper_id, doi, chunk_text):
    return (
        f"PAPER_ID: {paper_id}\n"
        f"DOI: {doi}\n\n"
        "PAPER TEXT (may be a portion of the paper):\n"
        '"""\n' + chunk_text + '\n"""\n\n'
        "Return the JSON object now."
    )


def prompt_hash():
    return hashlib.sha256(build_system().encode("utf-8")).hexdigest()[:12]
