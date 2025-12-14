"""数据库操作模块"""
import sqlite3
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

DB_PATH = Path("data/database.db")


def get_connection():
    """获取数据库连接（带 WAL 模式）"""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.row_factory = sqlite3.Row
    return conn


class PaperDAO:
    """论文数据访问对象"""
    
    @staticmethod
    def create(paper_data: Dict[str, Any]) -> int:
        """创建论文记录"""
        with get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO papers (
                    title, paper_id, doi, venue, year, citation_count,
                    source, status, filename, file_path, sha256, pdf_url
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                paper_data.get('title'),
                paper_data.get('paper_id'),
                paper_data.get('doi'),
                paper_data.get('venue'),
                paper_data.get('year'),
                paper_data.get('citation_count'),
                paper_data.get('source', 'upload'),
                paper_data.get('status', 'unread'),
                paper_data.get('filename'),
                paper_data.get('file_path'),
                paper_data.get('sha256'),
                paper_data.get('pdf_url'),
            ))
            conn.commit()
            return cursor.lastrowid
    
    @staticmethod
    def get_by_sha256(sha256: str) -> Optional[Dict[str, Any]]:
        """根据 SHA256 查找论文"""
        with get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM papers WHERE sha256 = ?", (sha256,)
            )
            row = cursor.fetchone()
            return dict(row) if row else None
    
    @staticmethod
    def get_unread() -> Optional[Dict[str, Any]]:
        """获取最早添加的未读论文"""
        with get_connection() as conn:
            cursor = conn.execute("""
                SELECT * FROM papers 
                WHERE status = 'unread' 
                ORDER BY added_at DESC 
                LIMIT 1
            """)
            row = cursor.fetchone()
            return dict(row) if row else None
    
    @staticmethod
    def update_status(paper_id: int, status: str):
        """更新论文状态"""
        with get_connection() as conn:
            if status == 'read':
                conn.execute("""
                    UPDATE papers 
                    SET status = ?, read_at = CURRENT_TIMESTAMP 
                    WHERE id = ?
                """, (status, paper_id))
            else:
                conn.execute("""
                    UPDATE papers 
                    SET status = ? 
                    WHERE id = ?
                """, (status, paper_id))
            conn.commit()
    
    @staticmethod
    def get_by_id(paper_id: int) -> Optional[Dict[str, Any]]:
        """根据 ID 获取论文"""
        with get_connection() as conn:
            cursor = conn.execute("SELECT * FROM papers WHERE id = ?", (paper_id,))
            row = cursor.fetchone()
            return dict(row) if row else None
    
    @staticmethod
    def delete(paper_id: int) -> Optional[Dict[str, Any]]:
        """删除论文记录，返回被删除的记录（包含文件路径）"""
        with get_connection() as conn:
            # 先获取记录信息
            cursor = conn.execute("SELECT * FROM papers WHERE id = ?", (paper_id,))
            row = cursor.fetchone()
            if not row:
                return None
            
            paper = dict(row)
            
            # 检查是否有总结记录引用此论文
            summary_cursor = conn.execute("SELECT COUNT(*) as count FROM summaries WHERE paper_id = ?", (paper_id,))
            summary_count = summary_cursor.fetchone()['count']
            
            # 检查是否有队列项引用此论文
            queue_cursor = conn.execute("SELECT COUNT(*) as count FROM reading_queue WHERE paper_id = ?", (paper_id,))
            queue_count = queue_cursor.fetchone()['count']
            
            # 删除记录
            conn.execute("DELETE FROM papers WHERE id = ?", (paper_id,))
            conn.commit()
            
            paper['summary_count'] = summary_count
            paper['queue_count'] = queue_count
            
            return paper
    
    @staticmethod
    def list_all(status_filter: str = None) -> List[Dict[str, Any]]:
        """列出所有论文（可选状态筛选）"""
        with get_connection() as conn:
            if status_filter:
                cursor = conn.execute(
                    "SELECT * FROM papers WHERE status = ? ORDER BY added_at DESC",
                    (status_filter,)
                )
            else:
                cursor = conn.execute("SELECT * FROM papers ORDER BY added_at DESC")
            return [dict(row) for row in cursor.fetchall()]


class QueueDAO:
    """阅读队列数据访问对象"""
    
    @staticmethod
    def get_for_date(target_date: str) -> Optional[Dict[str, Any]]:
        """获取指定日期的队列项"""
        with get_connection() as conn:
            cursor = conn.execute("""
                SELECT q.*, p.* 
                FROM reading_queue q
                JOIN papers p ON q.paper_id = p.id
                WHERE q.target_date = ?
            """, (target_date,))
            row = cursor.fetchone()
            return dict(row) if row else None
    
    @staticmethod
    def create(target_date: str, paper_id: int):
        """创建队列项"""
        with get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO reading_queue (target_date, paper_id)
                VALUES (?, ?)
            """, (target_date, paper_id))
            conn.commit()
    
    @staticmethod
    def list_all() -> List[Dict[str, Any]]:
        """列出所有队列项"""
        with get_connection() as conn:
            cursor = conn.execute("""
                SELECT q.*, p.title, p.filename
                FROM reading_queue q
                JOIN papers p ON q.paper_id = p.id
                ORDER BY q.target_date DESC
            """)
            return [dict(row) for row in cursor.fetchall()]
    
    @staticmethod
    def delete(queue_id: int) -> bool:
        """删除队列项"""
        with get_connection() as conn:
            cursor = conn.execute("DELETE FROM reading_queue WHERE id = ?", (queue_id,))
            conn.commit()
            return cursor.rowcount > 0
    
    @staticmethod
    def delete_by_date(target_date: str) -> bool:
        """根据日期删除队列项"""
        with get_connection() as conn:
            cursor = conn.execute("DELETE FROM reading_queue WHERE target_date = ?", (target_date,))
            conn.commit()
            return cursor.rowcount > 0


class SummaryDAO:
    """总结数据访问对象"""
    
    @staticmethod
    def create(summary_data: Dict[str, Any]) -> int:
        """创建总结记录"""
        with get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO summaries (paper_id, run_date, md_path, html_path, model_name)
                VALUES (?, ?, ?, ?, ?)
            """, (
                summary_data['paper_id'],
                summary_data['run_date'],
                summary_data['md_path'],
                summary_data.get('html_path'),
                summary_data.get('model_name'),
            ))
            conn.commit()
            return cursor.lastrowid
    
    @staticmethod
    def get_for_date(run_date: str) -> Optional[Dict[str, Any]]:
        """获取指定日期的总结"""
        with get_connection() as conn:
            # 使用 LEFT JOIN 以避免论文被删除时找不到总结
            cursor = conn.execute("""
                SELECT s.*, p.title, p.filename
                FROM summaries s
                LEFT JOIN papers p ON s.paper_id = p.id
                WHERE s.run_date = ?
            """, (run_date,))
            row = cursor.fetchone()
            return dict(row) if row else None
    
    @staticmethod
    def delete(summary_id: int) -> Optional[Dict[str, Any]]:
        """删除总结记录，返回被删除的记录（包含文件路径）"""
        with get_connection() as conn:
            # 先获取记录信息
            cursor = conn.execute("SELECT * FROM summaries WHERE id = ?", (summary_id,))
            row = cursor.fetchone()
            if not row:
                return None
            
            summary = dict(row)
            
            # 删除记录
            conn.execute("DELETE FROM summaries WHERE id = ?", (summary_id,))
            conn.commit()
            
            return summary
    
    @staticmethod
    def list_all() -> List[Dict[str, Any]]:
        """列出所有总结"""
        with get_connection() as conn:
            cursor = conn.execute("""
                SELECT s.*, p.title, p.filename
                FROM summaries s
                LEFT JOIN papers p ON s.paper_id = p.id
                ORDER BY s.run_date DESC
            """)
            return [dict(row) for row in cursor.fetchall()]


class DailyRunDAO:
    """每日运行记录数据访问对象"""
    
    @staticmethod
    def try_start(run_date: str) -> bool:
        """尝试开始运行（幂等锁）"""
        with get_connection() as conn:
            try:
                conn.execute("""
                    INSERT INTO daily_runs (run_date, status)
                    VALUES (?, 'started')
                """, (run_date,))
                conn.commit()
                return True
            except sqlite3.IntegrityError:
                # 已存在，说明今天已运行过
                return False
    
    @staticmethod
    def update(run_date: str, selected_by: str = None, 
               paper_id: int = None, status: str = None, 
               message: str = None):
        """更新运行记录"""
        updates = []
        params = []
        
        if selected_by:
            updates.append("selected_by = ?")
            params.append(selected_by)
        if paper_id:
            updates.append("paper_id = ?")
            params.append(paper_id)
        if status:
            updates.append("status = ?")
            params.append(status)
        if message:
            updates.append("message = ?")
            params.append(message)
        
        updates.append("updated_at = CURRENT_TIMESTAMP")
        params.append(run_date)
        
        with get_connection() as conn:
            conn.execute(f"""
                UPDATE daily_runs 
                SET {', '.join(updates)}
                WHERE run_date = ?
            """, params)
            conn.commit()
    
    @staticmethod
    def get_for_date(run_date: str) -> Optional[Dict[str, Any]]:
        """获取指定日期的运行记录"""
        with get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM daily_runs WHERE run_date = ?", (run_date,)
            )
            row = cursor.fetchone()
            return dict(row) if row else None


class ConfigDAO:
    """配置数据访问对象"""
    
    @staticmethod
    def get(key: str, default: str = None) -> str:
        """获取配置值"""
        with get_connection() as conn:
            cursor = conn.execute("SELECT value FROM config WHERE key = ?", (key,))
            row = cursor.fetchone()
            return row['value'] if row else default
    
    @staticmethod
    def set(key: str, value: str):
        """设置配置值"""
        with get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO config (key, value) VALUES (?, ?)
            """, (key, value))
            conn.commit()
    
    @staticmethod
    def get_all() -> Dict[str, str]:
        """获取所有配置"""
        with get_connection() as conn:
            cursor = conn.execute("SELECT key, value FROM config")
            return {row['key']: row['value'] for row in cursor.fetchall()}

