"""
Daily AI Scholar v2.0 - Knowledge Unit Schemas
Pydantic models for API request/response validation.
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeUnitBase(BaseModel):
    """Base schema for KnowledgeUnit."""

    concept_name: str = Field(..., min_length=1, max_length=500, description="Concept name")
    definition: str = Field(..., min_length=1, description="Definition or explanation")
    context: str | None = Field(None, description="Original context from source")
    summary: str | None = Field(None, description="AI-generated summary")
    page_number: int | None = Field(None, ge=1, description="Page number in source document")


class KnowledgeUnitCreate(KnowledgeUnitBase):
    """Schema for creating a knowledge unit."""

    source_asset_id: str = Field(..., description="Source asset UUID")
    importance_score: float = Field(default=0.5, ge=0.0, le=1.0, description="Importance score")
    quality_score: float = Field(default=0.5, ge=0.0, le=1.0, description="Quality score")


class KnowledgeUnitUpdate(BaseModel):
    """Schema for updating a knowledge unit."""

    concept_name: str | None = Field(None, min_length=1, max_length=500)
    definition: str | None = None
    summary: str | None = None
    importance_score: float | None = Field(None, ge=0.0, le=1.0)
    quality_score: float | None = Field(None, ge=0.0, le=1.0)


class KnowledgeUnitResponse(KnowledgeUnitBase):
    """Schema for knowledge unit response."""

    model_config = ConfigDict(from_attributes=True)

    id: str = Field(..., description="Knowledge unit UUID")
    source_asset_id: str = Field(..., description="Source asset UUID")
    
    importance_score: float = Field(..., description="Importance score (0-1)")
    quality_score: float = Field(..., description="Quality score (0-1)")
    review_count: int = Field(..., description="Number of times reviewed")
    last_reviewed_at: datetime | None = Field(None, description="Last review timestamp")
    
    has_embedding: bool = Field(..., description="Whether embedding has been generated")
    needs_review: bool = Field(..., description="Whether this unit needs review")
    
    created_at: datetime = Field(..., description="Creation timestamp")


class KnowledgeUnitSearchRequest(BaseModel):
    """Schema for knowledge unit search request."""

    query: str = Field(..., min_length=1, description="Search query")
    top_k: int = Field(default=10, ge=1, le=100, description="Number of results to return")
    asset_types: list[str] | None = Field(None, description="Filter by asset types")
    min_importance: float | None = Field(None, ge=0.0, le=1.0, description="Minimum importance score")
    min_quality: float | None = Field(None, ge=0.0, le=1.0, description="Minimum quality score")


class KnowledgeUnitSearchResult(KnowledgeUnitResponse):
    """Schema for a single search result with similarity score."""

    similarity_score: float = Field(..., description="Cosine similarity score")
    source_asset_title: str | None = Field(None, description="Title of source asset")


class KnowledgeUnitSearchResponse(BaseModel):
    """Schema for knowledge unit search response."""

    query: str = Field(..., description="Original search query")
    results: list[KnowledgeUnitSearchResult] = Field(..., description="Search results")
    total: int = Field(..., description="Total number of results")
