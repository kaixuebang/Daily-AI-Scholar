"""
Daily AI Scholar v2.0 - Briefing Generator Task
Async task for generating and sending daily briefings.
"""
import logging
from datetime import date, datetime, timezone

from celery import shared_task

from app.config import settings
from app.database import get_db_context
from app.services.curator_agent import get_curator_agent
from app.services.gemini_client import get_gemini_client

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=2)
def generate_daily_briefing(self, target_date: str | None = None) -> dict:
    """
    Generate a daily briefing.
    
    This task:
    1. Uses CuratorAgent to select content
    2. Generates summary using Gemini
    3. Stores briefing in database
    
    Args:
        target_date: Target date in ISO format (YYYY-MM-DD)
        
    Returns:
        Generation result dictionary
    """
    import asyncio
    
    async def _generate():
        from uuid import uuid4
        
        from sqlalchemy import select
        
        from app.models.asset import Asset
        from app.models.daily_briefing import DailyBriefing
        from app.models.knowledge_unit import KnowledgeUnit
        
        # Parse target date
        if target_date:
            briefing_date = date.fromisoformat(target_date)
        else:
            briefing_date = date.today()
        
        async with get_db_context() as db:
            # Check for existing briefing
            result = await db.execute(
                select(DailyBriefing).where(
                    DailyBriefing.briefing_date == briefing_date
                )
            )
            existing = result.scalar_one_or_none()
            
            if existing:
                logger.warning(f"Briefing already exists for {briefing_date}")
                return {
                    "status": "skipped",
                    "message": f"Briefing already exists for {briefing_date}",
                    "briefing_id": existing.id,
                }
            
            logger.info(f"Generating briefing for {briefing_date}")
            
            # Use curator agent to select content
            curator = get_curator_agent()
            curation = await curator.curate_for_date(db, briefing_date)
            
            # Get featured content details for summary
            featured_assets = []
            if curation.featured_assets:
                result = await db.execute(
                    select(Asset).where(Asset.id.in_(curation.featured_assets))
                )
                featured_assets = result.scalars().all()
            
            featured_units = []
            if curation.featured_knowledge_units:
                result = await db.execute(
                    select(KnowledgeUnit).where(
                        KnowledgeUnit.id.in_(curation.featured_knowledge_units)
                    )
                )
                featured_units = result.scalars().all()
            
            # Generate summary using Gemini
            gemini = get_gemini_client()
            
            # Build content for summarization
            content_parts = []
            
            if featured_assets:
                content_parts.append("## 今日推荐资源\n")
                for asset in featured_assets:
                    content_parts.append(f"- **{asset.title}** ({asset.type.value})")
            
            if featured_units:
                content_parts.append("\n## 重点知识点\n")
                for unit in featured_units:
                    content_parts.append(f"- **{unit.concept_name}**: {unit.definition[:200]}...")
            
            content_for_summary = "\n".join(content_parts)
            
            # Generate title and summary
            title = f"📚 {briefing_date.strftime('%Y年%m月%d日')} 学习简报"
            
            if content_for_summary:
                summary_prompt = f"""请为以下内容生成一份简洁的每日学习简报。

{content_for_summary}

要求：
1. 开头用一句话总结今日主题
2. 列出重点学习内容
3. 给出学习建议
4. 使用 Markdown 格式
5. 保持简洁，控制在 500 字以内
"""
                summary_md = await gemini.generate_content(
                    summary_prompt,
                    temperature=0.5,
                )
            else:
                summary_md = """## 今日暂无新内容

目前没有新的资源或知识点需要学习。您可以：

1. 复习之前学过的内容
2. 上传新的学习资料
3. 休息一下，明天继续！

保持学习的节奏，持续进步 🚀
"""
            
            # Convert to HTML (simple conversion)
            import markdown
            summary_html = markdown.markdown(summary_md)
            
            # Create briefing record
            briefing = DailyBriefing(
                id=str(uuid4()),
                briefing_date=briefing_date,
                title=title,
                summary_md=summary_md,
                summary_html=summary_html,
                featured_assets=curation.featured_assets,
                featured_knowledge_units=curation.featured_knowledge_units,
                review_knowledge_units=curation.review_knowledge_units,
                curator_metadata=curation.metadata,
                status="generated",
            )
            
            db.add(briefing)
            await db.commit()
            
            logger.info(f"Briefing generated: {briefing.id}")
            
            return {
                "status": "success",
                "briefing_id": briefing.id,
                "date": briefing_date.isoformat(),
                "featured_assets": len(curation.featured_assets),
                "featured_units": len(curation.featured_knowledge_units),
                "review_units": len(curation.review_knowledge_units),
            }
    
    try:
        return asyncio.run(_generate())
    except Exception as e:
        logger.exception(f"Briefing generation failed: {e}")
        raise self.retry(exc=e)


@shared_task(bind=True, max_retries=3)
def send_daily_email(self, briefing_id: str | None = None) -> dict:
    """
    Send daily briefing via email.
    
    Args:
        briefing_id: Optional specific briefing ID to send
        
    Returns:
        Send result dictionary
    """
    import asyncio
    
    async def _send():
        from sqlalchemy import select
        
        from app.models.daily_briefing import DailyBriefing
        
        async with get_db_context() as db:
            # Get briefing
            if briefing_id:
                result = await db.execute(
                    select(DailyBriefing).where(DailyBriefing.id == briefing_id)
                )
            else:
                # Get today's briefing
                result = await db.execute(
                    select(DailyBriefing).where(
                        DailyBriefing.briefing_date == date.today()
                    )
                )
            
            briefing = result.scalar_one_or_none()
            
            if not briefing:
                logger.warning("No briefing found to send")
                return {"status": "skipped", "message": "No briefing found"}
            
            if briefing.is_sent:
                logger.warning(f"Briefing {briefing.id} already sent")
                return {"status": "skipped", "message": "Already sent"}
            
            # Check email configuration
            if not settings.gmail_user or not settings.gmail_password.get_secret_value():
                logger.warning("Email not configured")
                return {"status": "skipped", "message": "Email not configured"}
            
            # Send email
            try:
                import aiosmtplib
                from email.mime.multipart import MIMEMultipart
                from email.mime.text import MIMEText
                
                msg = MIMEMultipart("alternative")
                msg["Subject"] = briefing.title
                msg["From"] = settings.gmail_user
                msg["To"] = settings.gmail_user  # Send to self by default
                
                # Add parts
                msg.attach(MIMEText(briefing.summary_md, "plain", "utf-8"))
                if briefing.summary_html:
                    msg.attach(MIMEText(briefing.summary_html, "html", "utf-8"))
                
                # Send via Gmail SMTP
                await aiosmtplib.send(
                    msg,
                    hostname="smtp.gmail.com",
                    port=587,
                    start_tls=True,
                    username=settings.gmail_user,
                    password=settings.gmail_password.get_secret_value(),
                )
                
                # Update briefing
                briefing.email_sent_at = datetime.now(timezone.utc)
                briefing.email_recipient = settings.gmail_user
                briefing.status = "sent"
                await db.commit()
                
                logger.info(f"Email sent for briefing {briefing.id}")
                
                return {
                    "status": "success",
                    "briefing_id": briefing.id,
                    "recipient": settings.gmail_user,
                }
                
            except Exception as e:
                logger.exception(f"Failed to send email: {e}")
                briefing.status = "failed"
                await db.commit()
                raise self.retry(exc=e)
    
    return asyncio.run(_send())


@shared_task
def cleanup_old_briefings(days: int = 90) -> dict:
    """
    Clean up old briefings to save space.
    
    Args:
        days: Number of days to keep
        
    Returns:
        Cleanup result
    """
    import asyncio
    from datetime import timedelta
    
    async def _cleanup():
        from sqlalchemy import delete
        
        from app.models.daily_briefing import DailyBriefing
        
        cutoff = date.today() - timedelta(days=days)
        
        async with get_db_context() as db:
            result = await db.execute(
                delete(DailyBriefing).where(DailyBriefing.briefing_date < cutoff)
            )
            deleted = result.rowcount
            await db.commit()
            
            return {
                "status": "success",
                "deleted": deleted,
                "cutoff_date": cutoff.isoformat(),
            }
    
    return asyncio.run(_cleanup())
