"""
Daily AI Scholar v2.0 - Daily Briefing Schemas
Pydantic models for API request/response validation.
"""
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DailyBriefingBase(BaseModel):
    """Base schema for DailyBriefing."""

    title: str = Field(..., min_length=1, max_length=500, description="Briefing title")
    summary_md: str = Field(..., description="Summary in Markdown format")
    summary_html: str | None = Field(None, description="Summary in HTML format")


class DailyBriefingCreate(DailyBriefingBase):
    """Schema for creating a daily briefing."""

    briefing_date: date = Field(..., description="Date for the briefing")
    featured_assets: list[str] = Field(default_factory=list, description="Featured asset IDs")
    featured_knowledge_units: list[str] = Field(
        default_factory=list, description="Featured knowledge unit IDs"
    )
    review_knowledge_units: list[str] = Field(
        default_factory=list, description="Knowledge units for review"
    )
    curator_metadata: dict[str, Any] = Field(
        default_factory=dict, description="Curator agent metadata"
    )


class DailyBriefingUpdate(BaseModel):
    """Schema for updating a daily briefing."""

    title: str | None = Field(None, min_length=1, max_length=500)
    summary_md: str | None = None
    summary_html: str | None = None
    status: str | None = Field(None, description="Briefing status")


class DailyBriefingResponse(DailyBriefingBase):
    """Schema for daily briefing response."""

    model_config = ConfigDict(from_attributes=True)

    id: str = Field(..., description="Briefing UUID")
    briefing_date: date = Field(..., description="Date of the briefing")
    
    featured_assets: list[str] = Field(..., description="Featured asset IDs")
    featured_knowledge_units: list[str] = Field(..., description="Featured knowledge unit IDs")
    review_knowledge_units: list[str] = Field(..., description="Knowledge units for review")
    
    curator_metadata: dict[str, Any] = Field(..., description="Curator agent metadata")
    
    status: str = Field(..., description="Briefing status")
    is_sent: bool = Field(..., description="Whether email has been sent")
    email_sent_at: datetime | None = Field(None, description="Email sent timestamp")
    email_recipient: str | None = Field(None, description="Email recipient")
    
    total_featured_count: int = Field(..., description="Total featured items count")
    
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")


class TodayBriefingResponse(BaseModel):
    """Schema for today's briefing with expanded content."""

    briefing: DailyBriefingResponse = Field(..., description="Briefing details")
    featured_assets_details: list[dict[str, Any]] = Field(
        default_factory=list, description="Expanded featured asset details"
    )
    featured_knowledge_details: list[dict[str, Any]] = Field(
        default_factory=list, description="Expanded featured knowledge unit details"
    )
    review_knowledge_details: list[dict[str, Any]] = Field(
        default_factory=list, description="Expanded review knowledge unit details"
    )
