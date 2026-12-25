
from langchain_text_splitters import RecursiveCharacterTextSplitter

# ── Smart chunking constants ───────────────────────────────────────────────────
# BAAI/bge-small-en-v1.5 max sequence = 512 tokens ≈ 1800 chars at ~3.5 chars/token
# We target ~400 tokens per chunk (1400 chars) to leave headroom for the model.
# Overlap at ~15% of chunk size keeps context continuity without redundancy.

CHUNK_SIZE = 1400       # characters (~400 tokens)
CHUNK_OVERLAP = 200     # characters (~57 tokens, ~14% overlap)

_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=[
        "\n## ", "\n### ", "\n#### ",   # markdown headings first
        "\n\n",                          # paragraph break
        "\n",                            # line break
        ". ", "! ", "? ",               # sentence boundary
        ", ",                            # clause boundary
        " ",                             # word boundary — last resort
        "",
    ],
    length_function=len,
    is_separator_regex=False,
)


def smart_chunk(text: str) -> list[str]:
    """Split text into semantically-aware overlapping chunks."""
    if not text or not text.strip():
        return []
    chunks = _splitter.split_text(text.strip())
    # Filter noise — drop chunks that are pure whitespace or too short to matter
    return [c.strip() for c in chunks if len(c.strip()) > 50]
