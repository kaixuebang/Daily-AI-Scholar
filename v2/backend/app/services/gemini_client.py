"""
Daily AI Scholar v2.0 - Gemini Client Service
Integration with Google Gemini API for embeddings and text generation.
"""
import logging
from functools import lru_cache
from typing import AsyncGenerator

from google import genai
from google.genai import types

from app.config import settings

logger = logging.getLogger(__name__)


class GeminiClient:
    """
    Client for interacting with Google Gemini API.
    
    Provides methods for:
    - Text embedding generation
    - Chat/text generation
    - Streaming responses
    """

    def __init__(self, api_key: str | None = None):
        """
        Initialize Gemini client.
        
        Args:
            api_key: Optional API key. If not provided, uses settings.
        """
        self.api_key = api_key or settings.gemini_api_key.get_secret_value()
        if not self.api_key:
            raise ValueError("Gemini API key is required")
        
        self.client = genai.Client(api_key=self.api_key)
        self.embedding_model = settings.embedding_model
        self.chat_model = "gemini-2.5-flash"
    
    async def embed_text(self, text: str) -> list[float]:
        """
        Generate embedding for a text string.
        
        Args:
            text: Text to embed
            
        Returns:
            List of floats representing the embedding vector
        """
        try:
            response = self.client.models.embed_content(
                model=f"models/{self.embedding_model}",
                contents=text,
            )
            return response.embeddings[0].values
        except Exception as e:
            logger.exception(f"Failed to generate embedding: {e}")
            raise
    
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """
        Generate embeddings for multiple texts.
        
        Args:
            texts: List of texts to embed
            
        Returns:
            List of embedding vectors
        """
        embeddings = []
        for text in texts:
            embedding = await self.embed_text(text)
            embeddings.append(embedding)
        return embeddings
    
    async def generate_content(
        self,
        prompt: str,
        system_instruction: str | None = None,
        max_tokens: int = 8192,
        temperature: float = 0.7,
    ) -> str:
        """
        Generate text content using Gemini.
        
        Args:
            prompt: User prompt
            system_instruction: Optional system instruction
            max_tokens: Maximum output tokens
            temperature: Sampling temperature (0-2)
            
        Returns:
            Generated text
        """
        try:
            config = types.GenerateContentConfig(
                max_output_tokens=max_tokens,
                temperature=temperature,
            )
            
            if system_instruction:
                config.system_instruction = system_instruction
            
            response = self.client.models.generate_content(
                model=self.chat_model,
                contents=prompt,
                config=config,
            )
            
            return response.text or ""
        except Exception as e:
            logger.exception(f"Failed to generate content: {e}")
            raise
    
    async def chat(
        self,
        messages: list[dict[str, str]],
        max_tokens: int = 8192,
        temperature: float = 0.7,
    ) -> str:
        """
        Generate chat response.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            max_tokens: Maximum output tokens
            temperature: Sampling temperature
            
        Returns:
            Assistant response text
        """
        try:
            # Convert messages to Gemini format
            contents = []
            for msg in messages:
                role = "user" if msg["role"] == "user" else "model"
                contents.append(types.Content(
                    role=role,
                    parts=[types.Part(text=msg["content"])],
                ))
            
            config = types.GenerateContentConfig(
                max_output_tokens=max_tokens,
                temperature=temperature,
            )
            
            response = self.client.models.generate_content(
                model=self.chat_model,
                contents=contents,
                config=config,
            )
            
            return response.text or ""
        except Exception as e:
            logger.exception(f"Chat generation failed: {e}")
            raise
    
    async def chat_stream(
        self,
        prompt: str,
        system_instruction: str | None = None,
    ) -> AsyncGenerator[str, None]:
        """
        Stream chat response.
        
        Args:
            prompt: User prompt
            system_instruction: Optional system instruction
            
        Yields:
            Text chunks as they are generated
        """
        try:
            config = types.GenerateContentConfig(
                temperature=0.7,
            )
            
            if system_instruction:
                config.system_instruction = system_instruction
            
            response = self.client.models.generate_content_stream(
                model=self.chat_model,
                contents=prompt,
                config=config,
            )
            
            for chunk in response:
                if chunk.text:
                    yield chunk.text
        except Exception as e:
            logger.exception(f"Stream generation failed: {e}")
            raise
    
    async def summarize_document(
        self,
        content: str,
        document_type: str = "paper",
    ) -> str:
        """
        Generate a structured summary of a document.
        
        Args:
            content: Document content
            document_type: Type of document (paper, textbook, slides)
            
        Returns:
            Structured summary in Markdown format
        """
        prompts = {
            "paper": """请对以下学术论文进行结构化总结，包括：
1. **研究背景与动机**：这篇论文要解决什么问题？
2. **主要贡献**：论文的核心创新点是什么？
3. **方法概述**：使用了什么方法？
4. **实验结果**：主要发现是什么？
5. **核心知识点**：列出3-5个关键概念和定义。
6. **个人见解**：这篇论文对该领域的影响。

论文内容：
""",
            "textbook": """请对以下教材内容进行总结，包括：
1. **章节主题**：本章讲述什么内容？
2. **核心概念**：列出所有重要概念和定义。
3. **关键公式/定理**：如果有的话。
4. **学习要点**：本章需要掌握的重点。
5. **练习建议**：建议的复习方向。

教材内容：
""",
            "slides": """请对以下讲义内容进行总结，包括：
1. **课程主题**：本次课讲述什么？
2. **知识点列表**：按顺序列出所有知识点。
3. **重点内容**：需要特别关注的内容。
4. **复习建议**：如何巩固这些知识。

讲义内容：
""",
        }
        
        prompt = prompts.get(document_type, prompts["paper"]) + content
        
        return await self.generate_content(
            prompt,
            system_instruction="你是一个专业的学术助手，擅长提取和总结学术内容。请用中文回答，使用Markdown格式。",
            max_tokens=4096,
            temperature=0.3,
        )
    
    async def extract_knowledge_units(
        self,
        content: str,
        source_type: str = "paper",
    ) -> list[dict]:
        """
        Extract atomic knowledge units from content.
        
        Args:
            content: Source content
            source_type: Type of source document
            
        Returns:
            List of knowledge unit dictionaries
        """
        prompt = f"""请从以下{source_type}内容中提取原子知识点。

每个知识点应包含：
- concept_name: 概念名称（简短）
- definition: 定义或解释（详细）
- importance: 重要程度（1-5，5最重要）

请以JSON格式返回，格式如下：
[
  {{"concept_name": "概念A", "definition": "概念A的详细定义...", "importance": 4}},
  {{"concept_name": "概念B", "definition": "概念B的详细定义...", "importance": 3}}
]

内容：
{content}

请只返回JSON数组，不要包含其他文字。"""
        
        response = await self.generate_content(
            prompt,
            temperature=0.2,
            max_tokens=4096,
        )
        
        # Parse JSON response
        import json
        try:
            # Clean up response (remove markdown code block if present)
            clean_response = response.strip()
            if clean_response.startswith("```"):
                clean_response = clean_response.split("\n", 1)[1]
            if clean_response.endswith("```"):
                clean_response = clean_response.rsplit("```", 1)[0]
            
            return json.loads(clean_response)
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse knowledge units JSON: {e}")
            return []


@lru_cache
def get_gemini_client() -> GeminiClient:
    """Get cached Gemini client instance."""
    return GeminiClient()
