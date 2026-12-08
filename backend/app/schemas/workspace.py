from datetime import datetime
from pydantic import BaseModel, Field


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    description: str = Field(default="", max_length=500)


class WorkspaceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=500)


class WorkspaceResponse(BaseModel):
    id: int
    name: str
    description: str
    project_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProjectCreateRequest(BaseModel):
    workspace_id: int
    name: str = Field(..., min_length=2, max_length=160)
    description: str = Field(default="", max_length=1000)
    category: str = Field(default="Hybrid RAG", max_length=64)


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    category: str | None = Field(default=None, max_length=64)
    status: str | None = Field(default=None, max_length=32)
    workspace_id: int | None = None


class ProjectSummaryItem(BaseModel):
    id: int
    workspace_id: int | None
    workspace_name: str = ""
    name: str
    description: str
    status: str
    category: str
    dataset_count: int = 0
    conversation_count: int = 0
    document_count: int = 0
    visualization_count: int = 0
    prediction_count: int = 0
    report_count: int = 0
    created_at: datetime
    updated_at: datetime
    last_accessed_at: datetime

    model_config = {"from_attributes": True}


class ProjectDetailResponse(BaseModel):
    project: ProjectSummaryItem
    datasets: list[dict]
    conversations: list[dict]
    documents: list[dict]
    visualizations: list[dict]
    predictions: list[dict]
    reports: list[dict]
    recent_activity: list[dict]
