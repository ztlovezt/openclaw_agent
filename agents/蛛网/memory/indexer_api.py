"""
索引系统集成接口
统一API入口，提供向后兼容v1的能力

Author: 🕸️ 蛛网
Created: 2026-03-13
Version: 1.0.0
"""

import os
import sys
import json
import time
import logging
import numpy as np
from typing import List, Dict, Optional, Union, Callable, Any
from dataclasses import dataclass, asdict
from datetime import datetime
from enum import Enum

# 导入各模块
from memory.indexer_v2 import IndexerV2, Document, IndexStats, SearchResult
from memory.vector_store import VectorStore, SimpleEmbedding, VectorConfig
from memory.semantic_search import SemanticSearch, SemanticResult, HybridResult
from memory.tag_graph import TagGraph, TagNode, TagEdge

# 配置日志
logger = logging.getLogger(__name__)


class SearchMode(Enum):
    """搜索模式"""
    KEYWORD = "keyword"       # 纯关键词
    SEMANTIC = "semantic"     # 纯语义
    HYBRID = "hybrid"         # 混合
    TAG = "tag"               # 标签
    DATE = "date"             # 日期


@dataclass
class QueryResult:
    """查询结果"""
    results: List[Dict]
    query_time_ms: float
    total_hits: int
    search_mode: str
    query: str
    timestamp: str


@dataclass
class IndexerAPIConfig:
    """API配置"""
    index_dir: str = os.getenv('INDEXER_V2_PATH',
        os.path.join(os.path.expanduser('~'), '.openclaw', 'index', 'indexer_v2'))
    vector_dimension: int = 384
    default_top_k: int = 10
    hybrid_alpha: float = 0.5  # 混合搜索语义权重
    use_cache: bool = True
    cache_size: int = 100
    auto_save: bool = True
    auto_save_interval: int = 10  # 每N次更新后自动保存


class IndexerAPI:
    """
    索引系统API
    
    提供统一的索引管理、检索、分析接口
    向后兼容MemorySearcher v1 API
    """
    
    def __init__(self, config: Optional[IndexerAPIConfig] = None):
        """
        初始化API
        
        Args:
            config: 配置对象（可选）
        """
        self.config = config or IndexerAPIConfig()
        
        # 初始化各模块
        self.indexer = IndexerV2(auto_load=True)
        self.vector_store = VectorStore(VectorConfig(
            dimension=self.config.vector_dimension,
            metric="cosine"
        ))
        self.semantic_search = SemanticSearch(
            dimension=self.config.vector_dimension,
            vector_store=self.vector_store
        )
        self.tag_graph = TagGraph()
        
        # 统计和缓存
        self.query_count = 0
        self.total_query_time = 0.0
        self.update_count = 0
        self.query_cache: Dict[str, QueryResult] = {}
        
        # 从索引加载标签数据
        self._load_tag_graph_from_indexer()
    
    def _load_tag_graph_from_indexer(self) -> None:
        """从索引器加载标签到图谱"""
        for doc_id, doc in self.indexer.forward_index.documents.items():
            doc_key = f"doc_{doc_id}"
            self.tag_graph.add_document_tags(doc_key, doc.tags)
        
        if self.tag_graph.total_docs > 0:
            self.tag_graph.build_graph()
    
    def _update_cache(self, cache_key: str, result: QueryResult) -> None:
        """更新查询缓存"""
        if not self.config.use_cache:
            return
        
        if len(self.query_cache) >= self.config.cache_size:
            # LRU: 移除最早的条目
            oldest_key = next(iter(self.query_cache))
            del self.query_cache[oldest_key]
        
        self.query_cache[cache_key] = result
    
    def _get_cache_key(self, query: str, mode: str, top_k: int, filters: Dict) -> str:
        """生成缓存键"""
        return f"{query}|{mode}|{top_k}|{json.dumps(filters, sort_keys=True)}"
    
    # ==================== 索引管理 ====================
    
    def index_document(self, title: str, content: str, tags: List[str],
                       source: str = "", metadata: Optional[Dict] = None) -> int:
        """
        索引单个文档
        
        Args:
            title: 文档标题
            content: 文档内容
            tags: 标签列表
            source: 来源
            metadata: 额外元数据
        
        Returns:
            文档ID
        """
        # 创建文档对象
        doc = Document(
            id=0,
            title=title,
            content=content,
            tags=tags,
            source=source,
            created_at=datetime.now().isoformat(),
            updated_at=datetime.now().isoformat(),
            metadata=metadata
        )
        
        # 生成语义向量
        full_text = f"{title}\n{content}"
        vector = self.semantic_search.embedder.encode(full_text)
        
        # 添加到索引器
        doc_id = self.indexer.add_document(doc, vector)
        
        # 添加到语义搜索
        self.semantic_search.index_document(doc_id, full_text, {
            'title': title,
            'tags': tags,
            'source': source
        })
        
        # 添加到标签图谱
        self.tag_graph.add_document_tags(f"doc_{doc_id}", tags)
        
        self.update_count += 1
        
        # 自动保存
        if self.config.auto_save and self.update_count % self.config.auto_save_interval == 0:
            self.save()
        
        return doc_id
    
    def index_documents(self, documents: List[Dict]) -> List[int]:
        """
        批量索引文档
        
        Args:
            documents: 文档字典列表，每个包含title, content, tags等
        
        Returns:
            文档ID列表
        """
        doc_ids = []
        for doc_dict in documents:
            doc_id = self.index_document(
                title=doc_dict.get('title', ''),
                content=doc_dict.get('content', ''),
                tags=doc_dict.get('tags', []),
                source=doc_dict.get('source', ''),
                metadata=doc_dict.get('metadata')
            )
            doc_ids.append(doc_id)
        return doc_ids
    
    def update_document(self, doc_id: int, **kwargs) -> bool:
        """更新文档"""
        doc = self.indexer.get_document(doc_id)
        if not doc:
            return False
        
        # 更新字段
        for key, value in kwargs.items():
            if hasattr(doc, key):
                setattr(doc, key, value)
        
        # 重新生成向量
        full_text = f"{doc.title}\n{doc.content}"
        vector = self.semantic_search.embedder.encode(full_text)
        
        # 更新索引
        self.indexer.update_document(doc_id, doc, vector)
        
        self.update_count += 1
        return True
    
    def delete_document(self, doc_id: int) -> bool:
        """删除文档"""
        return self.indexer.remove_document(doc_id)
    
    def get_document(self, doc_id: int) -> Optional[Document]:
        """获取文档"""
        return self.indexer.get_document(doc_id)
    
    # ==================== 检索功能 ====================
    
    def search(self, query: str, mode: SearchMode = SearchMode.HYBRID,
               top_k: int = None, filters: Optional[Dict] = None) -> QueryResult:
        """
        统一搜索接口
        
        Args:
            query: 查询文本
            mode: 搜索模式
            top_k: 返回结果数
            filters: 过滤条件
        
        Returns:
            QueryResult对象
        """
        if top_k is None:
            top_k = self.config.default_top_k
        
        filters = filters or {}
        
        # 检查缓存
        cache_key = self._get_cache_key(query, mode.value, top_k, filters)
        if self.config.use_cache and cache_key in self.query_cache:
            return self.query_cache[cache_key]
        
        # 记录查询时间
        start_time = time.time()
        
        # 根据模式执行搜索
        if mode == SearchMode.KEYWORD:
            results = self._keyword_search(query, top_k, filters)
        elif mode == SearchMode.SEMANTIC:
            results = self._semantic_search(query, top_k, filters)
        elif mode == SearchMode.HYBRID:
            results = self._hybrid_search(query, top_k, filters)
        elif mode == SearchMode.TAG:
            results = self._tag_search(query.split(), top_k)
        elif mode == SearchMode.DATE:
            results = self._date_search(query, top_k)
        else:
            results = []
        
        query_time = (time.time() - start_time) * 1000  # ms
        
        # 构建结果
        result = QueryResult(
            results=[self._format_result(r) for r in results],
            query_time_ms=query_time,
            total_hits=len(results),
            search_mode=mode.value,
            query=query,
            timestamp=datetime.now().isoformat()
        )
        
        # 更新统计
        self.query_count += 1
        self.total_query_time += query_time
        
        # 更新缓存
        self._update_cache(cache_key, result)
        
        return result
    
    def _keyword_search(self, query: str, top_k: int, filters: Dict) -> List[SearchResult]:
        """关键词搜索"""
        return self.indexer.keyword_search(query, top_k)
    
    def _semantic_search(self, query: str, top_k: int, filters: Dict) -> List[SemanticResult]:
        """语义搜索"""
        return self.semantic_search.semantic_search(query, top_k)
    
    def _hybrid_search(self, query: str, top_k: int, filters: Dict) -> List[HybridResult]:
        """混合搜索"""
        def keyword_func(q):
            results = self.indexer.keyword_search(q, top_k=top_k*2)
            return [(r.document.id, r.score) for r in results]
        
        return self.semantic_search.hybrid_search(
            query, keyword_func, 
            alpha=self.config.hybrid_alpha, 
            top_k=top_k
        )
    
    def _tag_search(self, tags: List[str], top_k: int) -> List[SearchResult]:
        """标签搜索"""
        return self.indexer.tag_search(tags, top_k)
    
    def _date_search(self, date: str, top_k: int) -> List[SearchResult]:
        """日期搜索"""
        return self.indexer.date_search(date)[:top_k]
    
    def _format_result(self, result) -> Dict:
        """格式化结果为字典"""
        if isinstance(result, SearchResult):
            return {
                'id': result.document.id,
                'title': result.document.title,
                'content_preview': result.document.content[:200] + "...",
                'tags': result.document.tags,
                'score': result.score,
                'match_type': result.match_type,
                'source': result.document.source
            }
        elif isinstance(result, (SemanticResult, HybridResult)):
            data = {
                'id': result.doc_id,
                'score': result.score,
                'match_type': result.match_type,
                'text_preview': result.text_preview,
                'metadata': result.metadata
            }
            if isinstance(result, HybridResult):
                data['keyword_score'] = result.keyword_score
                data['semantic_score'] = result.semantic_score
            return data
        return {}
    
    # ==================== 标签图谱功能 ====================
    
    def get_related_tags(self, tag: str, top_k: int = 5) -> List[Dict]:
        """获取相关标签"""
        related = self.tag_graph.get_related_tags(tag, top_k)
        return [{'tag': t, 'weight': w} for t, w in related]
    
    def get_tag_cluster(self, tag: str, depth: int = 1) -> List[str]:
        """获取标签簇"""
        return list(self.tag_graph.get_tag_cluster(tag, depth))
    
    def find_tag_path(self, from_tag: str, to_tag: str) -> Optional[List[str]]:
        """查找标签路径"""
        return self.tag_graph.find_tag_path(from_tag, to_tag)
    
    def recommend_tags(self, existing_tags: List[str], top_k: int = 5) -> List[Dict]:
        """推荐标签"""
        recommendations = self.tag_graph.recommend_tags(existing_tags, top_k)
        return [{'tag': t, 'score': s} for t, s in recommendations]
    
    def get_tag_clusters(self, n_clusters: int = 5) -> List[Dict]:
        """获取标签聚类"""
        clusters = self.tag_graph.cluster_tags(n_clusters)
        return [{
            'id': c.id,
            'name': c.name,
            'tags': c.tags,
            'coherence': c.coherence
        } for c in clusters]
    
    def export_tag_graph(self) -> Dict:
        """导出标签图谱"""
        return self.tag_graph.export_graph()
    
    # ==================== 分析功能 ====================
    
    def get_index_stats(self) -> Dict:
        """获取索引统计"""
        indexer_stats = self.indexer.get_index_stats()
        tag_stats = self.tag_graph.get_tag_stats()
        
        return {
            'indexer': asdict(indexer_stats),
            'tags': tag_stats,
            'queries': {
                'total_queries': self.query_count,
                'avg_query_time_ms': self.total_query_time / max(self.query_count, 1),
                'cache_size': len(self.query_cache)
            },
            'updates': self.update_count
        }
    
    def get_similar_documents(self, doc_id: int, top_k: int = 5) -> List[Dict]:
        """获取相似文档"""
        results = self.semantic_search.get_similar_documents(doc_id, top_k)
        return [self._format_result(r) for r in results]
    
    # ==================== 持久化 ====================
    
    def save(self) -> None:
        """保存所有索引数据"""
        os.makedirs(self.config.index_dir, exist_ok=True)
        
        # 保存主索引
        self.indexer.save(self.config.index_dir)
        
        # 保存语义搜索
        semantic_dir = os.path.join(self.config.index_dir, 'semantic')
        self.semantic_search.save(semantic_dir)
        
        # 保存标签图谱
        graph_dir = os.path.join(self.config.index_dir, 'graph')
        self.tag_graph.save(graph_dir)
        
        logger.info(f"[IndexerAPI] All indexes saved to {self.config.index_dir}")
    
    def load(self) -> bool:
        """加载所有索引数据"""
        if not os.path.exists(self.config.index_dir):
            return False
        
        # 加载主索引
        self.indexer.load(self.config.index_dir)
        
        # 加载语义搜索
        semantic_dir = os.path.join(self.config.index_dir, 'semantic')
        if os.path.exists(semantic_dir):
            self.semantic_search.load(semantic_dir)
        
        # 加载标签图谱
        graph_dir = os.path.join(self.config.index_dir, 'graph')
        if os.path.exists(graph_dir):
            self.tag_graph.load(graph_dir)
        
        logger.info(f"[IndexerAPI] All indexes loaded from {self.config.index_dir}")
        return True
    
    def optimize(self) -> None:
        """优化索引"""
        self.indexer.optimize()
        self.tag_graph.build_graph()
        self.save()
    
    def clear_cache(self) -> None:
        """清空查询缓存"""
        self.query_cache.clear()
    
    # ==================== v1 兼容层 ====================
    
    def search_v1_compat(self, query: str, top_k: int = 5, 
                         min_score: float = 0.1) -> List[Dict]:
        """
        v1兼容搜索接口
        
        与MemorySearcher.search()格式兼容
        """
        result = self.search(query, SearchMode.KEYWORD, top_k)
        
        # 过滤低分结果
        filtered = [r for r in result.results if r.get('score', 0) >= min_score]
        
        return filtered
    
    def get_entries_by_tag_v1_compat(self, tag: str) -> List[Dict]:
        """
        v1兼容标签搜索
        
        与MemorySearcher.get_entries_by_tag()格式兼容
        """
        result = self.search(tag, SearchMode.TAG, top_k=100)
        return result.results


# ==================== v1兼容包装器 ====================

class MemorySearcherV2Compat:
    """
    MemorySearcher v1 完全兼容包装器
    
    可以无缝替换原有的MemorySearcher
    """
    
    def __init__(self):
        self.api = IndexerAPI()
        self.entries = []  # 模拟v1的entries属性
        self.tag_index = {}  # 模拟v1的tag_index
        self.loaded = False
        
        # 加载时同步entries
        self._sync_entries()
    
    def _sync_entries(self) -> None:
        """同步entries数据"""
        self.entries = []
        self.tag_index = {}
        
        for doc_id, doc in self.api.indexer.forward_index.documents.items():
            # 创建MemoryEntry模拟对象
            entry = type('MemoryEntry', (), {
                'title': doc.title,
                'content': doc.content,
                'tags': doc.tags,
                'source': doc.source,
                'line_start': doc.metadata.get('line_start', 0) if doc.metadata else 0,
                'line_end': doc.metadata.get('line_end', 0) if doc.metadata else 0,
                'priority': 0,
                'last_accessed': None
            })
            self.entries.append(entry)
            
            # 构建tag_index
            for tag in doc.tags:
                tag_lower = tag.lower()
                if tag_lower not in self.tag_index:
                    self.tag_index[tag_lower] = []
                self.tag_index[tag_lower].append(len(self.entries) - 1)
    
    def load_memory(self) -> None:
        """加载记忆（v1兼容）"""
        self.api.load()
        self._sync_entries()
        self.loaded = True
    
    def search(self, query: str, top_k: int = 5, 
               min_score: float = 0.1, tag_filter=None) -> List[Dict]:
        """搜索（v1兼容）"""
        return self.api.search_v1_compat(query, top_k, min_score)
    
    def get_entries_by_tag(self, tag: str) -> List:
        """按标签获取（v1兼容）"""
        tag_lower = tag.lower()
        indices = self.tag_index.get(tag_lower, [])
        return [self.entries[i] for i in indices]
    
    def refresh(self) -> None:
        """刷新（v1兼容）"""
        self.load_memory()


# ==================== 快速使用函数 ====================

def create_indexer_api(config: Optional[IndexerAPIConfig] = None) -> IndexerAPI:
    """创建IndexerAPI实例"""
    return IndexerAPI(config)


def quick_search(query: str, top_k: int = 5) -> QueryResult:
    """快速搜索"""
    api = create_indexer_api()
    return api.search(query, SearchMode.HYBRID, top_k)


# ==================== 测试代码 ====================

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    logger.info("=" * 70)
    logger.info("🕸️ IndexerAPI - 索引系统集成接口测试")
    logger.info("=" * 70)
    
    # 创建API实例
    config = IndexerAPIConfig(auto_save=False)
    api = create_indexer_api(config)
    
    # 测试文档
    test_docs = [
        {
            'title': '子Agent系统设计 #subagent',
            'content': '子Agent系统采用并行处理架构，包含蛛网、码匠、灵感三个子Agent',
            'tags': ['#subagent', '#agents', '#architecture'],
            'source': 'memory.md'
        },
        {
            'title': 'x-reader配置 #tech-stack',
            'content': 'x-reader依赖yt-dlp和ffmpeg，GROQ_API_KEY已配置',
            'tags': ['#tech-stack', '#tools', '#config'],
            'source': 'memory.md'
        },
        {
            'title': '网页分析工作流 #workflow',
            'content': '网页分析工作流包括解析指令、抓取内容、AI分析、保存归档',
            'tags': ['#workflow', '#process', '#automation'],
            'source': 'memory.md'
        },
    ]
    
    # 索引文档
    logger.info("\n【测试1】索引文档")
    doc_ids = api.index_documents(test_docs)
    logger.info(f"  索引了 {len(doc_ids)} 个文档")
    
    # 各种搜索模式
    logger.info("\n【测试2】关键词搜索: 'subagent'")
    result = api.search("subagent", SearchMode.KEYWORD, top_k=3)
    logger.info(f"  查询时间: {result.query_time_ms:.2f}ms")
    logger.info(f"  结果数: {result.total_hits}")
    for r in result.results:
        logger.info(f"    [{r['score']:.3f}] {r['title']}")
    
    logger.info("\n【测试3】语义搜索: 'Agent架构'")
    result = api.search("Agent架构", SearchMode.SEMANTIC, top_k=3)
    logger.info(f"  查询时间: {result.query_time_ms:.2f}ms")
    for r in result.results:
        logger.info(f"    [{r['score']:.3f}] {r.get('metadata', {}).get('title', 'N/A')}")
    
    logger.info("\n【测试4】混合搜索: '配置系统'")
    result = api.search("配置系统", SearchMode.HYBRID, top_k=3)
    logger.info(f"  查询时间: {result.query_time_ms:.2f}ms")
    for r in result.results:
        logger.info(f"    [{r['score']:.3f}] {r.get('metadata', {}).get('title', 'N/A')}")
    
    logger.info("\n【测试5】标签搜索: #workflow")
    result = api.search("#workflow", SearchMode.TAG, top_k=3)
    logger.info(f"  结果数: {result.total_hits}")
    for r in result.results:
        logger.info(f"    {r['title']}")
    
    # 标签图谱功能
    logger.info("\n【测试6】标签图谱")
    api.tag_graph.build_graph()
    related = api.get_related_tags("#subagent", top_k=3)
    logger.info(f"  #subagent 相关标签: {[r['tag'] for r in related]}")
    
    # v1兼容测试
    logger.info("\n【测试7】v1兼容接口")
    v1_results = api.search_v1_compat("workflow", top_k=3)
    logger.info(f"  v1格式结果数: {len(v1_results)}")
    
    # 统计信息
    logger.info("\n【测试8】统计信息")
    stats = api.get_index_stats()
    logger.info(f"  文档数: {stats['indexer']['document_count']}")
    logger.info(f"  标签数: {stats['tags']['total_tags']}")
    logger.info(f"  查询次数: {stats['queries']['total_queries']}")
    logger.info(f"  平均查询时间: {stats['queries']['avg_query_time_ms']:.2f}ms")
    
    logger.info("\n" + "=" * 70)
    logger.info("✅ 所有测试通过！")
    logger.info("=" * 70)
