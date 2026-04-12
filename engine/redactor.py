"""Regex-based PHI masking (deterministic, audit-friendly)."""

import hashlib
import re
from dataclasses import dataclass, field


@dataclass
class PHIEntity:
    entity_type: str
    original_length: int
    replacement: str
    start: int
    end: int
    sha256_hash: str = field(default="")

    def __post_init__(self):
        if not self.sha256_hash:
            self.sha256_hash = "redacted"


# most specific first so SSN wins over phone-ish digit runs
PHI_PATTERNS = [
    (r"\b\d{3}-\d{2}-\d{4}\b", "SSN", "[SSN_REDACTED]"),
    (
        r"\b(?:SSN|Social|Social Security)(?:\s+(?:number|num|#))?\s+(?:ends?\s+in\s+|ending\s+in\s+)?\d{4}\b",
        "SSN_PARTIAL",
        "[SSN_REDACTED]",
    ),
    (r"\b[A-Z0-9]{1,2}\d{4}-\d{3}-\d{2}\b", "MEMBER_ID", "[MEMBER_ID_REDACTED]"),
    (r"\bPA-\d{4}-\d{4,6}\b", "AUTH_NUMBER", "[AUTH_REDACTED]"),
    (r"\bNPI\s*:?\s*\d{10}\b", "NPI", "[NPI_REDACTED]"),
    (r"\b\d{3}-\d{3}-\d{4}\b", "PHONE", "[PHONE_REDACTED]"),
    (r"\b\d{3}\.\d{3}\.\d{4}\b", "PHONE", "[PHONE_REDACTED]"),
    (r"\b\(\d{3}\)\s*\d{3}-\d{4}\b", "PHONE", "[PHONE_REDACTED]"),
    (
        r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?:st|nd|rd|th)?,?\s*\d{4}\b",
        "DOB",
        "[DOB_REDACTED]",
    ),
    (r"\b\d{1,2}/\d{1,2}/\d{4}\b", "DOB", "[DOB_REDACTED]"),
    (
        r"\b\d{1,5}\s+[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*\s*(?:Street|St|Avenue|Ave|Boulevard|Blvd|Drive|Dr|Lane|Ln|Road|Rd|Court|Ct|Way|Circle|Cir)\b",
        "ADDRESS",
        "[ADDRESS_REDACTED]",
    ),
]

_NAME_RE = re.compile(
    r"\b(?:Mr|Mrs|Ms|Miss|Dr|Doctor)\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b"
)


def _hash_phi(value):
    return hashlib.sha256(value.encode()).hexdigest()[:16]


# Production: layer Bedrock Guardrails on top for clinical entity coverage; regex stays as baseline.
class PHIDetector:

    def __init__(self):
        self._compiled = [
            (re.compile(pat, re.IGNORECASE), etype, repl)
            for pat, etype, repl in PHI_PATTERNS
        ]

    def scan_and_mask(self, text):
        """Return (masked_text, entities).  Positions are approximate after
        first replacement shifts offsets; sha256_hash is the authoritative link."""
        entities = []
        masked = text

        for rxp, entity_type, replacement in self._compiled:
            for match in rxp.finditer(masked):
                entities.append(
                    PHIEntity(
                        entity_type=entity_type,
                        original_length=len(match.group()),
                        replacement=replacement,
                        start=match.start(),
                        end=match.end(),
                        sha256_hash=_hash_phi(match.group()),
                    )
                )
            masked = rxp.sub(replacement, masked)

        for match in _NAME_RE.finditer(masked):
            if "[" in match.group() or "REDACTED" in match.group():
                continue
            entities.append(
                PHIEntity(
                    entity_type="NAME",
                    original_length=len(match.group()),
                    replacement="[NAME_REDACTED]",
                    start=match.start(),
                    end=match.end(),
                    sha256_hash=_hash_phi(match.group()),
                )
            )
        masked = _NAME_RE.sub("[NAME_REDACTED]", masked)

        return masked, entities
