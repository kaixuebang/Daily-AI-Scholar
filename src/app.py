"""Streamlit Web 应用入口"""
import streamlit as st
from pathlib import Path
import sys
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.db import PaperDAO, QueueDAO, SummaryDAO, DailyRunDAO, ConfigDAO, get_connection
from src.utils import sanitize_filename, compute_sha256, get_beijing_date
from src.core_logic import DailyAIScholarCore

st.set_page_config(
    page_title="Daily AI Scholar",
    page_icon="📚",
    layout="wide"
)

# 初始化
paper_dao = PaperDAO()
queue_dao = QueueDAO()
summary_dao = SummaryDAO()
daily_run_dao = DailyRunDAO()
config_dao = ConfigDAO()


def main():
    st.title("📚 Daily AI Scholar")
    st.markdown("---")
    
    # 侧边栏导航
    page = st.sidebar.selectbox(
        "导航",
        ["📄 论文库", "📋 阅读队列", "📧 历史总结", "⚙️ 配置", "🔧 手动执行"]
    )
    
    if page == "📄 论文库":
        show_papers_page()
    elif page == "📋 阅读队列":
        show_queue_page()
    elif page == "📧 历史总结":
        show_summaries_page()
    elif page == "⚙️ 配置":
        show_config_page()
    elif page == "🔧 手动执行":
        show_manual_execution_page()


def show_papers_page():
    """论文库页面"""
    st.header("📄 论文库")
    
    # 上传论文
    st.subheader("上传新论文")
    uploaded_file = st.file_uploader("选择 PDF 文件", type=["pdf"])
    
    if uploaded_file is not None:
        if st.button("上传"):
            try:
                # 保存文件
                papers_dir = Path("data/papers")
                papers_dir.mkdir(parents=True, exist_ok=True)
                
                filename = sanitize_filename(uploaded_file.name)
                file_path = papers_dir / filename
                
                # 检查是否已存在
                if file_path.exists():
                    sha256 = compute_sha256(file_path)
                    existing = paper_dao.get_by_sha256(sha256)
                    if existing:
                        st.warning(f"论文已存在: {existing['title']}")
                        return
                
                # 保存文件
                file_path.write_bytes(uploaded_file.read())
                
                # 计算 SHA256
                sha256 = compute_sha256(file_path)
                
                # 检查重复
                if paper_dao.get_by_sha256(sha256):
                    file_path.unlink()
                    st.warning("论文已存在（SHA256 重复）")
                    return
                
                # 入库
                paper_id = paper_dao.create({
                    'title': filename.replace('.pdf', ''),
                    'source': 'upload',
                    'status': 'unread',
                    'filename': filename,
                    'file_path': str(file_path),
                    'sha256': sha256
                })
                
                st.success(f"论文上传成功！ID: {paper_id}")
                st.rerun()
            
            except Exception as e:
                st.error(f"上传失败: {e}")
    
    st.markdown("---")
    
    # 论文列表
    st.subheader("论文列表")
    
    # 状态筛选
    status_filter = st.selectbox(
        "筛选状态",
        ["全部", "unread", "processing", "read", "failed"]
    )
    
    # 查询论文
    with get_connection() as conn:
        if status_filter == "全部":
            cursor = conn.execute("SELECT * FROM papers ORDER BY added_at DESC")
        else:
            cursor = conn.execute(
                "SELECT * FROM papers WHERE status = ? ORDER BY added_at DESC",
                (status_filter,)
            )
        papers = [dict(row) for row in cursor.fetchall()]
    
    if papers:
        for paper in papers:
            col1, col2 = st.columns([5, 1])
            with col1:
                with st.expander(f"{paper['title']} ({paper['status']})", expanded=False):
                    col_info1, col_info2 = st.columns(2)
                    with col_info1:
                        st.write(f"**ID:** {paper['id']}")
                        st.write(f"**来源:** {paper['source']}")
                        st.write(f"**状态:** {paper['status']}")
                        st.write(f"**文件名:** {paper['filename']}")
                    with col_info2:
                        st.write(f"**添加时间:** {paper['added_at']}")
                        if paper['read_at']:
                            st.write(f"**阅读时间:** {paper['read_at']}")
                        if paper['citation_count']:
                            st.write(f"**引用数:** {paper['citation_count']}")
                    
                    # 添加到队列按钮
                    if paper['status'] == 'unread':
                        target_date = st.date_input(
                            f"选择日期（论文 ID: {paper['id']}）",
                            key=f"date_{paper['id']}"
                        )
                        if st.button(f"添加到队列", key=f"add_{paper['id']}"):
                            try:
                                queue_dao.create(str(target_date), paper['id'])
                                st.success(f"已添加到 {target_date} 的队列")
                                st.rerun()
                            except Exception as e:
                                st.error(f"添加失败: {e}")
            
            with col2:
                # 检查是否有总结或队列引用
                from src.db import SummaryDAO
                summary_dao = SummaryDAO()
                summaries = summary_dao.list_all()
                related_summaries = [s for s in summaries if s.get('paper_id') == paper['id']]
                queue_items = queue_dao.list_all()
                related_queues = [q for q in queue_items if q.get('paper_id') == paper['id']]
                
                if related_summaries or related_queues:
                    st.caption(f"⚠️ {len(related_summaries)} 总结\n{len(related_queues)} 队列")
                
                # 使用 session_state 来管理删除确认
                delete_key = f"delete_paper_{paper['id']}"
                if delete_key not in st.session_state:
                    st.session_state[delete_key] = False
                
                if not st.session_state[delete_key]:
                    if st.button("🗑️ 删除", key=f"del_paper_{paper['id']}", type="secondary"):
                        if related_summaries or related_queues:
                            st.session_state[delete_key] = True
                            st.rerun()
                        else:
                            # 没有引用，直接删除
                            try:
                                deleted_paper = paper_dao.delete(paper['id'])
                                if deleted_paper:
                                    # 删除 PDF 文件
                                    if deleted_paper.get('file_path'):
                                        pdf_file = Path(deleted_paper['file_path'])
                                        if pdf_file.exists():
                                            pdf_file.unlink()
                                    
                                    st.success(f"已删除论文：{paper['title']}")
                                    st.rerun()
                                else:
                                    st.error("删除失败：记录不存在")
                            except Exception as e:
                                st.error(f"删除失败: {e}")
                                st.exception(e)
                else:
                    # 显示确认删除界面
                    st.warning(f"⚠️ 此论文有 {len(related_summaries)} 个总结和 {len(related_queues)} 个队列项")
                    st.info("删除将同时删除这些相关记录")
                    
                    col_confirm1, col_confirm2 = st.columns(2)
                    with col_confirm1:
                        if st.button("✅ 确认删除", key=f"confirm_del_{paper['id']}", type="primary"):
                            try:
                                # 删除相关的总结
                                deleted_summary_count = 0
                                for summary in related_summaries:
                                    deleted_summary = summary_dao.delete(summary['id'])
                                    if deleted_summary:
                                        if deleted_summary.get('html_path'):
                                            html_file = Path(deleted_summary['html_path'])
                                            if html_file.exists():
                                                html_file.unlink()
                                        if deleted_summary.get('md_path'):
                                            md_file = Path(deleted_summary['md_path'])
                                            if md_file.exists():
                                                md_file.unlink()
                                        deleted_summary_count += 1
                                
                                # 删除相关的队列项
                                deleted_queue_count = 0
                                for queue_item in related_queues:
                                    if queue_dao.delete(queue_item['id']):
                                        deleted_queue_count += 1
                                
                                # 删除论文记录
                                deleted_paper = paper_dao.delete(paper['id'])
                                if deleted_paper:
                                    # 删除 PDF 文件
                                    if deleted_paper.get('file_path'):
                                        pdf_file = Path(deleted_paper['file_path'])
                                        if pdf_file.exists():
                                            pdf_file.unlink()
                                    
                                    st.success(f"✅ 已删除论文：{paper['title']}")
                                    if deleted_summary_count > 0:
                                        st.info(f"已删除 {deleted_summary_count} 个相关总结")
                                    if deleted_queue_count > 0:
                                        st.info(f"已删除 {deleted_queue_count} 个相关队列项")
                                    del st.session_state[delete_key]
                                    st.rerun()
                                else:
                                    st.error("删除失败：记录不存在")
                            except Exception as e:
                                st.error(f"删除失败: {e}")
                                st.exception(e)
                    
                    with col_confirm2:
                        if st.button("❌ 取消", key=f"cancel_del_{paper['id']}"):
                            del st.session_state[delete_key]
                            st.rerun()
    else:
        st.info("暂无论文")


def show_queue_page():
    """阅读队列页面"""
    st.header("📋 阅读队列")
    
    # 添加新队列项
    st.subheader("添加队列项")
    
    # 获取所有未读论文
    with get_connection() as conn:
        cursor = conn.execute(
            "SELECT id, title FROM papers WHERE status = 'unread' ORDER BY added_at DESC"
        )
        unread_papers = {row['id']: row['title'] for row in cursor.fetchall()}
    
    if unread_papers:
        paper_id = st.selectbox("选择论文", list(unread_papers.keys()), 
                                format_func=lambda x: f"{x} - {unread_papers[x]}")
        target_date = st.date_input("目标日期")
        
        if st.button("添加到队列"):
            try:
                queue_dao.create(str(target_date), paper_id)
                st.success(f"已添加到 {target_date} 的队列")
                st.rerun()
            except Exception as e:
                st.error(f"添加失败: {e}")
    else:
        st.info("暂无未读论文")
    
    st.markdown("---")
    
    # 队列列表
    st.subheader("队列列表")
    queue_items = queue_dao.list_all()
    
    if queue_items:
        for item in queue_items:
            col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
            with col1:
                st.write(f"**{item['target_date']}** - {item.get('title', '未知')}")
            with col2:
                st.write(f"论文 ID: {item['paper_id']}")
            with col3:
                st.write(f"创建时间: {item.get('created_at', '未知')[:10] if item.get('created_at') else '未知'}")
            with col4:
                if st.button("🗑️ 删除", key=f"del_queue_{item['id']}", type="secondary"):
                    try:
                        if queue_dao.delete(item['id']):
                            st.success(f"已删除 {item['target_date']} 的队列项")
                            st.rerun()
                        else:
                            st.error("删除失败：记录不存在")
                    except Exception as e:
                        st.error(f"删除失败: {e}")
    else:
        st.info("队列为空")


def show_summaries_page():
    """历史总结页面"""
    st.header("📧 历史总结")
    
    summaries = []
    with get_connection() as conn:
        cursor = conn.execute("""
            SELECT s.*, p.title, p.filename
            FROM summaries s
            LEFT JOIN papers p ON s.paper_id = p.id
            ORDER BY s.run_date DESC
        """)
        summaries = [dict(row) for row in cursor.fetchall()]
    
    if summaries:
        for summary in summaries:
            # 获取标题，优先使用 title，如果没有则使用 filename，都没有则显示"未知"
            title = summary.get('title') or summary.get('filename', '未知')
            if title and title.endswith('.pdf'):
                title = title[:-4]  # 移除 .pdf 后缀
            
            col1, col2 = st.columns([5, 1])
            with col1:
                with st.expander(f"{summary['run_date']} - {title}", expanded=False):
                    st.write(f"**论文 ID:** {summary['paper_id']}")
                    st.write(f"**模型:** {summary.get('model_name', '未知')}")
                    st.write(f"**创建时间:** {summary['created_at']}")
                    
                    # 优先显示 HTML，如果没有则显示 Markdown
                    html_path = summary.get('html_path')
                    md_path = Path(summary['md_path'])
                    
                    if html_path:
                        html_path = Path(html_path)
                        if html_path.exists():
                            summary_content = html_path.read_text(encoding='utf-8')
                            # 如果是 HTML，使用 st.components.v1.html 显示
                            try:
                                import streamlit.components.v1 as components
                                components.html(summary_content, height=600, scrolling=True)
                            except:
                                st.markdown(summary_content, unsafe_allow_html=True)
                        elif md_path.exists():
                            summary_text = md_path.read_text(encoding='utf-8')
                            st.markdown(summary_text)
                        else:
                            st.warning(f"文件不存在: {html_path}")
                    elif md_path.exists():
                        summary_text = md_path.read_text(encoding='utf-8')
                        # 检查是否是 HTML
                        if summary_text.strip().startswith('<!DOCTYPE') or summary_text.strip().startswith('<html'):
                            try:
                                import streamlit.components.v1 as components
                                components.html(summary_text, height=600, scrolling=True)
                            except:
                                st.markdown(summary_text, unsafe_allow_html=True)
                        else:
                            st.markdown(summary_text)
                    else:
                        st.warning(f"文件不存在: {md_path}")
            
            with col2:
                if st.button("🗑️ 删除", key=f"del_summary_{summary['id']}", type="secondary"):
                    try:
                        deleted_summary = summary_dao.delete(summary['id'])
                        if deleted_summary:
                            # 删除相关文件
                            files_deleted = []
                            
                            # 删除 HTML 文件
                            if deleted_summary.get('html_path'):
                                html_file = Path(deleted_summary['html_path'])
                                if html_file.exists():
                                    html_file.unlink()
                                    files_deleted.append(html_file.name)
                            
                            # 删除 Markdown 文件
                            if deleted_summary.get('md_path'):
                                md_file = Path(deleted_summary['md_path'])
                                if md_file.exists():
                                    md_file.unlink()
                                    files_deleted.append(md_file.name)
                            
                            st.success(f"已删除总结（{summary['run_date']}）")
                            if files_deleted:
                                st.info(f"已删除文件: {', '.join(files_deleted)}")
                            st.rerun()
                        else:
                            st.error("删除失败：记录不存在")
                    except Exception as e:
                        st.error(f"删除失败: {e}")
    else:
        st.info("暂无总结")


def show_config_page():
    """配置页面"""
    st.header("⚙️ 配置")
    
    configs = config_dao.get_all()
    
    # 显示和编辑配置
    new_configs = {}
    
    st.subheader("Semantic Scholar 配置")
    new_configs['keywords'] = st.text_input(
        "搜索关键词",
        value=configs.get('keywords', 'LLM, Multi-modal')
    )
    new_configs['min_citations'] = st.number_input(
        "最小引用数",
        value=int(configs.get('min_citations', '50')),
        min_value=0
    )
    new_configs['year_range'] = st.text_input(
        "年份范围",
        value=configs.get('year_range', '2023-')
    )
    new_configs['only_open_access_pdf'] = st.checkbox(
        "仅开放访问 PDF",
        value=configs.get('only_open_access_pdf', 'true') == 'true'
    )
    
    st.subheader("Gemini 配置")
    new_configs['gemini_model'] = st.text_input(
        "模型名称",
        value=configs.get('gemini_model', 'gemini-2.5-flash')
    )
    
    st.subheader("邮件配置")
    new_configs['email_to'] = st.text_input(
        "收件人邮箱",
        value=configs.get('email_to', '')
    )
    
    if st.button("保存配置"):
        for key, value in new_configs.items():
            if isinstance(value, bool):
                value = 'true' if value else 'false'
            config_dao.set(key, str(value))
        st.success("配置已保存")


def show_manual_execution_page():
    """手动执行页面"""
    st.header("🔧 手动执行")
    
    st.info("ℹ️ 手动执行会跳过幂等锁检查，可以多次执行")
    
    core = DailyAIScholarCore()
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("选文和总结")
        st.caption("可以多次执行，每次都会生成新的总结")
        if st.button("执行选文和总结（06:00 任务）", type="primary"):
            try:
                with st.spinner("正在执行..."):
                    result = core.select_and_summarize_paper(skip_idempotency_check=True)
                    if result.get('success'):
                        st.success("✅ 执行成功！")
                        st.json(result)
                    else:
                        st.error(f"❌ 执行失败: {result.get('message')}")
            except Exception as e:
                st.error(f"❌ 发生异常: {str(e)}")
                st.exception(e)
    
    with col2:
        st.subheader("发送邮件")
        st.caption("可以多次执行，每次都会发送邮件")
        
        # 显示可用的总结日期
        from src.db import SummaryDAO
        summary_dao = SummaryDAO()
        available_summaries = summary_dao.list_all()
        if available_summaries:
            available_dates = sorted(set([s.get('run_date') for s in available_summaries]), reverse=True)
            selected_date = st.selectbox(
                "选择要发送的总结日期",
                options=available_dates,
                index=0,
                help="选择要发送邮件的总结日期"
            )
        else:
            selected_date = None
            st.warning("⚠️ 没有可用的总结，请先执行选文和总结任务")
        
        if st.button("执行邮件发送（07:00 任务）", type="primary", disabled=selected_date is None):
            try:
                import time
                start_time = time.time()
                with st.spinner("正在执行邮件发送（最多等待60秒）..."):
                    result = core.send_daily_email(run_date=selected_date, skip_idempotency_check=True)
                    elapsed_time = time.time() - start_time
                    if result.get('success'):
                        st.success(f"✅ 邮件发送成功！（耗时 {elapsed_time:.1f} 秒）")
                        st.json(result)
                    else:
                        st.error(f"❌ 执行失败: {result.get('message')}")
                        st.info("请检查：\n1. 是否已生成总结\n2. 是否配置了收件人邮箱\n3. Gmail 配置是否正确")
            except TimeoutError as e:
                st.error(f"❌ 超时错误: {str(e)}")
                st.warning("邮件发送超时，可能的原因：\n1. SMTP 服务器无法访问\n2. 网络连接问题\n3. Gmail 服务器响应慢")
                st.info("建议：\n1. 检查网络连接\n2. 检查防火墙设置\n3. 稍后重试")
            except Exception as e:
                st.error(f"❌ 发生异常: {str(e)}")
                st.exception(e)


if __name__ == "__main__":
    main()

