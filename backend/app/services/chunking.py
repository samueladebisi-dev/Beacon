"""Structure-aware chunking.

Why not fixed windows: help articles are short, heading-structured and fact-dense (a limit, a price, a deadline).
A fixed window cuts "valid for 60 minutes" away from the sentence about the reset link. So:
 1. split on Markdown headings, keeping the heading path as the chunk's `section`;
 2. inside a section keep paragraphs, list items and tables whole;
 3. pack consecutive blocks up to `target` words; a block longer than 1.5x target is split on sentences, with
    one sentence of overlap so a fact on a boundary is retrievable from both sides.
Every chunk is prefixed (in the embedding/BM25 text, not the stored text) with the article title and section."""
import re
from dataclasses import dataclass

from .textutil import sentences


@dataclass
class ChunkDraft:
    section: str
    text: str
    start: int
    end: int

    @property
    def words(self) -> int:
        return len(self.text.split())


def _blocks(body: str) -> list[tuple[str, str, int]]:
    """(section, block text, char offset) for each paragraph-like block."""
    out = []
    path: list[str] = []
    pos = 0
    for raw in re.split(r"(\n{2,})", body):
        if raw.strip() == "" or re.fullmatch(r"\n+", raw):
            pos += len(raw)
            continue
        block = raw.strip("\n")
        lines = block.split("\n")
        # headings can sit directly above their first paragraph
        while lines and re.match(r"#{1,6}\s", lines[0]):
            m = re.match(r"(#{1,6})\s+(.*)", lines[0])
            level = len(m.group(1))
            path = path[: level - 1] + [m.group(2).strip()]
            lines = lines[1:]
        if lines:
            out.append((" > ".join(path), "\n".join(lines).strip(), pos))
        pos += len(raw)
    return out


def chunk_markdown(body: str, target: int = 110) -> list[ChunkDraft]:
    drafts: list[ChunkDraft] = []
    cur: list[tuple[str, int]] = []
    cur_section = ""
    cur_words = 0

    def flush():
        nonlocal cur, cur_words
        if cur:
            text = "\n\n".join(t for t, _ in cur)
            drafts.append(ChunkDraft(cur_section, text, cur[0][1], cur[0][1] + len(text)))
        cur, cur_words = [], 0

    for section, block, pos in _blocks(body):
        w = len(block.split())
        if section != cur_section:
            flush()
            cur_section = section
        if w > target * 1.5 and "|" not in block[:2]:
            flush()
            sents = sentences(block)
            group: list[str] = []
            gw = 0
            for s in sents:
                sw = len(s.split())
                if group and gw + sw > target:
                    drafts.append(ChunkDraft(section, " ".join(group), pos, pos + len(" ".join(group))))
                    group, gw = [group[-1]], len(group[-1].split())  # one-sentence overlap
                group.append(s)
                gw += sw
            if group:
                drafts.append(ChunkDraft(section, " ".join(group), pos, pos + len(" ".join(group))))
            continue
        if cur and cur_words + w > target:
            flush()
            cur_section = section
        cur.append((block, pos))
        cur_words += w
    flush()
    return [d for d in drafts if d.text.strip()]


def index_text(title: str, d: ChunkDraft) -> str:
    """Metadata-aware text used for BM25 and embeddings."""
    return f"{title}. {d.section.replace(' > ', '. ')}. {d.text}"
