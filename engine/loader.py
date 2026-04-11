"""Load markdown policy docs and split them into retrievable chunks."""

import re
from pathlib import Path

import yaml

from config import CHUNK_OVERLAP, CHUNK_SIZE, DATA_DIR
from schema import DocumentCategory, DocumentChunk, PlanType, PolicyDocument

_HEADER_RE = re.compile(r"^(#{2,3}\s+.+)$", re.MULTILINE)
_REQUIRED_FRONTMATTER_FIELDS = (
    "doc_id",
    "title",
    "category",
    "plan_types",
    "effective_date",
)


def _parse_frontmatter(content):
    if not content.startswith("---"):
        return {}, content
    parts = content.split("---", 2)
    if len(parts) < 3:
        return {}, content
    try:
        metadata = yaml.safe_load(parts[1])
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML frontmatter: {exc}") from exc
    return metadata or {}, parts[2].strip()


def _validate_frontmatter(metadata: dict, source: str) -> None:
    missing = [field for field in _REQUIRED_FRONTMATTER_FIELDS if field not in metadata]
    if missing:
        raise ValueError(
            f"Missing required frontmatter fields in {source}: {', '.join(missing)}"
        )
    if not isinstance(metadata.get("plan_types"), list) or not metadata["plan_types"]:
        raise ValueError(
            f"Invalid frontmatter in {source}: plan_types must be a non-empty list"
        )


def _split_sections(body):
    """Return ``(header, body)`` pairs; prose before the first heading is Overview."""
    sections = []
    splits = _HEADER_RE.split(body)

    if splits[0].strip():
        sections.append(("Overview", splits[0].strip()))

    for i in range(1, len(splits), 2):
        header = splits[i].strip().lstrip("#").strip()
        content = splits[i + 1].strip() if i + 1 < len(splits) else ""
        if content:
            sections.append((header, content))

    return sections


def _chunk_section(section_text, max_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    if len(section_text) <= max_size:
        return [section_text]

    paragraphs = section_text.split("\n\n")
    chunks = []
    current = ""

    for para in paragraphs:
        if current and len(current) + len(para) + 2 > max_size:
            chunks.append(current.strip())
            if overlap > 0 and len(current) > overlap:
                current = current[-overlap:] + "\n\n" + para
            else:
                current = para
        else:
            current = current + "\n\n" + para if current else para

    if current.strip():
        chunks.append(current.strip())

    return chunks


def load_document(file_path: str) -> tuple[PolicyDocument, list[DocumentChunk]]:
    p = Path(file_path)
    try:
        metadata, body = _parse_frontmatter(p.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"Failed to parse frontmatter in {p.name}: {exc}") from exc
    _validate_frontmatter(metadata, p.name)

    try:
        doc = PolicyDocument(
            doc_id=metadata["doc_id"],
            title=metadata["title"],
            category=DocumentCategory(metadata["category"]),
            plan_types=[PlanType(pt) for pt in metadata["plan_types"]],
            effective_date=metadata["effective_date"],
            version=metadata.get("version", "1.0"),
            source_path=p.name,
        )
    except Exception as exc:
        raise ValueError(f"Invalid metadata values in {p.name}: {exc}") from exc

    chunks: list[DocumentChunk] = []
    chunk_idx = 0
    # This tracks chunk position within the extracted text, not a byte offset in the source file.
    char_offset = 0

    for hdr, text in _split_sections(body):
        for piece in _chunk_section(text):
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{doc.doc_id}_chunk_{chunk_idx}",
                    doc_id=doc.doc_id,
                    title=doc.title,
                    section_header=hdr,
                    text=piece,
                    category=doc.category,
                    plan_types=doc.plan_types,
                    chunk_index=chunk_idx,
                    char_offset=char_offset,
                )
            )
            chunk_idx += 1
            char_offset += len(piece)

    return doc, chunks


def load_all_documents(data_dir=DATA_DIR):
    all_docs = []
    all_chunks = []

    for md in sorted(Path(data_dir).iterdir()):
        if md.suffix != ".md":
            continue
        doc, chunks = load_document(str(md))
        all_docs.append(doc)
        all_chunks.extend(chunks)

    return all_docs, all_chunks
