"""Default generator: extractive, fully local and deterministic.

It selects the sentences of the retrieved passages that best answer the question and quotes them with citation
numbers. It cannot add words that are not in the documentation, so it cannot invent a fact; the cost is that its
phrasing is the documentation's, not a conversational rewrite. An LLM provider can be configured for rewriting
(providers/anthropic_provider.py, openai_provider.py)."""
from __future__ import annotations

import re
from collections.abc import Iterator

from ..services.textutil import normalise, sentences, stem, tokens
from .base import GenPassage, Generated, Provider

_MD = re.compile(r"(\*\*|__|`)")


def _plain(s: str) -> str:
    s = _MD.sub("", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return re.sub(r"\s+", " ", s).strip(" -*•")


def passage_sentences(text: str) -> list[str]:
    """Sentences, list items and table rows (a row becomes 'Plan Pro: Price ...: $12; ...')."""
    out: list[str] = []
    lines = text.split("\n")
    header: list[str] = []
    prose: list[str] = []

    def flush():
        if prose:
            out.extend(sentences(" ".join(prose)))
            prose.clear()

    for ln in lines:
        s = ln.strip()
        if s.startswith("|"):
            flush()
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(re.fullmatch(r"-+", c) for c in cells if c):
                continue
            if not header:
                header = cells
            else:
                out.append("; ".join(f"{h}: {c}" if h else c for h, c in zip(header, cells)) + ".")
        elif re.match(r"[-*] |\d+\. ", s):
            flush()
            out.append(re.sub(r"^([-*]|\d+\.)\s+", "", s))
        elif s:
            header = []
            prose.append(s)
    flush()
    return [_plain(x) for x in out if _plain(x)]


NUMERIC_Q = re.compile(r"\bhow (long|many|much|often|soon|big)\b|\bwhen\b|\b(cost|price|limit|maximum|minimum|max|min|size|days|hours|period|duration|deadline|window)\b", re.I)


# Help-centre vocabulary: a customer's word and the word an article tends to use for the same thing. General to the
# domain (not per question); applied only when scoring sentences, at reduced weight.
RELATED = {
    "last": ["valid", "expire", "expiry", "period"], "long": ["valid", "expire", "period"],
    "cheaper": ["downgrade", "lower"], "downgrade": ["effect", "period"], "kick": ["effect"],
    "misplaced": ["lost", "lose"], "lost": ["backup", "recover"], "phone": ["device", "authenticator"],
    "geographically": ["region", "located", "stored", "default"], "where": ["region", "located", "stored"],
    "money": ["refund", "payment"], "back": ["refund"], "joined": ["first", "new"],
    "failed": ["retry", "declined", "fail"], "fix": ["retry", "update", "replace"],
    "save": ["backup", "download", "store"], "turn": ["enable", "settings"], "on": [], "host": ["subprocessor", "hosting"],
}
RELATED = {stem(k): [stem(x) for x in v] for k, v in RELATED.items()}
RELATED_WEIGHT = 1.0


class ExtractiveProvider(Provider):
    name = "extractive"

    def __init__(self, max_sentences: int = 4):
        self.max_sentences = max_sentences
        # injected by the assistant: rarity weights (RetrievalEngine.term_weight) and the embedder's embed()
        self.weight = lambda term: 1.0
        self.embed = None

    def _select(self, question: str, passages: list[GenPassage]) -> list[tuple[int, str]]:
        q = set(tokens(question))
        if re.search(r"\bhow long\b", question, re.I):  # "long" and "last" ask for a duration; they are not content words
            q -= {stem("long"), stem("last")}
            q |= {stem("valid")}
        rel = {r for t in q for r in RELATED.get(t, [])} - q
        wq = (sum(self.weight(t) for t in q) + RELATED_WEIGHT * sum(self.weight(t) for t in rel)) or 1.0
        numeric = bool(NUMERIC_Q.search(question))
        rows = []
        for p in passages:
            for pos, s in enumerate(passage_sentences(p.text)):
                st = set(tokens(s))
                if st:
                    rows.append((p, pos, s, st))
        if not rows:
            return []
        sem = [0.0] * len(rows)
        if self.embed is not None:
            vecs = self.embed([question] + [r[2] for r in rows])
            sem = [max(0.0, float(vecs[0] @ v)) for v in vecs[1:]]
        cands = []
        for (p, pos, s, st), sm in zip(rows, sem):
            common = q & st
            wcov = (sum(self.weight(t) for t in common) + RELATED_WEIGHT * sum(self.weight(t) for t in rel & st)) / wq
            num = 1.0 if numeric and re.search(r"\d", s) else 0.0
            score = 0.45 * wcov + 0.25 * sm + 0.12 * num + 0.18 * p.score
            cands.append((score, p.n, pos, s, common))
        cands.sort(key=lambda c: c[0], reverse=True)
        chosen = [cands[0]]
        covered = set(cands[0][4])
        for c in cands[1:]:
            if len(chosen) >= self.max_sentences:
                break
            new = c[4] - covered
            if c[0] >= 0.5 * cands[0][0] and new and normalise(c[3]) not in {normalise(x[3]) for x in chosen}:
                chosen.append(c)
                covered |= c[4]
        chosen.sort(key=lambda c: (c[1], c[2]))
        return [(c[1], c[3]) for c in chosen]

    def generate(self, question, passages, history) -> Generated:
        picked = self._select(question, passages)
        if not picked:
            return Generated("", self.name, [], refused=True)
        text = " ".join(f"{s.rstrip()}{'' if s.rstrip()[-1:] in '.!?' else '.'} [{n}]" for n, s in picked)
        return Generated(text, self.name, sorted({n for n, _ in picked}))

    def stream(self, question, passages, history) -> Iterator[str]:
        for n, s in self._select(question, passages):
            yield f"{s.rstrip()}{'' if s.rstrip()[-1:] in '.!?' else '.'} [{n}] "
