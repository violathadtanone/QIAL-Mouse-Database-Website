from __future__ import annotations

import re
import math
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from backend.app.retrieval.schema_catalog import table_catalog


@dataclass(frozen=True)
class Document:
    document_id: str
    title: str
    text: str
    kind: str


@lru_cache(maxsize=1)
def document_corpus() -> tuple[Document, ...]:
    documents = [
        Document(
            "qial-terminology-v1",
            "QIAL-DB terminology and relationships",
            "QIAL-DB records animals, study memberships, images, behavioral observations, "
            "anatomical measurements, gene identifiers and differential gene-expression "
            "comparisons. AnimalStudiesJoin records animal membership in a study. Image.study_id "
            "is a separate direct imaging-study assignment and must not be assumed identical. "
            "APOE44, APOE44HN and E4HN are distinct recorded genotype categories. For a broad "
            "APOE epsilon-4 search, APOE44 and APOE44HN may be explicitly included; E4HN remains "
            "excluded unless requested. HFD is the recorded high-fat diet category. A study "
            "membership is not a disease diagnosis. MRI "
            "acquisition records and the selected 46-record prototype MRI collection are distinct.",
            "approved terminology",
        ),
        Document(
            "analysis-methodology-pca-v1",
            "Exploratory PCA methodology and interpretation",
            "The published PCA artifact is a derived exploratory analysis using 111 animals and "
            "331 features. The first two principal components explain approximately 39.88% and "
            "13.03% of variance, respectively, in the artifact. PCA summarizes variation in the "
            "selected feature matrix; it does not establish causality, clinical significance, or "
            "a disease diagnosis. Missing values and repeated observations are handled according "
            "to the published pipeline artifact. Distinguish derived PCA outputs from original "
            "research observations.",
            "published analytical methodology",
        ),
        Document(
            "data-coverage-and-limitations-v1",
            "Recovered data coverage and limitations",
            "The recovered extraction manifest reports table coverage for the current snapshot. "
            "FC Batch and RNAseq were reported empty and were not queried. Metadata Chunks covers "
            "a deterministic sample of 500 Metadata IDs and is not a complete table extract. "
            "DEG rows represent group-level comparisons and cannot be assigned to individual "
            "animals. Animal-level counts differ from repeated behavioral observations, regional "
            "measurements, and image records. Unknown, missing, or unavailable values must remain "
            "unknown; do not infer diagnoses, unrecorded study links, or measurements.",
            "validated snapshot limitation",
        ),
        Document(
            "pipeline-methodology-v1",
            "QIAL data pipeline and analytical artifact provenance",
            "The repository's QIAL pipeline creates a bounded extraction snapshot, validates "
            "known data relationships, and publishes versioned analytical artifacts for the "
            "website. Query Workbench outputs are precomputed over a bounded snapshot; they are "
            "not arbitrary live SQL execution. Graph and PCA outputs are derived representations "
            "of recorded research data. The extraction and pipeline manifests define snapshot "
            "coverage and provenance.",
            "repository pipeline methodology",
        ),
        Document(
            "public-qial-research-context-v1",
            "Public QIAL research context",
            "The Quantitative Imaging and Analysis Laboratory studies relationships among "
            "genetics, environmental factors, behavior, brain structure, and brain connectivity "
            "using quantitative imaging and small-animal research models. Publicly described "
            "areas include Alzheimer's disease, APOE variants, humanized NOS2 models, MRI, "
            "diffusion imaging, anatomical segmentation, behavioral assessment, cardiovascular "
            "research, and cancer imaging. This context describes research areas only; it is not "
            "evidence of a finding, an animal-level diagnosis, or an inference about an individual.",
            "public laboratory context",
        ),
    ]
    for entry in table_catalog():
        columns = ", ".join(entry["columns"]) if entry["columns"] else "not verified"
        row_status = (
            f"{entry['snapshot_rows']} rows in the bounded extraction snapshot"
            if entry["available"]
            else entry["known_limitation"]
        )
        text = (
            f"Table: {entry['table']}. Purpose: {entry['purpose']} "
            f"Columns: {columns}. Relationships: {entry['relationships']} "
            f"Availability: {row_status}."
        )
        if entry["known_limitation"]:
            text += f" Limitation: {entry['known_limitation']}"
        documents.append(
            Document(
                f"schema:{entry['table']}",
                f"{entry['table']} schema and coverage",
                text,
                "verified schema catalog",
            )
        )
    return tuple(documents)


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.casefold())


def search_documents(query: str, limit: int = 4) -> list[dict[str, Any]]:
    if not isinstance(query, str) or not query.strip() or len(query) > 400:
        raise ValueError("Document search query must contain 1 to 400 characters.")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 6:
        raise ValueError("Document search limit must be between 1 and 6.")

    query_tokens = _tokens(query)
    if not query_tokens:
        return []
    documents = document_corpus()
    tokenized = [
        (document, Counter(_tokens(document.title + " " + document.text)))
        for document in documents
    ]
    document_count = len(tokenized)
    average_length = (
        sum(sum(frequencies.values()) for _, frequencies in tokenized)
        / document_count
        if document_count
        else 1
    )
    scored: list[tuple[float, Document]] = []
    for document, frequencies in tokenized:
        document_length = sum(frequencies.values())
        score = 0.0
        for token in set(query_tokens):
            term_frequency = frequencies[token]
            if not term_frequency:
                continue
            document_frequency = sum(
                token in item_frequencies for _, item_frequencies in tokenized
            )
            inverse_document_frequency = math.log(
                1
                + (document_count - document_frequency + 0.5)
                / (document_frequency + 0.5)
            )
            score += (
                inverse_document_frequency
                * term_frequency
                * 2.2
                / (
                    term_frequency
                    + 1.2
                    * (
                        1
                        - 0.75
                        + 0.75 * document_length / average_length
                    )
                )
            )
        if score > 0:
            scored.append((score, document))
    scored.sort(key=lambda item: (-item[0], item[1].document_id))
    return [
        {
            "document_id": document.document_id,
            "title": document.title,
            "kind": document.kind,
            "score": round(score, 4),
            "passage": document.text[:1600],
        }
        for score, document in scored[:limit]
    ]
