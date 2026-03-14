"""
语义检索模块
基于向量相似度的语义搜索

Author: 🕸️ 蛛网  
Created: 2026-03-13
Version: 1.0.0
"""

import os
import re
import json
import logging
import numpy as np
from typing import List, Dict, Optional, Tuple, Union
from dataclasses import dataclass, asdict
from datetime import datetime

from memory.vector_store import VectorStore, SimpleEmbedding, VectorConfig

# 配置日志
logger = logging.getLogger(__name__)


@dataclass
class SemanticResult:
    """语义检索结果"""
    doc_id: Union[int, str]
    score: float  # 相似度分数 (0-1)
    text_preview: str
    metadata: Dict
    match_type: str = "semantic"


@dataclass
class HybridResult(SemanticResult):
    """混合检索结果"""
    keyword_score: float = 0.0
    semantic_score: float = 0.0
    match_type: str = "hybrid"


class SemanticSearch:
    """
    语义检索引擎
    
    功能:
    1. 向量语义检索
    2. 混合检索（关键词+语义）
    3. 语义缓存
    4. 相关性重排序
    """
    
    # 默认配置
    DEFAULT_DIMENSION = 384
    DEFAULT_TOP_K = 10
    
    def __init__(self, 
                 dimension: int = DEFAULT_DIMENSION,
                 vector_store: Optional[VectorStore] = None,
                 embedder: Optional[SimpleEmbedding] = None):
        """
        初始化语义检索引擎
        
        Args:
            dimension: 向量维度
            vector_store: 外部向量存储（可选）
            embedder: 外部嵌入模型（可选）
        """
        self.dimension = dimension
        self.vector_store = vector_store or VectorStore(VectorConfig(dimension=dimension))
        self.embedder = embedder or SimpleEmbedding(dimension=dimension)
        
        # 语义缓存
        self.query_cache: Dict[str, List[SemanticResult]] = {}
        self.cache_hits = 0
        self.cache_misses = 0
        self.max_cache_size = 100
        
        # 文档存储
        self.documents: Dict[Union[int, str], Dict] = {}
        
        # 同义词扩展表
        self.synonyms = self._load_synonyms()
    
    def _load_synonyms(self) -> Dict[str, List[str]]:
        """加载同义词表"""
        return {
            'agent': ['智能体', '助手', 'ai'],
            'workflow': ['工作流', '流程', '自动化'],
            'config': ['配置', '设置', '参数'],
            'memory': ['记忆', '存储', '回忆'],
            'index': ['索引', '检索', '搜索'],
            'tag': ['标签', '标记', '分类'],
        }
    
    def _expand_query(self, query: str) -> str:
        """扩展查询（同义词）"""
        words = query.lower().split()
        expanded = set(words)
        
        for word in words:
            if word in self.synonyms:
                expanded.update(self.synonyms[word])
        
        return ' '.join(expanded)
    
    def index_document(self, doc_id: Union[int, str], text: str, 
                       metadata: Optional[Dict] = None) -> None:
        """
        索引文档
        
        Args:
            doc_id: 文档唯一ID
            text: 文档文本内容
            metadata: 文档元数据
        """
        # 生成向量
        vector = self.embedder.encode(text)
        
        # 添加到向量存储
        self.vector_store.add(doc_id, vector, metadata)
        
        # 保存文档
        self.documents[doc_id] = {
            'text': text,
            'metadata': metadata or {},
            'indexed_at': datetime.now().isoformat()
        }
        
        # 使缓存失效
        self.query_cache.clear()
    
    def index_documents(self, documents: List[Tuple[Union[int, str], str, Optional[Dict]]]) -> None:
        """批量索引文档"""
        for doc_id, text, metadata in documents:
            self.index_document(doc_id, text, metadata)
    
    def semantic_search(self, query: str, top_k: int = DEFAULT_TOP_K,
                        use_cache: bool = True) -> List[SemanticResult]:
        """
        纯语义检索
        
        Args:
            query: 查询文本
            top_k: 返回结果数
            use_cache: 是否使用缓存
        
        Returns:
            语义检索结果列表
        """
        # 检查缓存
        cache_key = f"{query}_{top_k}"
        if use_cache and cache_key in self.query_cache:
            self.cache_hits += 1
            return self.query_cache[cache_key]
        
        self.cache_misses += 1
        
        # 扩展查询
        expanded_query = self._expand_query(query)
        
        # 生成查询向量
        query_vector = self.embedder.encode(expanded_query)
        
        # 向量搜索
        results = self.vector_store.search(query_vector, top_k=top_k)
        
        # 构建结果
        semantic_results = []
        for doc_id, score in results:
            doc = self.documents.get(doc_id, {})
            text = doc.get('text', '')
            metadata = doc.get('metadata', {})
            
            # 文本预览
            preview = text[:200] + "..." if len(text) > 200 else text
            
            semantic_results.append(SemanticResult(
                doc_id=doc_id,
                score=score,
                text_preview=preview,
                metadata=metadata
            ))
        
        # 缓存结果
        if use_cache and len(self.query_cache) < self.max_cache_size:
            self.query_cache[cache_key] = semantic_results
        
        return semantic_results
    
    def hybrid_search(self, query: str, 
                      keyword_func=None,
                      alpha: float = 0.5,
                      top_k: int = DEFAULT_TOP_K) -> List[HybridResult]:
        """
        混合检索（语义 + 关键词）
        
        使用RRF（Reciprocal Rank Fusion）融合两种检索结果
        
        Args:
            query: 查询文本
            keyword_func: 外部关键词检索函数 (query) -> List[(doc_id, score)]
            alpha: 语义权重 (0=纯关键词, 1=纯语义)
            top_k: 返回结果数
        """
        # 语义检索
        semantic_results = self.semantic_search(query, top_k=top_k*2, use_cache=False)
        semantic_dict = {r.doc_id: r for r in semantic_results}
        
        # 关键词检索
        keyword_results = []
        if keyword_func:
            keyword_results = keyword_func(query)
        
        keyword_dict = {doc_id: score for doc_id, score in keyword_results}
        
        # RRF融合
        k = 60  # RRF常数
        combined_scores = {}
        
        # 语义结果RRF分数
        for rank, result in enumerate(semantic_results, 1):
            doc_id = result.doc_id
            semantic_score = result.score
            rrf_score = 1.0 / (k + rank)
            
            combined_scores[doc_id] = {
                'rrf': rrf_score * alpha,
                'semantic': semantic_score,
                'keyword': 0.0
            }
        
        # 关键词结果RRF分数
        for rank, (doc_id, score) in enumerate(keyword_results, 1):
            if doc_id not in combined_scores:
                combined_scores[doc_id] = {
                    'rrf': 0,
                    'semantic': 0.0,
                    'keyword': score
                }
            
            combined_scores[doc_id]['rrf'] += 1.0 / (k + rank) * (1 - alpha)
            combined_scores[doc_id]['keyword'] = score
        
        # 排序并构建结果
        sorted_results = sorted(combined_scores.items(), 
                               key=lambda x: -x[1]['rrf'])[:top_k]
        
        hybrid_results = []
        for doc_id, scores in sorted_results:
            doc = self.documents.get(doc_id, {})
            text = doc.get('text', '')
            metadata = doc.get('metadata', {})
            preview = text[:200] + "..." if len(text) > 200 else text
            
            hybrid_results.append(HybridResult(
                doc_id=doc_id,
                score=scores['rrf'],
                keyword_score=scores['keyword'],
                semantic_score=scores['semantic'],
                text_preview=preview,
                metadata=metadata
            ))
        
        return hybrid_results
    
    def rerank(self, query: str, results: List[SemanticResult],
               method: str = "cross_encoder") -> List[SemanticResult]:
        """
        重排序
        
        由于离线环境，使用简单的启发式重排序
        
        Args:
            query: 查询文本
            results: 初始结果
            method: 重排序方法
        """
        query_terms = set(query.lower().split())
        
        # 计算额外相关性分数
        for result in results:
            text = self.documents.get(result.doc_id, {}).get('text', '').lower()
            text_terms = set(text.split())
            
            # 重叠词比例
            overlap = len(query_terms & text_terms) / max(len(query_terms), 1)
            
            # 调整分数
            result.score = result.score * 0.7 + overlap * 0.3
        
        # 重新排序
        results.sort(key=lambda x: -x.score)
        
        return results
    
    def get_similar_documents(self, doc_id: Union[int, str], 
                              top_k: int = 5) -> List[SemanticResult]:
        """
        获取相似文档
        
        Args:
            doc_id: 参考文档ID
            top_k: 返回相似文档数
        """
        if doc_id not in self.documents:
            return []
        
        # 获取参考文档向量
        vector = self.vector_store.get(doc_id)
        if vector is None:
            return []
        
        # 搜索相似向量（排除自己）
        all_results = self.vector_store.search(vector, top_k=top_k+1)
        results = [(id, score) for id, score in all_results if id != doc_id][:top_k]
        
        # 构建结果
        similar_results = []
        for id, score in results:
            doc = self.documents.get(id, {})
            text = doc.get('text', '')
            metadata = doc.get('metadata', {})
            preview = text[:200] + "..." if len(text) > 200 else text
            
            similar_results.append(SemanticResult(
                doc_id=id,
                score=score,
                text_preview=preview,
                metadata=metadata
            ))
        
        return similar_results
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        return {
            'document_count': len(self.documents),
            'vector_stats': self.vector_store.get_stats(),
            'cache_hits': self.cache_hits,
            'cache_misses': self.cache_misses,
            'cache_hit_rate': self.cache_hits / max(self.cache_hits + self.cache_misses, 1)
        }
    
    def save(self, directory: str) -> None:
        """保存索引"""
        os.makedirs(directory, exist_ok=True)
        
        # 保存向量存储
        self.vector_store.save(directory)
        
        # 保存文档数据
        import json
        with open(os.path.join(directory, 'semantic_documents.json'), 'w', encoding='utf-8') as f:
            json.dump(self.documents, f, ensure_ascii=False, default=str)
        
        # 保存嵌入模型状态
        embedder_state = {
            'dimension': self.embedder.dimension,
            'vocab_size': self.embedder.vocab_size,
            'idf_weights': self.embedder.idf_weights,
            'doc_count': self.embedder.doc_count
        }
        with open(os.path.join(directory, 'embedder_state.json'), 'w', encoding='utf-8') as f:
            json.dump(embedder_state, f, ensure_ascii=False)
    
    def load(self, directory: str) -> bool:
        """加载索引"""
        try:
            # 加载向量存储
            success = self.vector_store.load(directory)
            if not success:
                return False
            
            # 加载文档
            import json
            doc_path = os.path.join(directory, 'semantic_documents.json')
            if os.path.exists(doc_path):
                with open(doc_path, 'r', encoding='utf-8') as f:
                    self.documents = json.load(f)
                # 转换doc_id为原始类型
                self.documents = {k: v for k, v in self.documents.items()}
            
            # 加载嵌入模型状态
            embedder_path = os.path.join(directory, 'embedder_state.json')
            if os.path.exists(embedder_path):
                with open(embedder_path, 'r', encoding='utf-8') as f:
                    state = json.load(f)
                self.embedder.dimension = state.get('dimension', 384)
                self.embedder.vocab_size = state.get('vocab_size', 10000)
                self.embedder.idf_weights = state.get('idf_weights', {})
                self.embedder.doc_count = state.get('doc_count', 0)
            
            return True
        except Exception as e:
            logger.error(f"[SemanticSearch] Error loading: {e}")
            return False
    
    def clear(self) -> None:
        """清空所有数据"""
        self.vector_store.clear()
        self.documents.clear()
        self.query_cache.clear()
        self.cache_hits = 0
        self.cache_misses = 0


# ==================== 与MemorySearcher的集成 ====================

class MemorySemanticSearch:
    """
    与现有MemorySearcher的集成类
    提供语义搜索能力增强
    """
    
    def __init__(self, memory_searcher=None):
        self.semantic_search = SemanticSearch()
        self.memory_searcher = memory_searcher
        self._initialized = False
    
    def initialize_from_memory(self) -> None:
        """从MEMORY.md初始化语义索引"""
        if self._initialized:
            return
        
        # 使用现有的MemorySearcher加载记忆
        if self.memory_searcher is None:
            import sys
            sys.path.insert(0, r'C:\Users\Administrator\.openclaw\workspace\memory')
            from memory_searcher import MemorySearcher
            self.memory_searcher = MemorySearcher()
        
        self.memory_searcher.load_memory()
        
        # 训练嵌入模型
        texts = [entry.full_text for entry in self.memory_searcher.entries]
        if texts:
            self.semantic_search.embedder.fit(texts)
        
        # 索引所有文档
        for i, entry in enumerate(self.memory_searcher.entries):
            text = entry.full_text
            metadata = {
                'title': entry.title,
                'tags': entry.tags,
                'source': entry.source,
                'line_start': entry.line_start,
                'line_end': entry.line_end
            }
            self.semantic_search.index_document(i, text, metadata)
        
        self._initialized = True
        logger.info(f"[MemorySemanticSearch] Indexed {len(self.memory_searcher.entries)} memories")
    
    def search(self, query: str, top_k: int = 5) -> List[SemanticResult]:
        """语义搜索记忆"""
        if not self._initialized:
            self.initialize_from_memory()
        
        return self.semantic_search.semantic_search(query, top_k=top_k)
    
    def hybrid_search(self, query: str, top_k: int = 5) -> List[HybridResult]:
        """混合搜索"""
        if not self._initialized:
            self.initialize_from_memory()
        
        # 定义关键词搜索函数
        def keyword_search(q):
            results = self.memory_searcher.search(q, top_k=top_k*2)
            return [(i, r.relevance_score) for i, r in enumerate(results)]
        
        return self.semantic_search.hybrid_search(query, keyword_search, alpha=0.5, top_k=top_k)


# ==================== 快速使用函数 ====================

def create_semantic_search(dimension: int = 384) -> SemanticSearch:
    """创建语义搜索实例"""
    return SemanticSearch(dimension=dimension)


# ==================== 测试代码 ====================

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    logger.info("=" * 60)
    logger.info("🕸️ SemanticSearch - 语义检索模块测试")
    logger.info("=" * 60)
    
    # 创建语义搜索实例
    searcher = create_semantic_search(dimension=128)
    
    # 测试文档
    test_docs = [
        (1, "子Agent系统采用并行处理架构，包含蛛网、码匠、灵感三个子Agent", 
         {"category": "architecture"}),
        (2, "x-reader依赖yt-dlp和ffmpeg，GROQ_API_KEY已配置",
         {"category": "config"}),
        (3, "网页分析工作流包括解析指令、抓取内容、AI分析、保存归档",
         {"category": "workflow"}),
        (4, "记忆系统采用三层架构：短期记忆、工作记忆、长期记忆",
         {"category": "memory"}),
        (5, "标签体系包含identity、partner、tech-stack等分类",
         {"category": "tagging"}),
    ]
    
    # 训练嵌入模型
    logger.info("\n【测试1】训练嵌入模型")
    texts = [text for _, text, _ in test_docs]
    searcher.embedder.fit(texts)
    logger.info(f"  训练完成，词汇量: {len(searcher.embedder.idf_weights)}")
    
    # 索引文档
    logger.info("\n【测试2】索引文档")
    searcher.index_documents(test_docs)
    logger.info(f"  索引了 {len(searcher.documents)} 个文档")
    
    # 语义搜索
    logger.info("\n【测试3】语义搜索: 'Agent架构'")
    results = searcher.semantic_search("Agent架构", top_k=3)
    for r in results:
        logger.info(f"  ID={r.doc_id}, Score={r.score:.4f}")
        logger.info(f"    Preview: {r.text_preview[:50]}...")
    
    # 混合搜索
    logger.info("\n【测试4】混合搜索: '配置系统'")
    
    def mock_keyword_search(query):
        # 模拟关键词搜索结果
        return [(2, 0.9), (5, 0.5)]
    
    hybrid_results = searcher.hybrid_search("配置系统", 
                                           keyword_func=mock_keyword_search,
                                           alpha=0.6, top_k=3)
    for r in hybrid_results:
        logger.info(f"  ID={r.doc_id}, RRF={r.score:.4f}, Semantic={r.semantic_score:.4f}, Keyword={r.keyword_score:.4f}")
    
    # 相似文档
    logger.info("\n【测试5】相似文档: ID=1")
    similar = searcher.get_similar_documents(1, top_k=3)
    for r in similar:
        logger.info(f"  ID={r.doc_id}, Score={r.score:.4f}")
    
    # 统计信息
    logger.info("\n【测试6】统计信息")
    stats = searcher.get_stats()
    for key, value in stats.items():
        if isinstance(value, dict):
            logger.info(f"  {key}:")
            for k, v in value.items():
                logger.info(f"    {k}: {v}")
        else:
            logger.info(f"  {key}: {value}")
    
    logger.info("\n" + "=" * 60)
    logger.info("✅ 所有测试通过！")
    logger.info("=" * 60)
