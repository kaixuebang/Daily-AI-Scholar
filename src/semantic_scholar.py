"""Semantic Scholar API 客户端模块"""
import os
import requests
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class SemanticScholarClient:
    """Semantic Scholar API 客户端"""
    
    BASE_URL = "https://api.semanticscholar.org/graph/v1"
    
    def __init__(self, api_key: str = None):
        """
        初始化 Semantic Scholar 客户端
        
        Args:
            api_key: API Key（如果为 None，从环境变量 SEMANTIC_SCHOLAR_API_KEY 读取）
        """
        self.api_key = api_key or os.getenv("SEMANTIC_SCHOLAR_API_KEY")
        self.headers = {}
        if self.api_key:
            self.headers['x-api-key'] = self.api_key
    
    def search_papers(self, query: str, min_citations: int = 50, 
                     year_range: str = "2023-", only_open_access: bool = True,
                     limit: int = 10, sort: str = "citationCount") -> List[Dict[str, Any]]:
        """
        搜索论文
        
        Args:
            query: 搜索关键词
            min_citations: 最小引用数
            year_range: 年份范围（如 "2023-"）
            only_open_access: 是否只返回开放访问的论文
            limit: 返回结果数量限制
            sort: 排序方式（citationCount 或 publicationDate）
        
        Returns:
            论文列表
        """
        params = {
            'query': query,
            'minCitationCount': min_citations,
            'year': year_range,
            'openAccessPdf': 'true' if only_open_access else None,
            'sort': sort,
            'limit': limit,
            'fields': 'paperId,title,abstract,year,venue,citationCount,doi,openAccessPdf'
        }
        
        # 移除 None 值
        params = {k: v for k, v in params.items() if v is not None}
        
        try:
            logger.info(f"搜索 Semantic Scholar: {query}")
            response = self._request_with_retry(
                f"{self.BASE_URL}/paper/search/bulk",
                params=params
            )
            
            if response and 'data' in response:
                papers = response['data']
                logger.info(f"找到 {len(papers)} 篇论文")
                return papers
            else:
                logger.warning("Semantic Scholar API 返回空结果")
                return []
        
        except Exception as e:
            logger.error(f"Semantic Scholar 搜索失败: {e}")
            return []
    
    def download_pdf(self, pdf_url: str, save_path: Path) -> bool:
        """
        下载 PDF 文件
        
        Args:
            pdf_url: PDF URL
            save_path: 保存路径
        
        Returns:
            是否成功
        """
        try:
            logger.info(f"下载 PDF: {pdf_url}")
            response = requests.get(pdf_url, timeout=30)
            response.raise_for_status()
            
            save_path.parent.mkdir(parents=True, exist_ok=True)
            save_path.write_bytes(response.content)
            
            logger.info(f"PDF 下载成功: {save_path}")
            return True
        
        except Exception as e:
            logger.error(f"PDF 下载失败: {e}")
            return False
    
    def _request_with_retry(self, url: str, params: Dict = None, max_retries: int = 3) -> Optional[Dict]:
        """
        带重试的请求（处理 429 限流）
        
        Args:
            url: 请求 URL
            params: 请求参数
            max_retries: 最大重试次数
        
        Returns:
            响应 JSON 数据
        """
        for attempt in range(max_retries):
            try:
                response = requests.get(url, headers=self.headers, params=params, timeout=30)
                
                if response.status_code == 429:
                    # 限流，指数退避
                    wait_time = 2 ** attempt
                    logger.warning(f"遇到 429 限流，等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                    continue
                
                response.raise_for_status()
                return response.json()
            
            except requests.exceptions.RequestException as e:
                if attempt == max_retries - 1:
                    logger.error(f"请求失败（已重试 {max_retries} 次）: {e}")
                    raise
                wait_time = 2 ** attempt
                logger.warning(f"请求失败，{wait_time} 秒后重试: {e}")
                time.sleep(wait_time)
        
        return None

