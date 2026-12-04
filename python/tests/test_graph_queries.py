from __future__ import annotations

import pytest

from qial_pipeline.graph_ingest import _valid_category, region_key
from qial_pipeline.graph_queries import (
    COUNT_DISCOVERY_ANIMALS,
    DISCOVER_ANIMALS,
    animal_record_route,
    count_animals,
    discover_animals,
    imaging_record_route,
)


class FakeResult(list):
    def single(self):
        return self[0] if self else None


class FakeSession:
    def __init__(self) -> None:
        self.query = ""
        self.parameters = {}

    def run(self, query: str, **parameters: object) -> FakeResult:
        self.query = query
        self.parameters = parameters
        return FakeResult(
            [{"animal": {"animal_id": "M1"}, "selected_mri": []}]
        )


def test_discovery_uses_exact_category_filters_and_bounded_parameters() -> None:
    session = FakeSession()
    result = discover_animals(
        session,
        genotype="APOE44",
        sex="female",
        diet="Control",
        lifestyle="Sedentary",
        selected_mri_only=True,
        require_nor=True,
        require_behavioral_data=True,
        limit=7,
    )

    assert result == [{"animal": {"animal_id": "M1"}, "selected_mri": []}]
    assert session.query == DISCOVER_ANIMALS
    assert session.parameters["genotype"] == "APOE44"
    assert session.parameters["genotype_categories"] is None
    assert session.parameters["selected_mri_only"] is True
    assert session.parameters["require_nor"] is True
    assert session.parameters["require_behavioral_data"] is True
    assert session.parameters["limit"] == 7


def test_only_broad_discovery_prefers_validated_interactive_mri() -> None:
    assert "cloud_metadata_checked: true" in DISCOVER_ANIMALS
    assert "cloud_precomputed_available: true" in DISCOVER_ANIMALS
    assert "precomputed_recorded: true" in DISCOVER_ANIMALS
    assert (
        "WHEN $animal_id IS NULL AND NOT $selected_mri_only"
        in DISCOVER_ANIMALS
    )
    assert "ORDER BY CASE" in DISCOVER_ANIMALS


def test_count_uses_the_same_exact_predicates_and_filter_parameters() -> None:
    class CountSession:
        query = ""
        parameters = {}

        def run(self, query: str, **parameters: object) -> FakeResult:
            self.query = query
            self.parameters = parameters
            return FakeResult([{"count": 125}])

    session = CountSession()
    result = count_animals(
        session,
        genotype_categories=("APOE44", "APOE44HN"),
        sex="female",
        selected_mri_only=True,
        require_mwm=True,
    )

    assert result == 125
    assert session.query == COUNT_DISCOVERY_ANIMALS
    assert "AND ($genotype IS NULL OR a.genotype_clean = $genotype)" in session.query
    assert "AND (NOT $selected_mri_only OR EXISTS {" in session.query
    assert "AND (NOT $require_mwm OR EXISTS {" in session.query
    assert session.parameters["genotype_categories"] == ["APOE44", "APOE44HN"]
    assert session.parameters["sex"] == "female"
    assert session.parameters["selected_mri_only"] is True
    assert session.parameters["require_mwm"] is True
    assert "limit" not in session.parameters


def test_exact_animal_lookup_keeps_its_identifier_filter() -> None:
    session = FakeSession()
    discover_animals(session, animal_id="M1", limit=1)

    assert session.parameters["animal_id"] == "M1"
    assert session.parameters["limit"] == 1


def test_broader_genotypes_are_explicit_and_never_merged_implicitly() -> None:
    session = FakeSession()
    discover_animals(
        session,
        genotype_categories=("APOE44HN", "E4HN", "APOE44HN"),
    )
    assert session.parameters["genotype"] is None
    assert session.parameters["genotype_categories"] == ["APOE44HN", "E4HN"]
    with pytest.raises(ValueError, match="Choose exact genotype"):
        discover_animals(
            session,
            genotype="APOE44",
            genotype_categories=("E4HN",),
        )


def test_discovery_rejects_unbounded_limits() -> None:
    with pytest.raises(ValueError, match="between 1 and 100"):
        discover_animals(FakeSession(), limit=101)


def test_region_identity_includes_each_context_field() -> None:
    region = ("Ex Vivo", 145, "Superior_Cerebellar_Peduncle", "scp", "LEFT")
    assert region_key(region) == region_key(tuple(region))
    assert region_key(region) != region_key((*region[:-1], "RIGHT"))


def test_missing_or_invalid_recorded_categories_do_not_create_nodes() -> None:
    assert _valid_category(None) is None
    assert _valid_category("  ") is None
    assert _valid_category("#INVALID") is None
    assert _valid_category("Invalid recorded value") is None
    assert _valid_category("APOE44HN") == "APOE44HN"


def test_routes_use_actual_source_identifiers_and_encode_path_segments() -> None:
    assert animal_record_route("mouse 1") == "#/animals/mouse%201"
    assert imaging_record_route("id/segment") == "#/imaging/id%2Fsegment"
