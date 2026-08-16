"""Text extraction for PDF, DOCX, TXT and Markdown with content (magic-byte) validation."""
import io
import re
import zipfile


class ExtractionError(ValueError):
    pass


def sniff(filename: str, data: bytes) -> str:
    """Return the file kind, checking that the bytes match the extension. Raises ExtractionError."""
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise ExtractionError("File is not a valid PDF (missing %PDF header)")
        return "pdf"
    if ext == ".docx":
        if not data.startswith(b"PK") or not zipfile.is_zipfile(io.BytesIO(data)):
            raise ExtractionError("File is not a valid DOCX (not a zip container)")
        return "docx"
    if ext in (".txt", ".md"):
        if b"\x00" in data[:4096]:
            raise ExtractionError("File looks binary, not text")
        return "md" if ext == ".md" else "txt"
    raise ExtractionError(f"Unsupported file type {ext or '(none)'}")


def extract_text(kind: str, data: bytes) -> tuple[str, dict]:
    """Return (markdown-ish text, metadata). Raises ExtractionError on unreadable files."""
    meta: dict = {"kind": kind}
    if kind in ("txt", "md"):
        text = data.decode("utf-8", errors="replace")
        text, front = split_front_matter(text)
        meta.update(front)
        return text, meta
    if kind == "pdf":
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError
        try:
            reader = PdfReader(io.BytesIO(data))
            pages = [(p.extract_text() or "") for p in reader.pages]
        except (PyPdfError, Exception) as e:  # noqa: BLE001 - pypdf raises many types on corrupt files
            raise ExtractionError(f"Could not read PDF: {e}") from e
        meta["pages"] = len(pages)
        info = getattr(reader, "metadata", None)
        if info and info.title:
            meta["title"] = str(info.title)
        return "\n\n".join(pages), meta
    if kind == "docx":
        from docx import Document as Docx
        try:
            doc = Docx(io.BytesIO(data))
        except Exception as e:  # noqa: BLE001
            raise ExtractionError(f"Could not read DOCX: {e}") from e
        lines = []
        for p in doc.paragraphs:
            style = (p.style.name or "").lower() if p.style is not None else ""
            m = re.match(r"heading (\d)", style)
            if m and p.text.strip():
                lines.append("#" * int(m.group(1)) + " " + p.text.strip())
            elif p.text.strip():
                lines.append(p.text.strip())
        for t in doc.tables:
            for row in t.rows:
                lines.append("| " + " | ".join(c.text.strip() for c in row.cells) + " |")
        if doc.core_properties.title:
            meta["title"] = doc.core_properties.title
        return "\n\n".join(lines), meta
    raise ExtractionError(f"Unsupported kind {kind}")


def split_front_matter(text: str) -> tuple[str, dict]:
    """Parse a leading `---` key: value block (title, category, version)."""
    m = re.match(r"\A---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        return text, {}
    front = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            front[k.strip().lower()] = v.strip()
    return text[m.end():], front
