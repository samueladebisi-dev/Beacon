"""Grounding checks: is each answer sentence supported by the retrieved context?

Lexical, cheap and deterministic: a sentence is supported when most of its content stems, and every number in it,
appear in the context. It catches invented facts and numbers; it cannot judge paraphrased reasoning, so the docs
describe it as a hallucination *indicator*, not a proof."""
import re

from .textutil import sentences, tokens

_NUM = re.compile(r"\$?\d[\d,.]*%?")
_CITE = re.compile(r"\s*\[\d+(?:,\s*\d+)*\]")


def strip_cites(text: str) -> str:
    return _CITE.sub("", text)


def sentence_support(sentence: str, context_tokens: set[str], context_numbers: set[str]) -> tuple[float, list[str]]:
    sent = strip_cites(sentence)
    toks = set(tokens(sent))
    cov = len(toks & context_tokens) / len(toks) if toks else 1.0
    bad_nums = [n.strip(".,") for n in _NUM.findall(sent) if n.strip(".,") not in context_numbers]
    return cov, bad_nums


def grounding(answer: str, passages: list[str], threshold: float = 0.7) -> dict:
    ctx = " ".join(passages)
    ctx_tokens, ctx_nums = set(tokens(ctx)), {n.strip(".,") for n in _NUM.findall(ctx)}
    sents = sentences(strip_cites(answer))
    if not sents:
        return {"faithfulness": 0.0, "unsupported": [], "invented_numbers": [], "sentences": 0}
    supported, unsupported, invented = 0, [], []
    for s in sents:
        cov, bad = sentence_support(s, ctx_tokens, ctx_nums)
        if cov >= threshold and not bad:
            supported += 1
        else:
            unsupported.append(s)
        invented += bad
    return {"faithfulness": round(supported / len(sents), 4), "unsupported": unsupported,
            "invented_numbers": sorted(set(invented)), "sentences": len(sents)}
