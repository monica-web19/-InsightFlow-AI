from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class DatasetRenameRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=180)


class DatasetCleanRequest(BaseModel):
    cleaned_name: str | None = Field(default=None, max_length=180)
    drop_empty_columns: bool = True
    trim_whitespace: bool = True
    remove_duplicates: bool = True
    auto_convert_types: bool = True
    auto_standardize_dates: bool = True
    auto_normalize_categories: bool = True
    category_case: str = Field(default="title", pattern="^(title|lower)$")
    convert_numeric_columns: list[str] = Field(default_factory=list)
    standardize_date_columns: list[str] = Field(default_factory=list)
    normalize_category_columns: list[str] = Field(default_factory=list)
    missing_strategy: str = Field(
        default="smart",
        pattern="^(smart|drop_rows|mean|median|mode|zero|ffill|none)$",
    )
    outlier_strategy: str = Field(default="none", pattern="^(none|clip_iqr|remove_rows)$")
    outlier_columns: list[str] = Field(default_factory=list)
    keep_columns: list[str] | None = None
    drop_columns: list[str] = Field(default_factory=list)
    numeric_transform: str = Field(
        default="none", pattern="^(none|standard_scale|minmax_scale|log1p)$"
    )
    transform_columns: list[str] = Field(default_factory=list)
    output_format: str = Field(default="CSV", pattern="^(CSV|XLSX)$")


class DatasetDetailResponse(BaseModel):
    id: int
    project_id: int | None
    name: str
    original_filename: str
    file_type: str
    row_count: int
    column_count: int
    file_size_bytes: int
    size_label: str
    status: str
    is_cleaned: bool
    parent_dataset_id: int | None
    has_cleaned_version: bool = False
    cleaned_dataset_id: int | None = None
    columns: list[dict[str, Any]]
    quality_summary: dict[str, Any]
    cleaning_runs: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime | None = None
