"""
Daily AI Scholar v2.0 - PDF Processor Task
Async task for processing uploaded PDF files.
"""
import logging
from datetime import datetime, timezone

from celery import shared_task

from app.config import settings
from app.database import get_db_context
from app.models.asset import Asset, AssetStatus

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def process_asset(self, asset_id: str) -> dict:
    """
    Process an uploaded asset (PDF, audio, video).
    
    This task:
    1. Updates status to PROCESSING
    2. Extracts text content from PDF
    3. Extracts metadata (title, authors, etc.)
    4. Triggers knowledge extraction task
    5. Updates status to READY or FAILED
    
    Args:
        asset_id: UUID of the asset to process
        
    Returns:
        Processing result dictionary
    """
    import asyncio
    
    async def _process():
        async with get_db_context() as db:
            # Get asset
            from sqlalchemy import select
            result = await db.execute(select(Asset).where(Asset.id == asset_id))
            asset = result.scalar_one_or_none()
            
            if not asset:
                logger.error(f"Asset not found: {asset_id}")
                return {"status": "error", "message": "Asset not found"}
            
            logger.info(f"Processing asset: {asset_id} - {asset.title}")
            
            # Update status
            asset.status = AssetStatus.PROCESSING
            await db.commit()
            
            try:
                # Extract content based on type
                if asset.mime_type == "application/pdf":
                    content, metadata = await _process_pdf(asset.storage_path)
                else:
                    # Placeholder for other file types
                    content = ""
                    metadata = {}
                
                # Update asset metadata
                asset.asset_metadata = {**asset.asset_metadata, **metadata}
                
                # Trigger knowledge extraction
                if content:
                    # Import here to avoid circular imports
                    from app.tasks.knowledge_extractor import extract_knowledge_units
                    extract_knowledge_units.delay(asset_id, content)
                
                # Update status
                asset.status = AssetStatus.READY
                asset.processed_at = datetime.now(timezone.utc)
                await db.commit()
                
                logger.info(f"Asset processed successfully: {asset_id}")
                return {
                    "status": "success",
                    "asset_id": asset_id,
                    "content_length": len(content),
                    "metadata": metadata,
                }
                
            except Exception as e:
                logger.exception(f"Failed to process asset: {asset_id}")
                asset.status = AssetStatus.FAILED
                asset.error_message = str(e)
                await db.commit()
                
                # Retry on failure
                raise self.retry(exc=e)
    
    return asyncio.run(_process())


async def _process_pdf(file_path: str) -> tuple[str, dict]:
    """
    Extract text and metadata from PDF file.
    
    Args:
        file_path: Path to PDF file
        
    Returns:
        Tuple of (extracted_text, metadata_dict)
    """
    import pdfplumber
    
    text_parts = []
    metadata = {}
    
    try:
        with pdfplumber.open(file_path) as pdf:
            # Extract metadata
            if pdf.metadata:
                metadata = {
                    "pdf_title": pdf.metadata.get("Title"),
                    "pdf_author": pdf.metadata.get("Author"),
                    "pdf_creator": pdf.metadata.get("Creator"),
                    "pdf_producer": pdf.metadata.get("Producer"),
                    "page_count": len(pdf.pages),
                }
            
            # Extract text from each page
            for i, page in enumerate(pdf.pages):
                try:
                    text = page.extract_text()
                    if text:
                        text_parts.append(f"=== Page {i + 1} ===\n{text}")
                except Exception as e:
                    logger.warning(f"Failed to extract text from page {i + 1}: {e}")
    
    except Exception as e:
        logger.exception(f"Failed to process PDF: {file_path}")
        raise
    
    return "\n\n".join(text_parts), metadata


@shared_task(bind=True)
def reprocess_failed_assets(self) -> dict:
    """
    Reprocess all failed assets.
    
    Returns:
        Summary of reprocessed assets
    """
    import asyncio
    
    async def _reprocess():
        async with get_db_context() as db:
            from sqlalchemy import select
            
            result = await db.execute(
                select(Asset).where(Asset.status == AssetStatus.FAILED)
            )
            failed_assets = result.scalars().all()
            
            reprocessed = []
            for asset in failed_assets:
                asset.status = AssetStatus.PENDING
                asset.error_message = None
                reprocessed.append(asset.id)
                
                # Trigger reprocessing
                process_asset.delay(asset.id)
            
            await db.commit()
            
            return {
                "status": "success",
                "reprocessed_count": len(reprocessed),
                "asset_ids": reprocessed,
            }
    
    return asyncio.run(_reprocess())
