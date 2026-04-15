import os

import pytest

from config import DATA_DIR
from engine.loader import (
    _chunk_section,
    _parse_frontmatter,
    _split_sections,
    load_all_documents,
    load_document,
)
from schema import DocumentCategory, PlanType


def test_extracts_yaml_and_body():
    content = "---\ndoc_id: POL-001\ntitle: Test\n---\n# Body here"
    metadata, body = _parse_frontmatter(content)
    assert metadata["doc_id"] == "POL-001"
    assert "Body here" in body


def test_no_frontmatter_returns_full_content():
    content = "# Just a markdown file"
    metadata, body = _parse_frontmatter(content)
    assert metadata == {}
    assert body == content


def test_splits_on_h2_headers():
    body = "Intro text\n## Section One\nContent one\n## Section Two\nContent two"
    sections = _split_sections(body)
    assert len(sections) == 3
    assert sections[0][0] == "Overview"
    assert sections[1][0] == "Section One"
    assert sections[2][0] == "Section Two"


def test_handles_h3_headers():
    body = "## Main\nSome text\n### Sub Section\nSub content"
    sections = _split_sections(body)
    assert any(s[0] == "Sub Section" for s in sections)


def test_short_section_stays_intact():
    text = "This is a short section."
    chunks = _chunk_section(text, max_size=1000)
    assert chunks == [text]


def test_long_section_splits_at_paragraphs():
    paragraphs = ["Paragraph " + str(i) + ". " * 50 for i in range(10)]
    text = "\n\n".join(paragraphs)
    chunks = _chunk_section(text, max_size=300, overlap=50)
    assert len(chunks) > 1
    for chunk in chunks:
        assert len(chunk) < 600


def test_overlap_preserves_context():
    text = "{}\n\n{}\n\n{}".format("A" * 200, "B" * 200, "C" * 200)
    chunks = _chunk_section(text, max_size=300, overlap=100)
    if len(chunks) > 1:
        assert len(chunks[1]) > 200


def test_loads_real_document():
    path = os.path.join(DATA_DIR, "medicare_benefits_summary.md")
    doc, chunks = load_document(path)
    assert doc.doc_id == "POL-001"
    assert doc.title == "Medicare Benefits Summary"
    assert doc.category == DocumentCategory.benefits
    assert PlanType.medicare_advantage in doc.plan_types
    assert len(chunks) > 0
    for chunk in chunks:
        assert chunk.doc_id == "POL-001"
        assert chunk.section_header
        assert chunk.text


def test_chunk_indices_are_sequential():
    path = os.path.join(DATA_DIR, "prior_authorization_policy.md")
    _, chunks = load_document(path)
    indices = [c.chunk_index for c in chunks]
    assert indices == list(range(len(chunks)))


def test_loads_all_five_documents():
    docs, chunks = load_all_documents(DATA_DIR)
    assert len(docs) == 5
    assert len(chunks) > 20
    doc_ids = {d.doc_id for d in docs}
    assert doc_ids == {"POL-001", "POL-002", "POL-003", "POL-004", "POL-005"}


def test_missing_required_frontmatter_field_raises(tmp_path):
    bad_doc = tmp_path / "bad.md"
    bad_doc.write_text(
        (
            "---\n"
            "doc_id: POL-999\n"
            "category: benefits\n"
            "plan_types: [medicare_advantage]\n"
            "effective_date: 2025-01-01\n"
            "---\n"
            "## Section\nBody"
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Missing required frontmatter fields"):
        load_document(str(bad_doc))


def test_invalid_yaml_frontmatter_raises(tmp_path):
    bad_doc = tmp_path / "bad_yaml.md"
    bad_doc.write_text(
        (
            "---\n"
            "doc_id: POL-999\n"
            "title: Bad YAML\n"
            "category: [\n"
            "plan_types: [medicare_advantage]\n"
            "effective_date: 2025-01-01\n"
            "---\n"
            "## Section\nBody"
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Failed to parse frontmatter"):
        load_document(str(bad_doc))
