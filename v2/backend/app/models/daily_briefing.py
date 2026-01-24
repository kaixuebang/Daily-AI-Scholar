"""
Daily AI Scholar v2.0 - Daily Briefing Model
Stores generated daily briefing content.
"""
from datetime import date, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import Date, DateTime, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DailyBriefing(Base):
    """
    DailyBriefing model for storing generated daily content.
    
    Each briefing contains curated content for a specific date,
    including featured assets, knowledge units, and AI-generated
    summaries.
    """

    __tablename__ = "daily_briefings"

    # ==========================================================================
    # Primary Key
    # ==========================================================================
    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    # ==========================================================================
    # Date (unique per day)
    # ==========================================================================
    briefing_date: Mapped[date] = mapped_column(
        Date,
        unique=True,
        nullable=False,
        index=True,
    )

    # ==========================================================================
    # Content
    # ==========================================================================
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    summary_md: Mapped[str] = mapped_column(Text, nullable=False)  # Markdown format
    summary_html: Mapped[str | None] = mapped_column(Text, nullable=True)  # HTML format

    # ==========================================================================
    # Featured Content (JSON arrays of IDs)
    # ==========================================================================
    featured_assets: Mapped[list[str]] = mapped_column(
        ARRAY(UUID(as_uuid=False)),
        default=list,
        nullable=False,
    )
    featured_knowledge_units: Mapped[list[str]] = mapped_column(
        ARRAY(UUID(as_uuid=False)),
        default=list,
        nullable=False,
    )
    review_knowledge_units: Mapped[list[str]] = mapped_column(
        ARRAY(UUID(as_uuid=False)),
        default=list,
        nullable=False,
    )

    # ==========================================================================
    # Curator Agent Metadata
    # ==========================================================================
    # Stores scoring details, selection rationale, etc.
    curator_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        nullable=False,
    )

    # ==========================================================================
    # Status & Delivery
    # ==========================================================================
    status: Mapped[str] = mapped_column(
        String(50),
        default="draft",
        nullable=False,
    )  # draft, generated, sent, failed

    # Email delivery tracking
    email_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    email_recipient: Mapped[str | None] = mapped_column(String(255), nullable=True)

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

    def __repr__(self) -> str:
        return f"<DailyBriefing(id={self.id}, date={self.briefing_date})>"

    @property
    def is_sent(self) -> bool:
        """Check if briefing email has been sent."""
        return self.email_sent_at is not None

    @property
    def total_featured_count(self) -> int:
        """Get total number of featured items."""
        return len(self.featured_assets) + len(self.featured_knowledge_units)
