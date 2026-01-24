"""
Daily AI Scholar v2.0 - Knowledge API Routes
Knowledge unit management and vector search.
"""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.asset import Asset
from app.models.knowledge_unit import KnowledgeUnit
from app.schemas.knowledge_unit import (
    KnowledgeUnitResponse,
    KnowledgeUnitSearchRequest,
    KnowledgeUnitSearchResponse,
    KnowledgeUnitSearchResult,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# =============================================================================
# Routes
# =============================================================================


@router.get("", response_model=list[KnowledgeUnitResponse])
async def list_knowledge_units(
    db: Annotated[AsyncSession, Depends(get_db)],
    asset_id: str | None = Query(default=None, description="Filter by source asset"),
    needs_review: bool | None = Query(default=None, description="Filter by review status"),
    limit: int = Query(default=50, ge=1, le=200, description="Maximum results"),
    offset: int = Query(default=0, ge=0, description="Offset for pagination"),
) -> list[KnowledgeUnitResponse]:
    """
    List knowledge units with optional filtering.
    """
    query = select(KnowledgeUnit)
    
    if asset_id:
        query = query.where(KnowledgeUnit.source_asset_id == asset_id)
    
    query = query.order_by(KnowledgeUnit.created_at.desc()).offset(offset).limit(limit)
    
    result = await db.execute(query)
    units = result.scalars().all()
    
    # Filter by needs_review in Python (since it's a property)
    if needs_review is not None:
        units = [u for u in units if u.needs_review == needs_review]
    
    return [KnowledgeUnitResponse.model_validate(u) for u in units]


@router.get("/{unit_id}", response_model=KnowledgeUnitResponse)
async def get_knowledge_unit(
    unit_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> KnowledgeUnitResponse:
    """
    Get a single knowledge unit by ID.
    """
    result = await db.execute(select(KnowledgeUnit).where(KnowledgeUnit.id == unit_id))
    unit = result.scalar_one_or_none()
    
    if not unit:
        raise HTTPException(status_code=404, detail="Knowledge unit not found")
    
    return KnowledgeUnitResponse.model_validate(unit)


@router.post("/search", response_model=KnowledgeUnitSearchResponse)
async def search_knowledge_units(
    search_request: KnowledgeUnitSearchRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> KnowledgeUnitSearchResponse:
    """
    Search knowledge units using vector similarity.
    
    This endpoint:
    1. Converts the query to an embedding
    2. Performs cosine similarity search using pgvector
    3. Returns ranked results with similarity scores
    """
    # Import here to avoid circular imports
    from app.services.gemini_client import get_gemini_client
    
    gemini = get_gemini_client()
    
    # Generate query embedding
    try:
        query_embedding = await gemini.embed_text(search_request.query)
    except Exception as e:
        logger.exception("Failed to generate query embedding")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate embedding: {str(e)}",
        ) from e
    
    # Build vector search query using pgvector
    # Note: Using raw SQL for pgvector operations
    # cosine_distance returns distance (lower = more similar)
    query = (
        select(
            KnowledgeUnit,
            (1 - KnowledgeUnit.embedding.cosine_distance(query_embedding)).label("similarity"),
        )
        .where(KnowledgeUnit.embedding.is_not(None))
    )
    
    # Apply filters
    if search_request.min_importance is not None:
        query = query.where(KnowledgeUnit.importance_score >= search_request.min_importance)
    
    if search_request.min_quality is not None:
        query = query.where(KnowledgeUnit.quality_score >= search_request.min_quality)
    
    if search_request.asset_types:
        from app.models.asset import AssetType
        query = query.join(Asset).where(
            Asset.type.in_([AssetType(t) for t in search_request.asset_types])
        )
    
    # Order by similarity and limit
    query = query.order_by("similarity").limit(search_request.top_k)
    
    result = await db.execute(query)
    rows = result.all()
    
    # Build response
    results = []
    for unit, similarity in rows:
        # Get source asset title
        asset_result = await db.execute(
            select(Asset.title).where(Asset.id == unit.source_asset_id)
        )
        asset_title = asset_result.scalar_one_or_none()
        
        results.append(
            KnowledgeUnitSearchResult(
                **KnowledgeUnitResponse.model_validate(unit).model_dump(),
                similarity_score=float(similarity),
                source_asset_title=asset_title,
            )
        )
    
    return KnowledgeUnitSearchResponse(
        query=search_request.query,
        results=results,
        total=len(results),
    )


@router.post("/{unit_id}/review")
async def mark_reviewed(
    unit_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, str]:
    """
    Mark a knowledge unit as reviewed.
    Updates review_count and last_reviewed_at for spaced repetition.
    """
    from datetime import datetime, timezone
    
    result = await db.execute(select(KnowledgeUnit).where(KnowledgeUnit.id == unit_id))
    unit = result.scalar_one_or_none()
    
    if not unit:
        raise HTTPException(status_code=404, detail="Knowledge unit not found")
    
    unit.review_count += 1
    unit.last_reviewed_at = datetime.now(timezone.utc)
    
    await db.commit()
    
    return {"message": "Knowledge unit marked as reviewed"}


@router.get("/stats/summary")
async def get_knowledge_stats(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """
    Get summary statistics for knowledge units.
    """
    from sqlalchemy import func
    
    # Total count
    total_result = await db.execute(select(func.count(KnowledgeUnit.id)))
    total = total_result.scalar() or 0
    
    # With embeddings
    embedded_result = await db.execute(
        select(func.count(KnowledgeUnit.id)).where(KnowledgeUnit.embedding.is_not(None))
    )
    embedded = embedded_result.scalar() or 0
    
    # Average scores
    scores_result = await db.execute(
        select(
            func.avg(KnowledgeUnit.importance_score),
            func.avg(KnowledgeUnit.quality_score),
        )
    )
    avg_importance, avg_quality = scores_result.one()
    
    return {
        "total_units": total,
        "embedded_units": embedded,
        "avg_importance_score": float(avg_importance) if avg_importance else 0,
        "avg_quality_score": float(avg_quality) if avg_quality else 0,
    }
