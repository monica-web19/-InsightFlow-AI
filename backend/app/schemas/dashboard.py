from datetime import datetime
from pydantic import BaseModel, Field


class DashboardKPIs(BaseModel):
    total_workspaces: int = 0
    total_projects: int = 0
    total_datasets: int
    total_analyses: int
    visualizations_created: int
    reports_generated: int


class ProjectItem(BaseModel):
    id: int
    workspace_id: int | None = None
    name: str
    description: str
    status: str
    category: str
    created_at: datetime
    updated_at: datetime
    last_accessed_at: datetime | None = None

    model_config = {"from_attributes": True}


class DatasetItem(BaseModel):
    id: int
    project_id: int | None = None
    name: str
    file_type: str
    row_count: int
    column_count: int
    size_label: str
    status: str
    is_cleaned: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}


class ActivityItem(BaseModel):
    id: int
    project_id: int | None = None
    action: str
    category: str
    detail: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TrendSeries(BaseModel):
    labels: list[str]
    sql_agent_runs: list[int]
    rag_queries: list[int]
    ml_predictions: list[int]


class RetrievalMixItem(BaseModel):
    channel: str
    share: int


class DashboardOverviewResponse(BaseModel):
    kpis: DashboardKPIs
    recent_projects: list[ProjectItem]
    recent_datasets: list[DatasetItem]
    recent_activity: list[ActivityItem]
    activity_trend: TrendSeries
    retrieval_mix: list[RetrievalMixItem]


class CreateProjectRequest(BaseModel):
    workspace_id: int | None = None
    name: str = Field(..., min_length=2, max_length=160)
    description: str = Field(default="", max_length=500)
    category: str = Field(default="Hybrid RAG", max_length=64)


class CreateDatasetRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=180)
    file_type: str = Field(default="CSV", max_length=24)
    row_count: int = Field(default=0, ge=0)
    column_count: int = Field(default=1, ge=1)
    size_label: str = Field(default="0 KB", max_length=32)
