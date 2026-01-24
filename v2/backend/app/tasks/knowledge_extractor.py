"""
Daily AI Scholar v2.0 - Knowledge Extractor Task
Async task for extracting knowledge units from documents.
"""
import logging

from celery import shared_task

from app.config import settings
from app.database import get_db_context
from app.services.gemini_client import get_gemini_client

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=120)
def extract_knowledge_units(self, asset_id: str, content: str) -> dict:
    """
    Extract knowledge units from document content using Gemini.
    
    This task:
    1. Splits content into chunks
    2. Extracts knowledge units using Gemini
    3. Generates embeddings for each unit
    4. Stores units in database
    
    Args:
        asset_id: UUID of the source asset
        content: Extracted text content
        
    Returns:
        Extraction result dictionary
    """
    import asyncio
    
    async def _extract():
        from sqlalchemy import select
        from uuid import uuid4
        
        from app.models.asset import Asset
        from app.models.knowledge_unit import KnowledgeUnit
        
        async with get_db_context() as db:
            # Verify asset exists
            result = await db.execute(select(Asset).where(Asset.id == asset_id))
            asset = result.scalar_one_or_none()
            
            if not asset:
                logger.error(f"Asset not found: {asset_id}")
                return {"status": "error", "message": "Asset not found"}
            
            logger.info(f"Extracting knowledge units from: {asset_id}")
            
            gemini = get_gemini_client()
            
            # Split content into chunks (Gemini has token limits)
            chunks = _split_content(content, max_chars=10000)
            logger.info(f"Split into {len(chunks)} chunks")
            
            all_units = []
            
            for i, chunk in enumerate(chunks):
                try:
                    # Extract knowledge units using Gemini
                    units_data = await gemini.extract_knowledge_units(
                        chunk,
                        source_type=asset.type.value,
                    )
                    
                    logger.info(f"Chunk {i + 1}: Found {len(units_data)} knowledge units")
                    
                    for unit_data in units_data:
                        # Generate embedding
                        definition = unit_data.get("definition", "")
                        concept = unit_data.get("concept_name", "")
                        
                        try:
                            embedding = await gemini.embed_text(
                                f"{concept}: {definition}"
                            )
                        except Exception as e:
                            logger.warning(f"Failed to generate embedding: {e}")
                            embedding = None
                        
                        # Create knowledge unit
                        importance = unit_data.get("importance", 3) / 5  # Normalize to 0-1
                        
                        unit = KnowledgeUnit(
                            id=str(uuid4()),
                            source_asset_id=asset_id,
                            concept_name=concept[:500],  # Truncate if needed
                            definition=definition,
                            context=chunk[:1000] if len(chunk) > 1000 else chunk,
                            importance_score=importance,
                            quality_score=0.5,  # Default quality
                            embedding=embedding,
                        )
                        
                        db.add(unit)
                        all_units.append(unit.id)
                
                except Exception as e:
                    logger.exception(f"Failed to extract from chunk {i + 1}: {e}")
                    continue
            
            await db.commit()
            
            logger.info(f"Extracted {len(all_units)} knowledge units from {asset_id}")
            
            return {
                "status": "success",
                "asset_id": asset_id,
                "units_extracted": len(all_units),
                "chunks_processed": len(chunks),
            }
    
    try:
        return asyncio.run(_extract())
    except Exception as e:
        logger.exception(f"Knowledge extraction failed: {e}")
        raise self.retry(exc=e)


def _split_content(content: str, max_chars: int = 10000) -> list[str]:
    """
    Split content into chunks for processing.
    
    Tries to split at natural boundaries (paragraphs, pages).
    
    Args:
        content: Full document content
        max_chars: Maximum characters per chunk
        
    Returns:
        List of content chunks
    """
    if len(content) <= max_chars:
        return [content]
    
    chunks = []
    current_chunk = ""
    
    # Split by page markers first
    pages = content.split("=== Page ")
    
    for page in pages:
        if not page.strip():
            continue
        
        page_text = "=== Page " + page if not page.startswith("===") else page
        
        if len(current_chunk) + len(page_text) <= max_chars:
            current_chunk += page_text + "\n\n"
        else:
            if current_chunk:
                chunks.append(current_chunk.strip())
            
            # If page itself is too long, split by paragraphs
            if len(page_text) > max_chars:
                paragraphs = page_text.split("\n\n")
                current_chunk = ""
                
                for para in paragraphs:
                    if len(current_chunk) + len(para) <= max_chars:
                        current_chunk += para + "\n\n"
                    else:
                        if current_chunk:
                            chunks.append(current_chunk.strip())
                        current_chunk = para + "\n\n"
            else:
                current_chunk = page_text + "\n\n"
    
    if current_chunk:
        chunks.append(current_chunk.strip())
    
    return chunks


@shared_task(bind=True)
def regenerate_embeddings(self, asset_id: str | None = None) -> dict:
    """
    Regenerate embeddings for knowledge units.
    
    Args:
        asset_id: Optional asset ID to limit regeneration
        
    Returns:
        Result summary
    """
    import asyncio
    
    async def _regenerate():
        from sqlalchemy import select
        
        from app.models.knowledge_unit import KnowledgeUnit
        
        async with get_db_context() as db:
            query = select(KnowledgeUnit)
            
            if asset_id:
                query = query.where(KnowledgeUnit.source_asset_id == asset_id)
            
            result = await db.execute(query)
            units = result.scalars().all()
            
            gemini = get_gemini_client()
            updated = 0
            
            for unit in units:
                try:
                    embedding = await gemini.embed_text(
                        f"{unit.concept_name}: {unit.definition}"
                    )
                    unit.embedding = embedding
                    updated += 1
                except Exception as e:
                    logger.warning(f"Failed to regenerate embedding for {unit.id}: {e}")
            
            await db.commit()
            
            return {
                "status": "success",
                "total_units": len(units),
                "updated": updated,
            }
    
    return asyncio.run(_regenerate())
