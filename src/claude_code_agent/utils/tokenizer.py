"""Tokenizer Utils"""
import re
from typing import List, Optional, Tuple, Dict, Any


class Tokenizer:
    """Tokenizer 类"""

    # 基于字符的估计（粗略估计）
    CHARS_PER_TOKEN_ESTIMATE = 4

    @classmethod
    def estimate_tokens(cls, text: str) -> int:
        """估算 token 数量"""
        return len(text) // cls.CHARS_PER_TOKEN_ESTIMATE

    @classmethod
    def truncate_text(cls, text: str, max_tokens: int) -> str:
        """截断文本以适应 token 限制"""
        max_chars = max_tokens * cls.CHARS_PER_TOKEN_ESTIMATE
        if len(text) <= max_chars:
            return text
        return text[:max_chars - 3] + "..."

    @classmethod
    def split_into_chunks(
        cls,
        text: str,
        chunk_size: int,
        overlap: int = 0
    ) -> List[str]:
        """分割文本为块"""
        chunks = []
        for i in range(0, len(text), chunk_size - overlap):
            chunk = text[i:i + chunk_size]
            if chunk:
                chunks.append(chunk)

        return chunks

    @classmethod
    def tokenize(cls, text: str, pattern: str = r"\s+") -> List[str]:
        """简单分词"""
        return re.split(pattern, text.strip())

    @classmethod
    def count_words(cls, text: str) -> int:
        """统计单词数量"""
        words = cls.tokenize(text)
        return len([w for w in words if w])

    @classmethod
    def count_sentences(cls, text: str) -> int:
        """统计句子数量"""
        # 简单句子分割：以 . ! ? 结尾
        sentences = re.split(r'[.!?]+\s+', text.strip())
        return len([s for s in sentences if s])

    @classmethod
    def extract_keywords(
        cls,
        text: str,
        top_n: int = 10,
        stopwords: Optional[List[str]] = None
    ) -> List[str]:
        """提取关键词"""
        if stopwords is None:
            stopwords = {
                "the", "and", "for", "are", "but", "not", "you", "all",
                "can", "had", "her", "was", "one", "our", "out", "day",
                "get", "has", "him", "his", "how", "man", "new", "now",
                "old", "see", "two", "way", "who", "boy", "did", "its",
                "let", "put", "say", "she", "too", "use", "man", "may"
            }

        # 简单提取：统计单词频率
        words = cls.tokenize(text)
        word_counts = {}

        for word in words:
            word = word.lower()
            if word and word not in stopwords and len(word) > 2:
                word_counts[word] = word_counts.get(word, 0) + 1

        # 按频率排序
        sorted_words = sorted(word_counts.items(), key=lambda x: x[1], reverse=True)

        return [word for word, count in sorted_words[:top_n]]

    @classmethod
    def summarize_text(
        cls,
        text: str,
        max_length: int = 200
    ) -> str:
        """简单文本摘要"""
        # 获取前几句作为摘要
        sentences = cls.split_into_chunks(text, 200, 100)
        summary = sentences[0] if sentences else text

        if len(summary) > max_length:
            summary = summary[:max_length - 3] + "..."

        return summary

    @classmethod
    def normalize_text(cls, text: str) -> str:
        """标准化文本"""
        # 转换为小写
        text = text.lower()

        # 移除标点符号
        text = re.sub(r'[^\w\s]', '', text)

        # 移除多余空格
        text = re.sub(r'\s+', ' ', text).strip()

        return text


class TokenCounter:
    """Token 计数器"""

    def __init__(self):
        self._token_stats = {}

    def count_tokens(self, text: str) -> int:
        """计数 tokens"""
        tokens = Tokenizer.tokenize(text)
        return len(tokens)

    def get_token_stats(self, text: str) -> Dict[str, int]:
        """获取 token 统计"""
        return {
            "total_tokens": self.count_tokens(text),
            "total_chars": len(text),
            "avg_chars_per_token": len(text) / max(1, self.count_tokens(text))
        }

    def add_to_stats(self, name: str, text: str) -> None:
        """添加到统计"""
        stats = self.get_token_stats(text)
        self._token_stats[name] = stats

    def get_stats_summary(self) -> Dict[str, Any]:
        """获取统计摘要"""
        if not self._token_stats:
            return {"total": 0, "average": 0}

        total_tokens = sum(s["total_tokens"] for s in self._token_stats.values())
        average = total_tokens / len(self._token_stats)

        return {
            "total_entries": len(self._token_stats),
            "total_tokens": total_tokens,
            "average_tokens": average,
            "details": self._token_stats
        }
