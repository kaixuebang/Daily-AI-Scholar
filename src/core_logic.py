"""核心业务逻辑模块"""
from pathlib import Path
from typing import Optional, Dict, Any
import logging
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

from .db import PaperDAO, QueueDAO, SummaryDAO, DailyRunDAO, ConfigDAO
from .gemini_client import GeminiClient
from .semantic_scholar import SemanticScholarClient
from .utils import get_beijing_date, compute_sha256, sanitize_filename

logger = logging.getLogger(__name__)


class DailyAIScholarCore:
    """Daily AI Scholar 核心业务逻辑"""
    
    def __init__(self):
        self.config = ConfigDAO()
        self.paper_dao = PaperDAO()
        self.queue_dao = QueueDAO()
        self.summary_dao = SummaryDAO()
        self.daily_run_dao = DailyRunDAO()
        
        # 初始化客户端
        gemini_model = self.config.get('gemini_model', 'gemini-2.5-flash')
        self.gemini_client = GeminiClient(model=gemini_model)
        self.semantic_scholar_client = SemanticScholarClient()
    
    def select_and_summarize_paper(self, run_date: str = None, skip_idempotency_check: bool = False) -> Dict[str, Any]:
        """
        选文并生成总结（06:00 任务）
        
        Args:
            run_date: 运行日期（如果为 None，使用今天）
            skip_idempotency_check: 是否跳过幂等锁检查（手动执行时使用）
        
        Returns:
            执行结果字典
        """
        if run_date is None:
            run_date = get_beijing_date()
        
        # 幂等锁检查（手动执行时跳过）
        if not skip_idempotency_check:
            if not self.daily_run_dao.try_start(run_date):
                logger.warning(f"日期 {run_date} 已经运行过，跳过")
                return {'success': False, 'message': '今天已经运行过'}
        else:
            logger.info(f"手动执行模式：跳过幂等锁检查")
            # 手动执行时，如果记录已存在，先删除或更新状态
            existing_run = self.daily_run_dao.get_for_date(run_date)
            if existing_run:
                logger.info(f"发现已存在的运行记录，更新状态为 started")
                self.daily_run_dao.update(run_date=run_date, status='started')
            
            # 检查是否已存在当天的总结记录（避免 UNIQUE 约束冲突）
            existing_summary = self.summary_dao.get_for_date(run_date)
            if existing_summary:
                logger.warning(f"日期 {run_date} 已存在总结记录（ID: {existing_summary.get('id')}），将删除旧记录")
                # 删除旧的总结记录和文件
                deleted_summary = self.summary_dao.delete(existing_summary['id'])
                if deleted_summary:
                    # 删除相关文件
                    if deleted_summary.get('html_path'):
                        html_file = Path(deleted_summary['html_path'])
                        if html_file.exists():
                            html_file.unlink()
                            logger.info(f"已删除旧 HTML 文件: {html_file}")
                    if deleted_summary.get('md_path'):
                        md_file = Path(deleted_summary['md_path'])
                        if md_file.exists():
                            md_file.unlink()
                            logger.info(f"已删除旧 Markdown 文件: {md_file}")
        
        try:
            # 步骤 B：选文逻辑
            paper = self._select_paper(run_date)
            
            if not paper:
                self.daily_run_dao.update(
                    run_date=run_date,
                    status='failed',
                    message='未找到可处理的论文'
                )
                return {'success': False, 'message': '未找到可处理的论文'}
            
            paper_id = paper['id']
            selected_by = paper.get('selected_by', 'unknown')
            
            logger.info(f"选中论文: {paper['title']} (ID: {paper_id}, 来源: {selected_by})")
            
            # 更新运行记录
            self.daily_run_dao.update(
                run_date=run_date,
                selected_by=selected_by,
                paper_id=paper_id,
                status='processing'
            )
            
            # 更新论文状态
            self.paper_dao.update_status(paper_id, 'processing')
            
            # 步骤 C：AI 分析
            pdf_path = Path(paper['file_path'])
            if not pdf_path.exists():
                raise FileNotFoundError(f"PDF 文件不存在: {pdf_path}")
            
            summary_html = self.gemini_client.summarize_paper(pdf_path)
            
            # 保存总结（Gemini 现在直接输出 HTML）
            summaries_dir = Path("data/summaries")
            summaries_dir.mkdir(parents=True, exist_ok=True)
            
            # 保存 HTML 版本
            html_filename = f"{run_date}_{paper_id}.html"
            html_path = summaries_dir / html_filename
            html_path.write_text(summary_html, encoding='utf-8')
            
            # 也保存一个 Markdown 版本（从 HTML 提取纯文本，用于兼容）
            md_filename = f"{run_date}_{paper_id}.md"
            md_path = summaries_dir / md_filename
            # 简单提取文本内容（移除 HTML 标签）
            import re
            text_content = re.sub(r'<[^>]+>', '', summary_html)
            text_content = re.sub(r'\s+', ' ', text_content).strip()
            md_path.write_text(text_content, encoding='utf-8')
            
            # 写入数据库
            self.summary_dao.create({
                'paper_id': paper_id,
                'run_date': run_date,
                'md_path': str(md_path),  # 保留 md_path 字段用于兼容
                'html_path': str(html_path),  # 新增 html_path
                'model_name': self.gemini_client.model
            })
            
            # 更新状态
            self.paper_dao.update_status(paper_id, 'read')
            self.daily_run_dao.update(
                run_date=run_date,
                status='summarized',
                message=f'总结已生成: {md_path}'
            )
            
            logger.info(f"论文总结生成成功: {md_path}")
            
            return {
                'success': True,
                'paper_id': paper_id,
                'paper_title': paper['title'],
                'summary_path': str(md_path),
                'selected_by': selected_by
            }
        
        except Exception as e:
            logger.error(f"选文和总结过程失败: {e}", exc_info=True)
            self.daily_run_dao.update(
                run_date=run_date,
                status='failed',
                message=str(e)
            )
            return {'success': False, 'message': str(e)}
    
    def _select_paper(self, run_date: str) -> Optional[Dict[str, Any]]:
        """
        选择论文（按优先级：Queue -> Library -> External）
        
        Args:
            run_date: 运行日期
        
        Returns:
            论文字典（包含 selected_by 字段）
        """
        # 1. 检查 Queue
        queue_item = self.queue_dao.get_for_date(run_date)
        if queue_item:
            paper = dict(queue_item)
            paper['selected_by'] = 'queue'
            return paper
        
        # 2. 检查 Library（未读论文）
        paper = self.paper_dao.get_unread()
        if paper:
            paper['selected_by'] = 'library'
            return paper
        
        # 3. External：从 Semantic Scholar 获取
        logger.info("从 Semantic Scholar 获取论文...")
        keywords = self.config.get('keywords', 'LLM, Multi-modal')
        min_citations = int(self.config.get('min_citations', '50'))
        year_range = self.config.get('year_range', '2023-')
        only_open_access = self.config.get('only_open_access_pdf', 'true') == 'true'
        
        papers = self.semantic_scholar_client.search_papers(
            query=keywords,
            min_citations=min_citations,
            year_range=year_range,
            only_open_access=only_open_access,
            limit=5
        )
        
        # 尝试下载并入库第一篇有 PDF 的论文
        papers_dir = Path("data/papers")
        papers_dir.mkdir(parents=True, exist_ok=True)
        
        for paper_data in papers:
            pdf_info = paper_data.get('openAccessPdf')
            if not pdf_info or not pdf_info.get('url'):
                continue
            
            pdf_url = pdf_info['url']
            
            # 生成文件名
            title = paper_data.get('title', 'unknown')
            safe_title = sanitize_filename(title)
            filename = f"{safe_title}.pdf"
            file_path = papers_dir / filename
            
            # 检查是否已存在
            if file_path.exists():
                sha256 = compute_sha256(file_path)
                existing = self.paper_dao.get_by_sha256(sha256)
                if existing:
                    logger.info(f"论文已存在: {title}")
                    continue
            
            # 下载 PDF
            if self.semantic_scholar_client.download_pdf(pdf_url, file_path):
                # 计算 SHA256
                sha256 = compute_sha256(file_path)
                
                # 检查重复
                if self.paper_dao.get_by_sha256(sha256):
                    file_path.unlink()  # 删除重复文件
                    continue
                
                # 入库
                paper_id = self.paper_dao.create({
                    'title': title,
                    'paper_id': paper_data.get('paperId'),
                    'doi': paper_data.get('doi'),
                    'venue': paper_data.get('venue'),
                    'year': paper_data.get('year'),
                    'citation_count': paper_data.get('citationCount'),
                    'source': 'semantic_scholar',
                    'status': 'unread',
                    'filename': filename,
                    'file_path': str(file_path),
                    'sha256': sha256,
                    'pdf_url': pdf_url
                })
                
                logger.info(f"从 Semantic Scholar 下载并入库论文: {title} (ID: {paper_id})")
                
                # 返回新入库的论文
                paper = self.paper_dao.get_by_id(paper_id)
                if paper:
                    paper['selected_by'] = 'external'
                    return paper
        
        return None
    
    def send_daily_email(self, run_date: str = None, skip_idempotency_check: bool = False) -> Dict[str, Any]:
        """
        发送每日邮件（07:00 任务）
        
        Args:
            run_date: 运行日期（如果为 None，使用今天）
            skip_idempotency_check: 是否跳过幂等锁检查（手动执行时使用）
        
        Returns:
            执行结果字典
        """
        if run_date is None:
            run_date = get_beijing_date()
        
        if skip_idempotency_check:
            logger.info(f"手动执行模式：跳过幂等锁检查")
        
        try:
            # 获取当天的总结
            summary = self.summary_dao.get_for_date(run_date)
            if not summary:
                # 如果没有找到，尝试列出所有总结供用户选择
                all_summaries = self.summary_dao.list_all()
                if all_summaries:
                    available_dates = [s.get('run_date') for s in all_summaries]
                    logger.warning(f"日期 {run_date} 没有找到总结。可用的总结日期: {available_dates}")
                    return {
                        'success': False, 
                        'message': f'未找到日期 {run_date} 的总结。可用的总结日期: {", ".join(available_dates[:5])}'
                    }
                else:
                    logger.warning(f"日期 {run_date} 没有找到总结，且没有任何总结记录")
                    return {'success': False, 'message': '未找到当天的总结，请先执行选文和总结任务'}
            
            # 读取总结内容（优先使用 HTML，如果没有则使用 Markdown）
            summary_html = None
            html_path = summary.get('html_path')
            md_path = None
            
            # 先获取 md_path（用于错误提示）
            if summary.get('md_path'):
                md_path = Path(summary['md_path'])
            
            # 尝试读取 HTML 文件
            if html_path:
                html_path = Path(html_path)
                if html_path.exists():
                    summary_html = html_path.read_text(encoding='utf-8')
                    logger.info(f"成功读取 HTML 文件: {html_path}")
                else:
                    logger.warning(f"HTML 文件不存在: {html_path}，尝试使用 Markdown")
            
            # 如果没有 HTML，尝试读取 Markdown（兼容旧数据）
            if not summary_html:
                if md_path and md_path.exists():
                    # 如果是旧数据，尝试将其作为 HTML（可能是 Gemini 输出的 HTML 但保存为 .md）
                    content = md_path.read_text(encoding='utf-8')
                    if content.strip().startswith('<!DOCTYPE') or content.strip().startswith('<html'):
                        summary_html = content
                        logger.info(f"从 Markdown 文件读取到 HTML 内容: {md_path}")
                    else:
                        # 真正的 Markdown，需要转换（这种情况不应该发生，但保留兼容性）
                        logger.warning("检测到 Markdown 格式，但 Gemini 应该直接输出 HTML")
                        summary_html = content
                else:
                    error_msg = f'总结文件不存在'
                    if html_path:
                        error_msg += f': HTML文件 {html_path}'
                    if md_path:
                        error_msg += f', Markdown文件 {md_path}'
                    logger.error(error_msg)
                    return {'success': False, 'message': error_msg}
            
            if not summary_html:
                logger.error("无法读取总结内容")
                return {'success': False, 'message': '无法读取总结内容'}
            
            # 获取收件人邮箱
            email_to = self.config.get('email_to')
            if not email_to:
                logger.error("未配置收件人邮箱")
                return {'success': False, 'message': '未配置收件人邮箱'}
            
            # 获取论文信息以获取 PDF 路径
            paper = self.paper_dao.get_by_id(summary['paper_id'])
            pdf_path = None
            if paper and paper.get('file_path'):
                pdf_path = paper['file_path']
            
            # 发送邮件
            from .mailer import Mailer
            mailer = Mailer()
            
            paper_title = summary.get('title', '未知论文')
            subject = f"Daily AI Scholar - {run_date} - {paper_title}"
            
            mailer.send_summary_email(
                to_email=email_to,
                subject=subject,
                summary_html=summary_html,
                paper_title=paper_title,
                pdf_path=pdf_path
            )
            
            # 更新运行记录
            self.daily_run_dao.update(
                run_date=run_date,
                status='emailed',
                message=f'邮件已发送至 {email_to}'
            )
            
            logger.info(f"邮件发送成功: {run_date}")
            
            # 确定总结文件路径（用于返回信息）
            summary_file_path = str(html_path) if html_path and html_path.exists() else (str(md_path) if md_path else '未知')
            
            return {
                'success': True,
                'email_to': email_to,
                'summary_path': summary_file_path
            }
        
        except Exception as e:
            logger.error(f"邮件发送失败: {e}", exc_info=True)
            self.daily_run_dao.update(
                run_date=run_date,
                status='failed',
                message=f'邮件发送失败: {str(e)}'
            )
            return {'success': False, 'message': str(e)}

