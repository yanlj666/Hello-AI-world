# retriever/bm25_store.py
import json
import time
import logging
from functools import lru_cache
from rank_bm25 import BM25Okapi
from dataclasses import dataclass
from typing import List, Tuple, Dict, Optional

@dataclass
class Doc:
    doc_id: str
    text: str
    meta: dict

class BM25Store:
    """优化的BM25检索存储类，支持中英文混合检索和性能优化"""
    
    def __init__(self, docs: List[Doc], k1: float = 1.5, b: float = 0.75):
        """初始化BM25存储
        
        Args:
            docs: 文档列表
            k1: BM25参数k1，控制词频饱和度 (默认1.5，中文文档建议1.2-1.8)
            b: BM25参数b，控制文档长度归一化 (默认0.75，中文文档建议0.6-0.8)
        """
        self.docs = docs
        self.k1 = k1
        self.b = b
        
        # 性能监控
        self._query_count = 0
        self._total_query_time = 0.0
        
        # 预处理文档并建立索引
        start_time = time.time()
        tokenized = [self._advanced_tokenize(d.text) for d in docs]
        self.bm25 = BM25Okapi(tokenized, k1=k1, b=b)
        
        # 建立文档统计信息
        self._build_doc_stats(tokenized)
        
        logging.info(f"BM25索引构建完成，文档数量: {len(docs)}, 耗时: {time.time() - start_time:.2f}秒")

    def _build_doc_stats(self, tokenized_docs: List[List[str]]) -> None:
        """构建文档统计信息用于性能优化"""
        self.avg_doc_length = sum(len(doc) for doc in tokenized_docs) / len(tokenized_docs)
        self.vocab_size = len(set(token for doc in tokenized_docs for token in doc))
        
    def _advanced_tokenize(self, text: str) -> List[str]:
        """高级分词算法，针对中英文混合文本优化
        
        特性:
        - 中文按字符分词，提高召回率
        - 英文按词分词，保持语义完整性
        - 数字单独处理
        - 支持常见标点符号处理
        - 过滤停用词和无意义字符
        """
        if not text or not text.strip():
            return []
        
        tokens = []
        i = 0
        text_len = len(text)
        
        while i < text_len:
            char = text[i]
            
            # 处理中文字符
            if '\u4e00' <= char <= '\u9fff':
                tokens.append(char)
                i += 1
            
            # 处理英文单词
            elif char.isalpha():
                word = ''
                while i < text_len and text[i].isalpha():
                    word += text[i]
                    i += 1
                if len(word) >= 2:  # 过滤单字母词
                    tokens.append(word.lower())
            
            # 处理数字
            elif char.isdigit():
                num = ''
                while i < text_len and (text[i].isdigit() or text[i] == '.'):
                    num += text[i]
                    i += 1
                if num and len(num) >= 1:
                    tokens.append(num)
            
            # 处理特殊符号（保留有意义的符号）
            elif char in '()（）[]【】{}「」':
                tokens.append(char)
                i += 1
            
            else:
                i += 1
        
        # 过滤停用词和过短的词
        stop_words = {'的', '了', '在', '是', '我', '有', '和', '就', '不', '人', '都', '一', '一个', 'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by'}
        filtered_tokens = [token for token in tokens if token not in stop_words and len(token.strip()) > 0]
        
        return filtered_tokens
    
    @lru_cache(maxsize=1000)
    def _cached_tokenize(self, text: str) -> tuple:
        """带缓存的分词方法，提升重复查询性能"""
        return tuple(self._advanced_tokenize(text))

    @classmethod
    def from_jsonl(cls, path: str) -> "BM25Store":
        docs = []
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip(): continue
                j = json.loads(line)
                docs.append(Doc(j["doc_id"], j["text"], j.get("meta", {})))
        return cls(docs)

    def _preprocess_query(self, query: str) -> str:
        """查询预处理，包括查询扩展和标准化"""
        # 基本清理
        query = query.strip()
        
        # 简单的查询扩展（可根据业务需求扩展）
        query_expansions = {
            '报案': '报案 报告 申报',
            '理赔': '理赔 赔偿 赔付',
            '保险': '保险 保障 险种',
            '时效': '时效 期限 时间',
            '材料': '材料 资料 文件 证明',
        }
        
        for key, expansion in query_expansions.items():
            if key in query:
                query = query.replace(key, expansion)
                break  # 只应用第一个匹配的扩展
        
        return query
    
    def search_topk(self, query: str, topk: int = 5, enable_cache: bool = True, enable_query_expansion: bool = True) -> List[Tuple[Doc, float]]:
        """优化的Top-K检索方法
        
        Args:
            query: 查询字符串
            topk: 返回结果数量
            enable_cache: 是否启用缓存
            enable_query_expansion: 是否启用查询扩展
        """
        start_time = time.time()
        
        # 查询预处理
        if enable_query_expansion:
            processed_query = self._preprocess_query(query)
        else:
            processed_query = query
        
        # 分词
        if enable_cache:
            query_tokens = list(self._cached_tokenize(processed_query))
        else:
            query_tokens = self._advanced_tokenize(processed_query)
        
        if not query_tokens:
            logging.warning(f"查询分词结果为空: {query}")
            return []
        
        # BM25检索
        scores = self.bm25.get_scores(query_tokens)
        
        # 结果排序和截取
        idxs = sorted(range(len(scores)), key=lambda i: -scores[i])[:topk]
        results = [(self.docs[i], float(scores[i])) for i in idxs]
        
        # 性能统计
        query_time = time.time() - start_time
        self._query_count += 1
        self._total_query_time += query_time
        
        if query_time > 0.1:  # 记录慢查询
            logging.warning(f"慢查询检测: {query} 耗时 {query_time:.3f}秒")
        
        return results

    def search(self, query: str, topk: int = 20, min_score: float = 0.0) -> List[Tuple[Doc, float]]:
        """通用检索方法，支持最小分数过滤
        
        Args:
            query: 查询字符串
            topk: 最大返回结果数量
            min_score: 最小分数阈值，低于此分数的结果将被过滤
        """
        results = self.search_topk(query, topk=topk)
        
        # 应用最小分数过滤
        if min_score > 0.0:
            results = [(doc, score) for doc, score in results if score >= min_score]
        
        return results
    
    def get_performance_stats(self) -> Dict[str, float]:
        """获取性能统计信息"""
        avg_query_time = self._total_query_time / max(self._query_count, 1)
        return {
            'total_queries': self._query_count,
            'total_query_time': self._total_query_time,
            'avg_query_time': avg_query_time,
            'queries_per_second': 1.0 / avg_query_time if avg_query_time > 0 else 0,
            'doc_count': len(self.docs),
            'avg_doc_length': self.avg_doc_length,
            'vocab_size': self.vocab_size
        }
    
    def clear_cache(self) -> None:
        """清理缓存"""
        self._cached_tokenize.cache_clear()
        
    def optimize_parameters(self, test_queries: List[str], ground_truth: Optional[List[List[str]]] = None) -> Tuple[float, float]:
        """参数优化方法（简化版本，实际应用中可使用更复杂的优化算法）
        
        Args:
            test_queries: 测试查询列表
            ground_truth: 真实相关文档ID列表（可选）
        
        Returns:
            优化后的(k1, b)参数
        """
        best_k1, best_b = self.k1, self.b
        best_score = 0.0
        
        # 简单的网格搜索
        for k1 in [1.0, 1.2, 1.5, 1.8, 2.0]:
            for b in [0.5, 0.6, 0.75, 0.8, 0.9]:
                # 重建索引
                tokenized = [self._advanced_tokenize(d.text) for d in self.docs]
                temp_bm25 = BM25Okapi(tokenized, k1=k1, b=b)
                
                # 评估性能（这里使用平均分数作为简单指标）
                total_score = 0.0
                for query in test_queries:
                    query_tokens = self._advanced_tokenize(query)
                    if query_tokens:
                        scores = temp_bm25.get_scores(query_tokens)
                        total_score += max(scores) if scores.size > 0 else 0.0
                
                avg_score = total_score / len(test_queries)
                if avg_score > best_score:
                    best_score = avg_score
                    best_k1, best_b = k1, b
        
        # 更新参数
        if (best_k1, best_b) != (self.k1, self.b):
            self.k1, self.b = best_k1, best_b
            tokenized = [self._advanced_tokenize(d.text) for d in self.docs]
            self.bm25 = BM25Okapi(tokenized, k1=best_k1, b=best_b)
            logging.info(f"参数优化完成: k1={best_k1}, b={best_b}, 性能提升: {best_score:.4f}")
        
        return best_k1, best_b
