"""
Daily AI Scholar v2.0 - Assets API Routes
CRUD operations for knowledge assets.
"""
import hashlib
import logging
import os
from datetime import datetime
from typing import Annotated
from uuid import uuid4

import aiofiles
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models.asset import Asset, AssetStatus
from app.models.asset import AssetType as AssetTypeModel
from app.schemas.asset import (
    AssetCreate,
    AssetListResponse,
    AssetResponse,
    AssetType,
    AssetUpdate,
    AssetUploadResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# =============================================================================
# Helper Functions
# =============================================================================


async def compute_file_checksum(file: UploadFile) -> str:
    """Compute SHA256 checksum of uploaded file."""
    sha256_hash = hashlib.sha256()
    await file.seek(0)
    while chunk := await file.read(8192):
        sha256_hash.update(chunk)
    await file.seek(0)
    return sha256_hash.hexdigest()


async def save_uploaded_file(file: UploadFile, asset_id: str) -> str:
    """Save uploaded file to storage and return path."""
    # Create directory structure
    upload_dir = os.path.join(settings.uploads_dir, asset_id[:2], asset_id[2:4])
    os.makedirs(upload_dir, exist_ok=True)
    
    # Generate filename
    _, ext = os.path.splitext(file.filename or "file")
    filename = f"{asset_id}{ext}"
    filepath = os.path.join(upload_dir, filename)
    
    # Save file
    await file.seek(0)
    async with aiofiles.open(filepath, "wb") as f:
        while chunk := await file.read(1024 * 1024):  # 1MB chunks
            await f.write(chunk)
    
    return filepath


# =============================================================================
# Routes
# =============================================================================


@router.get("", response_model=AssetListResponse)
async def list_assets(
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page"),
    type: AssetType | None = Query(default=None, description="Filter by asset type"),
    status: str | None = Query(default=None, description="Filter by status"),
    search: str | None = Query(default=None, description="Search in title"),
) -> AssetListResponse:
    """
    List all assets with pagination and filtering.
    """
    # Build query
    query = select(Asset)
    count_query = select(func.count(Asset.id))
    
    # Apply filters
    if type:
        query = query.where(Asset.type == AssetTypeModel(type.value))
        count_query = count_query.where(Asset.type == AssetTypeModel(type.value))
    
    if status:
        query = query.where(Asset.status == AssetStatus(status))
        count_query = count_query.where(Asset.status == AssetStatus(status))
    
    if search:
        query = query.where(Asset.title.ilike(f"%{search}%"))
        count_query = count_query.where(Asset.title.ilike(f"%{search}%"))
    
    # Get total count
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0
    
    # Apply pagination
    offset = (page - 1) * page_size
    query = query.order_by(Asset.created_at.desc()).offset(offset).limit(page_size)
    
    # Execute query
    result = await db.execute(query)
    assets = result.scalars().all()
    
    # Calculate pages
    pages = (total + page_size - 1) // page_size if total > 0 else 1
    
    return AssetListResponse(
        items=[AssetResponse.model_validate(a) for a in assets],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.post("/upload", response_model=AssetUploadResponse)
async def upload_asset(
    db: Annotated[AsyncSession, Depends(get_db)],
    file: UploadFile = File(..., description="File to upload"),
    title: str = Form(..., description="Asset title"),
    type: AssetType = Form(..., description="Asset type"),
    description: str | None = Form(default=None, description="Asset description"),
) -> AssetUploadResponse:
    """
    Upload a new asset (PDF, audio, video, etc.).
    
    This endpoint:
    1. Saves the file to storage
    2. Creates an asset record with PENDING status
    3. Triggers async processing task
    """
    # Validate file size
    if file.size and file.size > settings.max_upload_size_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size: {settings.max_upload_size_mb}MB",
        )
    
    # Compute checksum
    checksum = await compute_file_checksum(file)
    
    # Check for duplicate
    existing = await db.execute(select(Asset).where(Asset.checksum == checksum))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail="A file with the same content already exists",
        )
    
    # Generate asset ID
    asset_id = str(uuid4())
    
    # Save file
    try:
        storage_path = await save_uploaded_file(file, asset_id)
    except Exception as e:
        logger.exception("Failed to save file")
        raise HTTPException(status_code=500, detail="Failed to save file") from e
    
    # Create asset record
    asset = Asset(
        id=asset_id,
        title=title,
        description=description,
        type=AssetTypeModel(type.value),
        status=AssetStatus.PENDING,
        original_filename=file.filename or "unknown",
        storage_path=storage_path,
        file_size=file.size or 0,
        mime_type=file.content_type or "application/octet-stream",
        checksum=checksum,
    )
    
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    
    # TODO: Trigger async processing task
    # from app.tasks.pdf_processor import process_asset
    # process_asset.delay(asset_id)
    
    logger.info(f"Asset uploaded: {asset_id} - {title}")
    
    return AssetUploadResponse(
        id=asset.id,
        title=asset.title,
        status=AssetStatus(asset.status.value),
        message="Asset uploaded successfully. Processing will begin shortly.",
    )


@router.get("/{asset_id}", response_model=AssetResponse)
async def get_asset(
    asset_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AssetResponse:
    """
    Get a single asset by ID.
    """
    result = await db.execute(select(Asset).where(Asset.id == asset_id))
    asset = result.scalar_one_or_none()
    
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    return AssetResponse.model_validate(asset)


@router.patch("/{asset_id}", response_model=AssetResponse)
async def update_asset(
    asset_id: str,
    update_data: AssetUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AssetResponse:
    """
    Update an asset's metadata.
    """
    result = await db.execute(select(Asset).where(Asset.id == asset_id))
    asset = result.scalar_one_or_none()
    
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    # Apply updates
    update_dict = update_data.model_dump(exclude_unset=True)
    for field, value in update_dict.items():
        setattr(asset, field, value)
    
    asset.updated_at = datetime.now()
    await db.commit()
    await db.refresh(asset)
    
    return AssetResponse.model_validate(asset)


@router.delete("/{asset_id}")
async def delete_asset(
    asset_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, str]:
    """
    Delete an asset and its associated files.
    """
    result = await db.execute(select(Asset).where(Asset.id == asset_id))
    asset = result.scalar_one_or_none()
    
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    # Delete file from storage
    if os.path.exists(asset.storage_path):
        try:
            os.remove(asset.storage_path)
        except Exception as e:
            logger.warning(f"Failed to delete file {asset.storage_path}: {e}")
    
    # Delete from database (cascades to knowledge_units)
    await db.delete(asset)
    await db.commit()
    
    logger.info(f"Asset deleted: {asset_id}")
    
    return {"message": "Asset deleted successfully"}


@router.post("/{asset_id}/reprocess")
async def reprocess_asset(
    asset_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, str]:
    """
    Trigger reprocessing of an asset.
    """
    result = await db.execute(select(Asset).where(Asset.id == asset_id))
    asset = result.scalar_one_or_none()
    
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    # Reset status
    asset.status = AssetStatus.PENDING
    asset.error_message = None
    asset.processed_at = None
    await db.commit()
    
    # TODO: Trigger async processing task
    # from app.tasks.pdf_processor import process_asset
    # process_asset.delay(asset_id)
    
    return {"message": "Asset reprocessing triggered"}
