"""
Daily AI Scholar v2.0 - Asset Schemas
Pydantic models for API request/response validation.
"""
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AssetType(str, Enum):
    """Types of knowledge assets."""

    PAPER = "paper"
    TEXTBOOK = "textbook"
    SLIDES = "slides"
    LECTURE_NOTES = "lecture_notes"
    AUDIO = "audio"
    VIDEO = "video"
    OTHER = "other"


class AssetStatus(str, Enum):
    """Processing status of an asset."""

    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class AssetBase(BaseModel):
    """Base schema for Asset."""

    title: str = Field(..., min_length=1, max_length=500, description="Asset title")
    description: str | None = Field(None, description="Asset description")
    type: AssetType = Field(..., description="Type of the asset")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Type-specific metadata")


class AssetCreate(AssetBase):
    """Schema for creating an asset (used with file upload)."""

    pass


class AssetUpdate(BaseModel):
    """Schema for updating an asset."""

    title: str | None = Field(None, min_length=1, max_length=500)
    description: str | None = None
    metadata: dict[str, Any] | None = None


class AssetResponse(AssetBase):
    """Schema for asset response."""

    model_config = ConfigDict(from_attributes=True)

    id: str = Field(..., description="Asset UUID")
    status: AssetStatus = Field(..., description="Processing status")
    error_message: str | None = Field(None, description="Error message if processing failed")
    
    original_filename: str = Field(..., description="Original uploaded filename")
    storage_path: str = Field(..., description="Storage path on server")
    file_size: int = Field(..., description="File size in bytes")
    mime_type: str = Field(..., description="MIME type of the file")
    checksum: str = Field(..., description="SHA256 checksum")
    
    knowledge_unit_count: int = Field(0, description="Number of extracted knowledge units")
    
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    processed_at: datetime | None = Field(None, description="Processing completion timestamp")


class AssetListResponse(BaseModel):
    """Schema for paginated asset list response."""

    items: list[AssetResponse] = Field(..., description="List of assets")
    total: int = Field(..., description="Total number of assets")
    page: int = Field(..., description="Current page number")
    page_size: int = Field(..., description="Number of items per page")
    pages: int = Field(..., description="Total number of pages")


class AssetUploadResponse(BaseModel):
    """Schema for asset upload response."""

    id: str = Field(..., description="Asset UUID")
    title: str = Field(..., description="Asset title")
    status: AssetStatus = Field(..., description="Processing status")
    message: str = Field(..., description="Status message")
