"""
Daily AI Scholar v2.0 - Chat API Routes
RAG-based chat with knowledge base.
"""
import logging
from typing import Annotated, AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db

logger = logging.getLogger(__name__)
router = APIRouter()


# =============================================================================
# Schemas
# =============================================================================


class ChatMessage(BaseModel):
    """Schema for a chat message."""

    role: str = Field(..., description="Message role: user or assistant")
    content: str = Field(..., description="Message content")


class ChatRequest(BaseModel):
    """Schema for chat request."""

    message: str = Field(..., min_length=1, description="User message")
    history: list[ChatMessage] = Field(default_factory=list, description="Conversation history")
    use_rag: bool = Field(default=True, description="Whether to use RAG for context")
    top_k: int = Field(default=5, ge=1, le=20, description="Number of context documents")


class ChatResponse(BaseModel):
    """Schema for chat response."""

    message: str = Field(..., description="Assistant response")
    sources: list[dict] = Field(default_factory=list, description="Source references")


# =============================================================================
# Routes
# =============================================================================


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ChatResponse:
    """
    Chat with the knowledge base using RAG.
    
    This endpoint:
    1. Retrieves relevant knowledge units based on the query
    2. Builds a context-aware prompt
    3. Generates a response using Gemini
    4. Returns the response with source citations
    """
    from app.services.gemini_client import get_gemini_client
    
    gemini = get_gemini_client()
    sources = []
    context = ""
    
    # Retrieve relevant context using RAG
    if request.use_rag:
        try:
            # Generate query embedding
            query_embedding = await gemini.embed_text(request.message)
            
            # Search for relevant knowledge units
            from app.models.knowledge_unit import KnowledgeUnit
            from app.models.asset import Asset
            from sqlalchemy import select
            
            # Vector similarity search
            query = (
                select(
                    KnowledgeUnit,
                    (1 - KnowledgeUnit.embedding.cosine_distance(query_embedding)).label("similarity"),
                )
                .where(KnowledgeUnit.embedding.is_not(None))
                .order_by("similarity")
                .limit(request.top_k)
            )
            
            result = await db.execute(query)
            rows = result.all()
            
            # Build context from retrieved knowledge
            context_parts = []
            for unit, similarity in rows:
                if similarity > 0.5:  # Only include relevant results
                    context_parts.append(f"**{unit.concept_name}**: {unit.definition}")
                    
                    # Get source asset title
                    asset_result = await db.execute(
                        select(Asset.title).where(Asset.id == unit.source_asset_id)
                    )
                    asset_title = asset_result.scalar_one_or_none()
                    
                    sources.append({
                        "id": unit.id,
                        "concept": unit.concept_name,
                        "source_asset": asset_title,
                        "similarity": round(float(similarity), 3),
                    })
            
            if context_parts:
                context = "\n\n".join(context_parts)
        except Exception as e:
            logger.warning(f"RAG retrieval failed: {e}")
            # Continue without context
    
    # Build the prompt
    system_prompt = """你是一个学术知识助手，专门帮助用户理解和学习学术内容。
你的知识来源于用户上传的论文、教材和讲义。请基于提供的上下文信息回答问题。
如果上下文中没有相关信息，请诚实地说明你不知道，不要编造答案。
回答时请使用中文，并在适当的地方引用来源。"""

    if context:
        user_prompt = f"""以下是与问题相关的知识内容：

{context}

---

用户问题：{request.message}

请基于上述内容回答用户的问题。"""
    else:
        user_prompt = request.message
    
    # Build message history
    messages = [{"role": "user", "content": system_prompt}]
    
    for msg in request.history[-10:]:  # Limit history to last 10 messages
        messages.append({"role": msg.role, "content": msg.content})
    
    messages.append({"role": "user", "content": user_prompt})
    
    # Generate response
    try:
        response = await gemini.chat(messages)
    except Exception as e:
        logger.exception("Chat generation failed")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate response: {str(e)}",
        ) from e
    
    return ChatResponse(
        message=response,
        sources=sources,
    )


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StreamingResponse:
    """
    Stream chat response using Server-Sent Events.
    
    Returns a streaming response for real-time chat experience.
    """
    
    async def generate() -> AsyncGenerator[str, None]:
        from app.services.gemini_client import get_gemini_client
        
        gemini = get_gemini_client()
        
        # For streaming, we'll use a simplified approach
        # In production, you'd want to stream the actual LLM response
        
        try:
            # Generate embedding and search (same as above)
            context = ""
            if request.use_rag:
                try:
                    query_embedding = await gemini.embed_text(request.message)
                    
                    from app.models.knowledge_unit import KnowledgeUnit
                    from sqlalchemy import select
                    
                    async with db.begin():
                        query = (
                            select(KnowledgeUnit)
                            .where(KnowledgeUnit.embedding.is_not(None))
                            .order_by(
                                KnowledgeUnit.embedding.cosine_distance(query_embedding)
                            )
                            .limit(request.top_k)
                        )
                        result = await db.execute(query)
                        units = result.scalars().all()
                        
                        context_parts = [
                            f"**{u.concept_name}**: {u.definition}" for u in units
                        ]
                        context = "\n\n".join(context_parts)
                except Exception:
                    pass
            
            # Build prompt
            if context:
                prompt = f"基于以下知识：\n\n{context}\n\n回答：{request.message}"
            else:
                prompt = request.message
            
            # Stream response
            async for chunk in gemini.chat_stream(prompt):
                yield f"data: {chunk}\n\n"
            
            yield "data: [DONE]\n\n"
            
        except Exception as e:
            yield f"data: Error: {str(e)}\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )
