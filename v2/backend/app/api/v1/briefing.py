"""
Daily AI Scholar v2.0 - Briefing API Routes
Daily briefing generation and retrieval.
"""
import logging
from datetime import date, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.asset import Asset
from app.models.daily_briefing import DailyBriefing
from app.models.knowledge_unit import KnowledgeUnit
from app.schemas.daily_briefing import (
    DailyBriefingResponse,
    TodayBriefingResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# =============================================================================
# Helper Functions
# =============================================================================


async def get_expanded_details(
    db: AsyncSession,
    asset_ids: list[str],
    knowledge_unit_ids: list[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Get expanded details for featured assets and knowledge units."""
    asset_details = []
    knowledge_details = []
    
    # Get asset details
    if asset_ids:
        result = await db.execute(select(Asset).where(Asset.id.in_(asset_ids)))
        assets = result.scalars().all()
        asset_details = [
            {
                "id": a.id,
                "title": a.title,
                "type": a.type.value,
                "status": a.status.value,
            }
            for a in assets
        ]
    
    # Get knowledge unit details
    if knowledge_unit_ids:
        result = await db.execute(
            select(KnowledgeUnit).where(KnowledgeUnit.id.in_(knowledge_unit_ids))
        )
        units = result.scalars().all()
        knowledge_details = [
            {
                "id": u.id,
                "concept_name": u.concept_name,
                "definition": u.definition[:200] + "..." if len(u.definition) > 200 else u.definition,
                "importance_score": u.importance_score,
            }
            for u in units
        ]
    
    return asset_details, knowledge_details


# =============================================================================
# Routes
# =============================================================================


@router.get("/today", response_model=TodayBriefingResponse | None)
async def get_today_briefing(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TodayBriefingResponse | None:
    """
    Get today's briefing with expanded content details.
    
    If no briefing exists for today, returns None.
    """
    today = date.today()
    
    result = await db.execute(
        select(DailyBriefing).where(DailyBriefing.briefing_date == today)
    )
    briefing = result.scalar_one_or_none()
    
    if not briefing:
        return None
    
    # Get expanded details
    asset_details, knowledge_details = await get_expanded_details(
        db,
        briefing.featured_assets,
        briefing.featured_knowledge_units,
    )
    
    _, review_details = await get_expanded_details(
        db, [], briefing.review_knowledge_units
    )
    
    return TodayBriefingResponse(
        briefing=DailyBriefingResponse.model_validate(briefing),
        featured_assets_details=asset_details,
        featured_knowledge_details=knowledge_details,
        review_knowledge_details=review_details,
    )


@router.get("/history", response_model=list[DailyBriefingResponse])
async def list_briefings(
    db: Annotated[AsyncSession, Depends(get_db)],
    days: int = Query(default=30, ge=1, le=365, description="Number of days to look back"),
) -> list[DailyBriefingResponse]:
    """
    List recent daily briefings.
    """
    cutoff_date = date.today() - timedelta(days=days)
    
    result = await db.execute(
        select(DailyBriefing)
        .where(DailyBriefing.briefing_date >= cutoff_date)
        .order_by(DailyBriefing.briefing_date.desc())
    )
    briefings = result.scalars().all()
    
    return [DailyBriefingResponse.model_validate(b) for b in briefings]


@router.get("/{briefing_date}", response_model=TodayBriefingResponse)
async def get_briefing_by_date(
    briefing_date: date,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TodayBriefingResponse:
    """
    Get a specific briefing by date.
    """
    result = await db.execute(
        select(DailyBriefing).where(DailyBriefing.briefing_date == briefing_date)
    )
    briefing = result.scalar_one_or_none()
    
    if not briefing:
        raise HTTPException(
            status_code=404,
            detail=f"No briefing found for {briefing_date}",
        )
    
    # Get expanded details
    asset_details, knowledge_details = await get_expanded_details(
        db,
        briefing.featured_assets,
        briefing.featured_knowledge_units,
    )
    
    _, review_details = await get_expanded_details(
        db, [], briefing.review_knowledge_units
    )
    
    return TodayBriefingResponse(
        briefing=DailyBriefingResponse.model_validate(briefing),
        featured_assets_details=asset_details,
        featured_knowledge_details=knowledge_details,
        review_knowledge_details=review_details,
    )


@router.post("/generate")
async def generate_briefing(
    db: Annotated[AsyncSession, Depends(get_db)],
    target_date: date | None = None,
) -> dict[str, str]:
    """
    Trigger generation of a daily briefing.
    
    If target_date is not specified, generates for today.
    """
    target = target_date or date.today()
    
    # Check if briefing already exists
    result = await db.execute(
        select(DailyBriefing).where(DailyBriefing.briefing_date == target)
    )
    existing = result.scalar_one_or_none()
    
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Briefing already exists for {target}",
        )
    
    # TODO: Trigger async task
    # from app.tasks.briefing_generator import generate_daily_briefing
    # generate_daily_briefing.delay(target.isoformat())
    
    return {"message": f"Briefing generation triggered for {target}"}


@router.post("/{briefing_date}/send-email")
async def send_briefing_email(
    briefing_date: date,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, str]:
    """
    Send a briefing via email.
    """
    result = await db.execute(
        select(DailyBriefing).where(DailyBriefing.briefing_date == briefing_date)
    )
    briefing = result.scalar_one_or_none()
    
    if not briefing:
        raise HTTPException(
            status_code=404,
            detail=f"No briefing found for {briefing_date}",
        )
    
    if briefing.is_sent:
        raise HTTPException(
            status_code=400,
            detail="Email has already been sent for this briefing",
        )
    
    # TODO: Trigger async task
    # from app.tasks.briefing_generator import send_briefing_email
    # send_briefing_email.delay(briefing.id)
    
    return {"message": "Email sending triggered"}
