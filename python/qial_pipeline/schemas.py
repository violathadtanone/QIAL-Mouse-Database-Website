from dataclasses import dataclass


@dataclass(frozen=True)
class TableSpec:
    table: str
    columns: tuple[str, ...]
    order: tuple[str, ...]


TABLE_SPECS = (
    TableSpec("Animal", ("animal_id", "genotype", "sex", "diet", "lifestyle"), ("animal_id",)),
    TableSpec("AnimalStudiesJoin", ("animal_id", "study_id"), ("animal_id", "study_id")),
    TableSpec("Studies", ("study_id", "study_name"), ("study_id",)),
    TableSpec(
        "Image",
        (
            "image_id",
            "animal_id",
            "img_source",
            "image_type",
            "label",
            "vivo_status",
            "file_type",
            "study_id",
            "label_image",
            "precomputed",
        ),
        ("image_id",),
    ),
    TableSpec(
        "MWM",
        (
            "animal_id",
            "MWM_id",
            "trial",
            "stage",
            "test",
            "duration",
            "distance",
            "mean_speed",
            "ne_time",
            "ne_distance",
            "nw_time",
            "nw_distance",
            "se_time",
            "se_distance",
            "sw_time",
            "sw_distance",
        ),
        ("MWM_id",),
    ),
    TableSpec(
        "NOR",
        (
            "animal_id",
            "NOR_id",
            "stage",
            "trial",
            "date",
            "treatment",
            "distance",
            "time_freezing",
            "time_mobile",
            "recognition_index",
        ),
        ("NOR_id",),
    ),
    TableSpec(
        "FC",
        (
            "animal_id",
            "FC_id",
            "component_id",
            "experiment",
            "trial",
            "box",
            "freeze_count",
            "time_freezing",
            "pct_total_time_freezing",
            "pct_component_time_freezing",
        ),
        ("FC_id",),
    ),
    TableSpec(
        "Metadata",
        (
            "animal_id",
            "metadata_id",
            "type",
            "roi",
            "mouse_region",
            "abbreviation",
            "hemisphere",
            "voxels",
            "volume_mm3",
        ),
        ("metadata_id",),
    ),
    TableSpec("Gene", ("gene",), ("gene",)),
    TableSpec(
        "DEG",
        ("gene", "comparison", "baseMean", "log2FoldChange", "lfcSE", "pvalue", "padj", "negLog10p"),
        ("gene", "comparison"),
    ),
    TableSpec(
        "Metadata Chunks",
        ("prefix", "metadata_id", "mean", "std", "min", "max", "cov", "nulls"),
        ("metadata_id", "prefix"),
    ),
    TableSpec(
        "FC Component",
        ("component_name", "component_id", "start_time", "duration", "start_frame", "duration_frames"),
        ("component_id",),
    ),
    TableSpec(
        "NOR Objects",
        (
            "object",
            "NOR_id",
            "head_entries",
            "head_time",
            "latency_to_first_entry",
            "time_mobile",
            "time_immobile",
            "in_zone_oriented_towards_centre",
            "time_freezing",
            "distance",
            "average_speed",
            "time_oriented_towards",
        ),
        ("NOR_id", "object"),
    ),
)

EMPTY_TABLES = {
    "FC Batch": "Reported empty in the supplied dataset; not queried.",
    "RNAseq": "Reported empty in the supplied dataset; not queried.",
}

PAGE_SIZE = 500
DEFAULT_MAX_ROWS_PER_TABLE = 100_000
