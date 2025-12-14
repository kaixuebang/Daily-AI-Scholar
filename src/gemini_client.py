"""Gemini API 客户端模块"""
import os
from pathlib import Path
from google import genai
from google.genai import types
import logging

logger = logging.getLogger(__name__)


class GeminiClient:
    """Gemini API 客户端"""
    
    def __init__(self, api_key: str = None, model: str = "gemini-2.5-flash"):
        """
        初始化 Gemini 客户端
        
        Args:
            api_key: Gemini API Key（如果为 None，从环境变量 GEMINI_API_KEY 读取）
            model: 模型名称
        """
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("Gemini API Key 未设置，请设置环境变量 GEMINI_API_KEY 或传入 api_key 参数")
        
        self.model = model
        self.client = genai.Client(api_key=self.api_key)
    
    def summarize_paper(self, pdf_path: Path, prompt: str = None) -> str:
        """
        总结论文 PDF
        
        Args:
            pdf_path: PDF 文件路径
            prompt: 自定义提示词（如果为 None，使用默认提示词）
        
        Returns:
            生成的总结文本（Markdown 格式）
        """
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF 文件不存在: {pdf_path}")
        
        if prompt is None:
            prompt = """请详细分析这篇学术论文，并生成一份结构化的中文总结，使用美观的 HTML 格式输出。

要求：
1. 使用完整的 HTML 文档结构（包含 <!DOCTYPE html>、<html>、<head>、<body> 标签）
2. 在 <head> 中包含内联 CSS 样式，使用现代化的设计风格
3. 使用渐变背景、清晰的排版、合适的字体和颜色
4. 确保在邮件客户端中能正确显示

内容结构：
1. **论文标题和基本信息**
   - 标题
   - 作者
   - 发表年份和会议/期刊

2. **核心贡献**
   - 主要研究问题
   - 创新点和技术亮点

3. **方法论**
   - 主要技术路线
   - 关键算法或架构

4. **实验结果**
   - 主要实验设置
   - 关键性能指标

5. **个人评价**
   - 论文的优缺点
   - 对相关领域的启发

请直接输出完整的 HTML 代码，不要包含 Markdown 格式，确保 HTML 格式美观且兼容邮件客户端。"""
        
        try:
            logger.info(f"开始使用 Gemini 分析论文: {pdf_path}")
            
            # 读取 PDF 文件
            pdf_bytes = pdf_path.read_bytes()
            
            # 调用 Gemini API
            response = self.client.models.generate_content(
                model=self.model,
                contents=[
                    types.Part.from_bytes(
                        data=pdf_bytes,
                        mime_type='application/pdf',
                    ),
                    prompt
                ]
            )
            
            summary = response.text
            logger.info(f"论文分析完成，生成了 {len(summary)} 字符的总结")
            
            return summary
        
        except Exception as e:
            logger.error(f"Gemini API 调用失败: {e}")
            raise

