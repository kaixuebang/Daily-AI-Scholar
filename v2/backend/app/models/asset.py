"""
Daily AI Scholar v2.0 - Asset Model
Stores all knowledge resources: papers, textbooks, slides, etc.
"""
import enum
from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from sqlalchemy import DateTime, Enum, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.knowledge_unit import KnowledgeUnit


class AssetType(str, enum.Enum):
    """Types of knowledge assets."""

    PAPER = "paper"
    TEXTBOOK = "textbook"
    SLIDES = "slides"
    LECTURE_NOTES = "lecture_notes"
    AUDIO = "audio"
    VIDEO = "video"
    OTHER = "other"


class AssetStatus(str, enum.Enum):
    """Processing status of an asset."""

    PENDING = "pending"  # Uploaded, waiting for processing
    PROCESSING = "processing"  # Currently being processed
    READY = "ready"  # Processing complete, ready for use
    FAILED = "failed"  # Processing failed


class Asset(Base):
    """
    Asset model for storing knowledge resources.
    
    Supports various types of content including papers, textbooks,
    slides, lecture notes, audio, and video files.
    """

    __tablename__ = "assets"

    # ==========================================================================
    # Primary Key
    # ==========================================================================
    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    # ==========================================================================
    # Basic Information
    # ==========================================================================
    title: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    type: Mapped[AssetType] = mapped_column(
        Enum(AssetType, name="asset_type"),
        nullable=False,
        index=True,
    )

    # ==========================================================================
    # Status & Processing
    # ==========================================================================
    status: Mapped[AssetStatus] = mapped_column(
        Enum(AssetStatus, name="asset_status"),
        default=AssetStatus.PENDING,
        nullable=False,
        index=True,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ==========================================================================
    # File Storage
    # ==========================================================================
    original_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    file_size: Mapped[int] = mapped_column(nullable=False)  # bytes
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    checksum: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True
    )  # SHA256

    # ==========================================================================
    # Metadata (type-specific)
    # ==========================================================================
    # For papers: authors, venue, year, doi, citation_count, abstract
    # For textbooks: publisher, edition, isbn, authors
    # For slides: course_name, lecture_number, instructor
    # For audio/video: duration, transcript_path
    asset_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        nullable=False,
    )

    # ==========================================================================
    # Timestamps
    # ==========================================================================
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # ==========================================================================
    # Relationships
    # ==========================================================================
    knowledge_units: Mapped[list["KnowledgeUnit"]] = relationship(
        "KnowledgeUnit",
        back_populates="source_asset",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<Asset(id={self.id}, title={self.title!r}, type={self.type})>"

    @property
    def is_processed(self) -> bool:
        """Check if asset has been processed."""
        return self.status == AssetStatus.READY

    @property
    def knowledge_unit_count(self) -> int:
        """Get number of extracted knowledge units."""
        return len(self.knowledge_units)
