"""Tokenisation shared by BM25, reranking and the evaluation metrics."""
import re

STOP = frozenset("""a an and are as at be but by can could do does for from has have how i if in into is it its me my of on or
our so than that the their them then there these they this to was we were what when where which who whom why will with would
you your am did should shall may might""".split())
_WORD = re.compile(r"[a-z0-9$@][a-z0-9$@._'-]*[a-z0-9]|[a-z0-9]")


def stem(w: str) -> str:
    """A light suffix stripper (no external data needed); good enough to match refund/refunds/refunded."""
    for suf, rep in (("ies", "y"), ("ied", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            if suf == "s" and w.endswith("ss"):
                continue
            return w[: -len(suf)] + rep
    return w


def tokens(text: str, drop_stop: bool = True) -> list[str]:
    out = []
    for w in _WORD.findall(text.lower().replace("’", "'")):
        w = w.strip("._'-")
        if not w or (drop_stop and w in STOP):
            continue
        out.append(stem(w))
    return out


def sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text.strip())
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9*$(\[`])", text)
    return [p.strip() for p in parts if p.strip()]


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()
