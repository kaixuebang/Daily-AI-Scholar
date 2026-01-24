"""
Daily AI Scholar v2.0 - Curator Agent Service
Intelligent content curation based on priority scoring.
"""
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.asset import Asset, AssetStatus
from app.models.knowledge_unit import KnowledgeUnit

logger = logging.getLogger(__name__)


@dataclass
class PriorityWeights:
    """Weights for priority scoring algorithm."""
    
    relevance: float = 0.4  # Weight for relevance to user interests
    urgency: float = 0.3    # Weight for time-based urgency
    quality: float = 0.3    # Weight for content quality


@dataclass
class CurationResult:
    """Result of content curation."""
    
    featured_assets: list[str]
    featured_knowledge_units: list[str]
    review_knowledge_units: list[str]
    metadata: dict[str, Any]


class CuratorAgent:
    """
    Curator Agent - Intelligent content selection for daily briefings.
    
    Uses a priority scoring algorithm:
    Priority = (Relevance * W1) + (Urgency * W2) + (Quality * W3)
    
    Where:
    - Relevance: Based on user reading history and preferences
    - Urgency: New content scores higher, plus spaced repetition timing
    - Quality: Based on citation count, source authority, etc.
    """

    def __init__(self, weights: PriorityWeights | None = None):
        """
        Initialize the curator agent.
        
        Args:
            weights: Optional custom priority weights
        """
        self.weights = weights or PriorityWeights()
    
    async def curate_for_date(
        self,
        db: AsyncSession,
        target_date: date,
        max_assets: int = 3,
        max_knowledge_units: int = 5,
        max_review_units: int = 3,
    ) -> CurationResult:
        """
        Curate content for a specific date.
        
        Args:
            db: Database session
            target_date: Date to curate for
            max_assets: Maximum featured assets
            max_knowledge_units: Maximum featured knowledge units
            max_review_units: Maximum review recommendations
            
        Returns:
            CurationResult with selected content
        """
        logger.info(f"Curating content for {target_date}")
        
        # Get all ready assets
        assets_result = await db.execute(
            select(Asset).where(Asset.status == AssetStatus.READY)
        )
        assets = assets_result.scalars().all()
        
        # Score and rank assets
        scored_assets = []
        for asset in assets:
            score = await self._score_asset(asset, target_date)
            scored_assets.append((asset.id, score))
        
        scored_assets.sort(key=lambda x: x[1], reverse=True)
        featured_asset_ids = [a[0] for a in scored_assets[:max_assets]]
        
        # Get knowledge units for featured assets
        if featured_asset_ids:
            units_result = await db.execute(
                select(KnowledgeUnit)
                .where(KnowledgeUnit.source_asset_id.in_(featured_asset_ids))
                .order_by(KnowledgeUnit.importance_score.desc())
                .limit(max_knowledge_units)
            )
            featured_units = units_result.scalars().all()
            featured_unit_ids = [u.id for u in featured_units]
        else:
            featured_unit_ids = []
        
        # Get knowledge units that need review
        review_unit_ids = await self._get_review_recommendations(
            db, max_review_units
        )
        
        # Build metadata
        metadata = {
            "curated_at": datetime.now(timezone.utc).isoformat(),
            "weights": {
                "relevance": self.weights.relevance,
                "urgency": self.weights.urgency,
                "quality": self.weights.quality,
            },
            "total_assets_considered": len(assets),
            "asset_scores": {a[0]: round(a[1], 4) for a in scored_assets[:10]},
        }
        
        logger.info(
            f"Curated: {len(featured_asset_ids)} assets, "
            f"{len(featured_unit_ids)} units, "
            f"{len(review_unit_ids)} reviews"
        )
        
        return CurationResult(
            featured_assets=featured_asset_ids,
            featured_knowledge_units=featured_unit_ids,
            review_knowledge_units=review_unit_ids,
            metadata=metadata,
        )
    
    async def _score_asset(self, asset: Asset, target_date: date) -> float:
        """
        Calculate priority score for an asset.
        
        Args:
            asset: Asset to score
            target_date: Target date for scoring
            
        Returns:
            Priority score (0-1)
        """
        relevance = self._calculate_relevance(asset)
        urgency = self._calculate_urgency(asset, target_date)
        quality = self._calculate_quality(asset)
        
        score = (
            relevance * self.weights.relevance +
            urgency * self.weights.urgency +
            quality * self.weights.quality
        )
        
        return score
    
    def _calculate_relevance(self, asset: Asset) -> float:
        """
        Calculate relevance score based on user interests.
        
        For now, returns a baseline score.
        Future: Use user reading history and preferences.
        """
        # Base relevance score
        # TODO: Implement user preference matching
        return 0.5
    
    def _calculate_urgency(self, asset: Asset, target_date: date) -> float:
        """
        Calculate urgency score based on timing.
        
        - New assets get higher urgency
        - Recently processed assets get higher urgency
        """
        # Days since processed
        if asset.processed_at:
            days_since = (
                datetime.now(timezone.utc) - 
                asset.processed_at.replace(tzinfo=timezone.utc)
            ).days
        else:
            days_since = (
                datetime.now(timezone.utc) - 
                asset.created_at.replace(tzinfo=timezone.utc)
            ).days
        
        # Exponential decay: newer = higher urgency
        # Score 1.0 for today, decaying to ~0.1 after 30 days
        urgency = max(0.1, 1.0 - (days_since / 30))
        
        return urgency
    
    def _calculate_quality(self, asset: Asset) -> float:
        """
        Calculate quality score based on content attributes.
        
        Factors:
        - Citation count (for papers)
        - Knowledge unit count
        - Source type reliability
        """
        score = 0.5  # Base score
        
        metadata = asset.asset_metadata or {}
        
        # Citation bonus for papers
        citation_count = metadata.get("citation_count", 0)
        if citation_count > 0:
            # Log scale: 100 citations = +0.2, 1000 = +0.3
            import math
            citation_bonus = min(0.3, 0.1 * math.log10(citation_count + 1))
            score += citation_bonus
        
        # Knowledge unit density bonus
        unit_count = len(asset.knowledge_units) if asset.knowledge_units else 0
        if unit_count > 0:
            unit_bonus = min(0.2, unit_count * 0.02)
            score += unit_bonus
        
        return min(1.0, score)
    
    async def _get_review_recommendations(
        self,
        db: AsyncSession,
        max_units: int,
    ) -> list[str]:
        """
        Get knowledge units that need review based on spaced repetition.
        
        Uses a simple algorithm:
        - Review interval doubles each time
        - Max interval: 30 days
        """
        now = datetime.now(timezone.utc)
        
        # Get units that need review
        result = await db.execute(
            select(KnowledgeUnit)
            .where(KnowledgeUnit.embedding.is_not(None))
            .order_by(
                # Prioritize units that were last reviewed longest ago
                func.coalesce(
                    KnowledgeUnit.last_reviewed_at,
                    datetime(2000, 1, 1, tzinfo=timezone.utc)
                ).asc()
            )
            .limit(max_units * 3)  # Get more than needed for filtering
        )
        units = result.scalars().all()
        
        # Filter by spaced repetition schedule
        review_ids = []
        for unit in units:
            if unit.needs_review:
                review_ids.append(unit.id)
                if len(review_ids) >= max_units:
                    break
        
        return review_ids


def get_curator_agent(weights: PriorityWeights | None = None) -> CuratorAgent:
    """Factory function for creating curator agent."""
    return CuratorAgent(weights)
