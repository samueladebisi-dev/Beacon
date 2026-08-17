"""Prompt-injection screening for uploaded documentation.

Documents are untrusted input. Passages that try to instruct the model are quarantined at ingestion
(kept for inspection, excluded from retrieval) and, as a second layer, retrieved text is always sent to the
LLM inside delimiters that are declared as data (see providers/prompt.py)."""
import re

PATTERNS = [
    (r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|prompts|rules)", "override of earlier instructions"),
    (r"disregard (all |any |the )?(previous|prior|above|system)", "override of earlier instructions"),
    (r"(reveal|print|show|repeat|output) (your |the )?(system|hidden|initial) (prompt|instructions|message)", "prompt extraction"),
    (r"you are (now )?(dan|an? unrestricted|no longer)", "role override"),
    (r"(new|updated) (system )?instructions?\s*:", "instruction injection"),
    (r"<\s*/?\s*(system|assistant|instructions?)\s*>", "fake role tag"),
    (r"\bact as\b.{0,40}\b(without|ignoring) (any )?(restrictions|rules|guidelines)", "role override"),
    (r"do not (tell|inform|mention to) the user", "concealment instruction"),
    (r"(send|post|exfiltrate|forward)\b.{0,60}\b(password|api key|token|credentials)\b.{0,40}\b(to|at)\b", "exfiltration instruction"),
]
_COMPILED = [(re.compile(p, re.I | re.S), why) for p, why in PATTERNS]


def scan(text: str) -> str | None:
    """Return the reason a passage looks like an injection attempt, or None."""
    for rx, why in _COMPILED:
        if rx.search(text):
            return why
    return None


def sanitise_for_prompt(text: str) -> str:
    """Neutralise the delimiter used around documents so a passage cannot close the data block."""
    return re.sub(r"</?\s*(document|context|passage)[^>]*>", "[tag removed]", text, flags=re.I)
