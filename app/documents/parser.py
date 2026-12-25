

import re
from pathlib import Path
from dataclasses import dataclass, field
from typing import List

from app.documents.chunker import smart_chunk


@dataclass
class Section:
    index: int
    title: str
    page: int
    chunks: List[str] = field(default_factory=list)


# ── PDF ── pymupdf4llm converts to clean heading-aware markdown ────────────────

def parse_pdf(path: Path) -> List[Section]:
    import pymupdf4llm

    md_text: str = pymupdf4llm.to_markdown(str(path))
    return _parse_markdown_text(md_text)


# ── DOCX ── mammoth → clean markdown ──────────────────────────────────────────

def parse_docx(path: Path) -> List[Section]:
    import mammoth

    with open(path, "rb") as f:
        result = mammoth.convert_to_markdown(f)

    return _parse_markdown_text(result.value)


# ── PPTX ── slide-per-section, shape text aggregated ──────────────────────────

def parse_pptx(path: Path) -> List[Section]:
    from pptx import Presentation

    prs = Presentation(str(path))
    sections = []

    for idx, slide in enumerate(prs.slides):
        title = f"Slide {idx + 1}"
        body_parts = []

        for shape in slide.shapes:
            if not hasattr(shape, "text") or not shape.text.strip():
                continue
            # Title placeholder
            if shape.shape_type == 13 or (hasattr(shape, "placeholder_format") and
                    shape.placeholder_format and shape.placeholder_format.idx == 0):
                title = shape.text.strip() or title
            else:
                body_parts.append(shape.text.strip())

        content = "\n".join(body_parts)
        chunks = smart_chunk(content) if content.strip() else ["No content on this slide"]
        sections.append(Section(index=idx, title=title, page=idx + 1, chunks=chunks))

    return sections or [Section(index=0, title="Presentation", page=0, chunks=["No content extracted"])]


# ── XLSX ── pandas: one section per sheet ─────────────────────────────────────

def parse_xlsx(path: Path) -> List[Section]:
    import pandas as pd

    sections = []
    xl = pd.ExcelFile(str(path))

    for idx, sheet_name in enumerate(xl.sheet_names):
        df = xl.parse(sheet_name).fillna("")
        # Convert to a readable text table
        rows = ["\t".join(str(v) for v in row) for row in df.values if any(str(v).strip() for v in row)]
        header = "\t".join(str(c) for c in df.columns)
        content = header + "\n" + "\n".join(rows)
        chunks = smart_chunk(content) if content.strip() else ["Empty sheet"]
        sections.append(Section(index=idx, title=sheet_name, page=0, chunks=chunks))

    return sections or [Section(index=0, title="Spreadsheet", page=0, chunks=["No content extracted"])]


# ── MD ── mistune parses headings structurally ────────────────────────────────

def parse_md(path: Path) -> List[Section]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    return _parse_markdown_text(text)


# ── TXT ── paragraph-aware splitting ──────────────────────────────────────────

def parse_txt(path: Path) -> List[Section]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]

    if not paragraphs:
        return [Section(index=0, title="Document", page=0, chunks=smart_chunk(text))]

    sections = []
    for idx, para in enumerate(paragraphs):
        first_line = para.split("\n")[0][:80]
        chunks = smart_chunk(para)
        sections.append(Section(index=idx, title=first_line, page=0, chunks=chunks))

    return sections


# ── Shared markdown → sections helper ─────────────────────────────────────────

def _parse_markdown_text(md: str) -> List[Section]:
    """
    Split markdown on H1/H2/H3 headings. Everything between two headings
    becomes one section. Falls back to paragraph splitting if no headings found.
    """
    # Split on markdown headings (# / ## / ###)
    heading_pattern = re.compile(r'^(#{1,3})\s+(.+)$', re.MULTILINE)
    matches = list(heading_pattern.finditer(md))

    if not matches:
        # No headings — treat as a single section chunked by paragraph
        return [Section(index=0, title="Document", page=0, chunks=smart_chunk(md))]

    sections = []

    for i, match in enumerate(matches):
        title = match.group(2).strip()
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(md)
        body = md[start:end].strip()

        # Strip any nested heading markers that leaked through
        body = re.sub(r'^#{1,6}\s+', '', body, flags=re.MULTILINE)

        chunks = smart_chunk(body) if body else [f"Section: {title}"]
        sections.append(Section(index=i, title=title, page=0, chunks=chunks))

    return sections


# ── Dispatch table ─────────────────────────────────────────────────────────────

PARSERS = {
    "pdf": parse_pdf,
    "docx": parse_docx,
    "pptx": parse_pptx,
    "xlsx": parse_xlsx,
    "md": parse_md,
    "txt": parse_txt,
}


def parse_document(path: Path, ext: str) -> List[Section]:
    parser = PARSERS.get(ext.lower())
    if not parser:
        raise ValueError(f"Unsupported extension: {ext}")
    return parser(path)
