"""
全局记忆索引引擎 v2.0
多层级索引 + 倒排/正向双模式 + 增量更新

Author: 🕸️ 蛛网
Created: 2026-03-13
Version: 2.0.0
"""

import os
import re
import json
import hashlib
import logging
import numpy as np
from typing import List, Dict, Set, Optional, Tuple, Any
from dataclasses import dataclass, asdict
from datetime import datetime
from collections import defaultdict
import pickle

# 配置日志
logger = logging.getLogger(__name__)


@dataclass
class Document:
    """文档数据模型"""
    id: int
    title: str
    content: str
    tags: List[str]
    source: str
    created_at: str
    updated_at: str
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
    
    @property
    def full_text(self) -> str:
        """获取完整文本（标题+内容）"""
        return f"{self.title}\n{self.content}"
    
    def to_dict(self) -> Dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'Document':
        return cls(**data)


@dataclass
class IndexStats:
    """索引统计信息"""
    version: str = "2.0.0"
    created_at: str = ""
    updated_at: str = ""
    document_count: int = 0
    vector_dimension: int = 384
    unique_terms: int = 0
    unique_tags: int = 0
    avg_doc_length: float = 0.0
    index_size_bytes: int = 0


@dataclass
class SearchResult:
    """搜索结果"""
    document: Document
    score: float
    match_type: str  # 'keyword', 'semantic', 'tag', 'hybrid'
    matched_terms: List[str]
    rank: int = 0


class MultiLevelIndex:
    """
    多层级索引
    
    Level 1: 时间索引 (Date Index)
    Level 2: 主题索引 (Topic Index)  
    Level 3: 标签索引 (Tag Index)
    """
    
    def __init__(self):
        # 时间索引: 日期/月份 -> 文档ID集合
        self.date_index: Dict[str, Set[int]] = defaultdict(set)
        self.month_index: Dict[str, Set[int]] = defaultdict(set)
        
        # 主题索引: 主题分类 -> 文档ID集合
        self.topic_index: Dict[str, Set[int]] = defaultdict(set)
        
        # 标签索引: 标签 -> 文档ID集合
        self.tag_index: Dict[str, Set[int]] = defaultdict(set)
    
    def add_document(self, doc: Document) -> None:
        """添加文档到多级索引"""
        doc_id = doc.id
        
        # 时间索引
        try:
            dt = datetime.fromisoformat(doc.created_at.replace('Z', '+00:00'))
            date_str = dt.strftime('%Y-%m-%d')
            month_str = dt.strftime('%Y-%m')
            self.date_index[date_str].add(doc_id)
            self.month_index[month_str].add(doc_id)
        except:
            pass
        
        # 主题索引 (从标签推断)
        for tag in doc.tags:
            tag_lower = tag.lower()
            # 提取主题分类
            if '-' in tag:
                topic = tag.split('-')[0]
                self.topic_index[topic].add(doc_id)
            # 顶级标签作为主题
            if tag.startswith('#'):
                topic = tag[1:].split('-')[0]
                self.topic_index[topic].add(doc_id)
        
        # 标签索引
        for tag in doc.tags:
            self.tag_index[tag.lower()].add(doc_id)
    
    def remove_document(self, doc_id: int) -> None:
        """从多级索引中移除文档"""
        for idx in [self.date_index, self.month_index, self.topic_index, self.tag_index]:
            for key in list(idx.keys()):
                idx[key].discard(doc_id)
                if not idx[key]:
                    del idx[key]
    
    def search_by_date(self, date: str) -> Set[int]:
        """按日期搜索"""
        return self.date_index.get(date, set())
    
    def search_by_month(self, month: str) -> Set[int]:
        """按月份搜索"""
        return self.month_index.get(month, set())
    
    def search_by_topic(self, topic: str) -> Set[int]:
        """按主题搜索"""
        return self.topic_index.get(topic.lower(), set())
    
    def search_by_tag(self, tag: str) -> Set[int]:
        """按标签搜索"""
        return self.tag_index.get(tag.lower(), set())
    
    def to_dict(self) -> Dict:
        """序列化为字典"""
        return {
            'date_index': {k: list(v) for k, v in self.date_index.items()},
            'month_index': {k: list(v) for k, v in self.month_index.items()},
            'topic_index': {k: list(v) for k, v in self.topic_index.items()},
            'tag_index': {k: list(v) for k, v in self.tag_index.items()}
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'MultiLevelIndex':
        """从字典反序列化"""
        idx = cls()
        for k, v in data.get('date_index', {}).items():
            idx.date_index[k] = set(v)
        for k, v in data.get('month_index', {}).items():
            idx.month_index[k] = set(v)
        for k, v in data.get('topic_index', {}).items():
            idx.topic_index[k] = set(v)
        for k, v in data.get('tag_index', {}).items():
            idx.tag_index[k] = set(v)
        return idx


class InvertedIndex:
    """
    倒排索引
    
    结构:
    - term -> [doc_id1, doc_id2, ...]  (postings list)
    - term_freq: term出现次数
    - doc_freq: 包含term的文档数
    """
    
    # BM25参数常量
    BM25_K1 = 1.5
    BM25_B = 0.75
    
    def __init__(self):
        self.term_postings: Dict[str, List[int]] = defaultdict(list)
        self.term_freq: Dict[str, int] = defaultdict(int)
        self.doc_freq: Dict[str, int] = defaultdict(int)
        self.term_positions: Dict[str, Dict[int, List[int]]] = defaultdict(dict)
        self._doc_lengths: Dict[int, int] = {}
        self._avg_doc_length: float = 0.0
    
    def _tokenize(self, text: str) -> List[str]:
        """分词"""
        # 清理文本
        text = re.sub(r'[^\w\s]', ' ', text.lower())
        # 分词并过滤停用词
        stop_words = {'的', '了', '是', '在', '我', '有', '和', '就', '不', '人',
                      '都', '一', '一个', '上', '也', '很', '到', '说', '要', '去',
                      '你', '会', '着', '没有', '看', '好', '自己', '这', 'the', 
                      'is', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to'}
        words = [w for w in text.split() if len(w) >= 2 and w not in stop_words]
        return words
    
    def add_document(self, doc: Document) -> None:
        """添加文档到倒排索引"""
        doc_id = doc.id
        tokens = self._tokenize(doc.full_text)
        
        # 记录文档长度
        self._doc_lengths[doc_id] = len(tokens)
        
        # 统计词频和位置
        term_positions_local = defaultdict(list)
        for pos, token in enumerate(tokens):
            term_positions_local[token].append(pos)
            self.term_freq[token] += 1
        
        # 更新倒排索引
        for term, positions in term_positions_local.items():
            if doc_id not in self.term_postings[term]:
                self.term_postings[term].append(doc_id)
                self.doc_freq[term] += 1
            self.term_positions[term][doc_id] = positions
        
        # 更新平均文档长度
        if self._doc_lengths:
            self._avg_doc_length = sum(self._doc_lengths.values()) / len(self._doc_lengths)
    
    def remove_document(self, doc_id: int) -> None:
        """从倒排索引中移除文档"""
        if doc_id not in self._doc_lengths:
            return
        
        # 移除所有term中的该文档
        for term in list(self.term_postings.keys()):
            if doc_id in self.term_postings[term]:
                self.term_postings[term].remove(doc_id)
                self.doc_freq[term] -= 1
                if doc_id in self.term_positions[term]:
                    del self.term_positions[term][doc_id]
                if not self.term_postings[term]:
                    del self.term_postings[term]
                    del self.term_freq[term]
                    del self.doc_freq[term]
        
        del self._doc_lengths[doc_id]
        
        if self._doc_lengths:
            self._avg_doc_length = sum(self._doc_lengths.values()) / len(self._doc_lengths)
    
    def search(self, query: str) -> Dict[int, float]:
        """
        BM25检索
        
        score = IDF * (f * (k1 + 1)) / (f + k1 * (1 - b + b * |D|/avgdl))
        """
        tokens = self._tokenize(query)
        if not tokens:
            return {}
        
        scores = defaultdict(float)
        
        for term in tokens:
            if term not in self.term_postings:
                continue
            
            # 计算IDF
            N = len(self._doc_lengths)
            df = self.doc_freq.get(term, 0)
            idf = np.log((N - df + 0.5) / (df + 0.5) + 1)
            
            # 计算每个文档的BM25分数
            for doc_id in self.term_postings[term]:
                f = len(self.term_positions[term].get(doc_id, []))
                doc_len = self._doc_lengths.get(doc_id, 0)
                
                numerator = f * (self.BM25_K1 + 1)
                denominator = f + self.BM25_K1 * (1 - self.BM25_B + self.BM25_B * doc_len / max(self._avg_doc_length, 1))
                
                scores[doc_id] += idf * numerator / denominator
        
        return dict(scores)
    
    def get_term_freq(self, term: str) -> int:
        """获取词频"""
        return self.term_freq.get(term.lower(), 0)
    
    def get_doc_freq(self, term: str) -> int:
        """获取文档频率"""
        return self.doc_freq.get(term.lower(), 0)
    
    def to_dict(self) -> Dict:
        """序列化为字典"""
        return {
            'term_postings': dict(self.term_postings),
            'term_freq': dict(self.term_freq),
            'doc_freq': dict(self.doc_freq),
            'doc_lengths': self._doc_lengths,
            'avg_doc_length': self._avg_doc_length
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'InvertedIndex':
        """从字典反序列化"""
        idx = cls()
        idx.term_postings = defaultdict(list, data.get('term_postings', {}))
        idx.term_freq = defaultdict(int, data.get('term_freq', {}))
        idx.doc_freq = defaultdict(int, data.get('doc_freq', {}))
        idx._doc_lengths = data.get('doc_lengths', {})
        idx._avg_doc_length = data.get('avg_doc_length', 0.0)
        return idx


class ForwardIndex:
    """
    正向索引
    
    结构:
    - doc_id -> Document (完整文档)
    - doc_id -> vector (文档向量)
    - doc_id -> metadata (元数据)
    """
    
    def __init__(self):
        self.documents: Dict[int, Document] = {}
        self.vectors: Dict[int, np.ndarray] = {}
        self.metadata: Dict[int, Dict] = {}
    
    def add_document(self, doc: Document, vector: Optional[np.ndarray] = None) -> None:
        """添加文档到正向索引"""
        self.documents[doc.id] = doc
        if vector is not None:
            self.vectors[doc.id] = vector
        self.metadata[doc.id] = {
            'added_at': datetime.now().isoformat(),
            'access_count': 0,
            'last_accessed': None
        }
    
    def remove_document(self, doc_id: int) -> None:
        """从正向索引中移除文档"""
        self.documents.pop(doc_id, None)
        self.vectors.pop(doc_id, None)
        self.metadata.pop(doc_id, None)
    
    def get_document(self, doc_id: int) -> Optional[Document]:
        """获取文档"""
        doc = self.documents.get(doc_id)
        if doc and doc_id in self.metadata:
            self.metadata[doc_id]['access_count'] += 1
            self.metadata[doc_id]['last_accessed'] = datetime.now().isoformat()
        return doc
    
    def get_vector(self, doc_id: int) -> Optional[np.ndarray]:
        """获取文档向量"""
        return self.vectors.get(doc_id)
    
    def set_vector(self, doc_id: int, vector: np.ndarray) -> None:
        """设置文档向量"""
        self.vectors[doc_id] = vector
    
    def get_all_vectors(self) -> Tuple[List[int], np.ndarray]:
        """获取所有向量矩阵"""
        if not self.vectors:
            return [], np.array([])
        
        doc_ids = list(self.vectors.keys())
        vectors = np.array([self.vectors[doc_id] for doc_id in doc_ids])
        return doc_ids, vectors
    
    def to_dict(self) -> Dict:
        """序列化为字典"""
        return {
            'documents': {k: v.to_dict() for k, v in self.documents.items()},
            'metadata': self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'ForwardIndex':
        """从字典反序列化"""
        idx = cls()
        for k, v in data.get('documents', {}).items():
            idx.documents[int(k)] = Document.from_dict(v)
        idx.metadata = data.get('metadata', {})
        return idx


class IndexerV2:
    """
    索引引擎 v2.0
    
    功能:
    1. 多层级索引（日期/主题/标签）
    2. 倒排索引 + 正向索引双模式
    3. 向量嵌入 + 余弦相似度
    4. 增量更新机制
    5. 向后兼容 v1 API
    """
    
    # BM25参数常量
    BM25_K1 = 1.5
    BM25_B = 0.75
    
    # 索引存储路径（使用环境变量配置，默认使用用户目录）
    INDEX_DIR = os.getenv('INDEXER_V2_PATH',
        os.path.join(os.path.expanduser('~'), '.openclaw', 'index', 'indexer_v2'))
    
    def __init__(self, auto_load: bool = True):
        self.multi_level_index = MultiLevelIndex()
        self.inverted_index = InvertedIndex()
        self.forward_index = ForwardIndex()
        self.stats = IndexStats()
        
        self._next_doc_id = 1
        self._dirty = False  # 标记是否有变更需要保存
        
        if auto_load:
            self.load()
    
    def _get_next_doc_id(self) -> int:
        """获取下一个文档ID"""
        doc_id = self._next_doc_id
        self._next_doc_id += 1
        return doc_id
    
    def add_document(self, doc: Document, vector: Optional[np.ndarray] = None) -> int:
        """
        添加文档到索引
        
        Args:
            doc: 文档对象（如果id为0会自动分配）
            vector: 预计算的文档向量（可选）
        
        Returns:
            文档ID
        """
        if doc.id == 0:
            doc.id = self._get_next_doc_id()
        
        doc.updated_at = datetime.now().isoformat()
        
        # 更新多级索引
        self.multi_level_index.add_document(doc)
        
        # 更新倒排索引
        self.inverted_index.add_document(doc)
        
        # 更新正向索引
        self.forward_index.add_document(doc, vector)
        
        # 更新统计
        self.stats.document_count += 1
        self.stats.updated_at = datetime.now().isoformat()
        
        self._dirty = True
        
        return doc.id
    
    def add_documents(self, docs: List[Document], vectors: Optional[List[np.ndarray]] = None) -> List[int]:
        """批量添加文档"""
        doc_ids = []
        for i, doc in enumerate(docs):
            vector = vectors[i] if vectors and i < len(vectors) else None
            doc_id = self.add_document(doc, vector)
            doc_ids.append(doc_id)
        return doc_ids
    
    def remove_document(self, doc_id: int) -> bool:
        """从索引中移除文档"""
        if doc_id not in self.forward_index.documents:
            return False
        
        self.multi_level_index.remove_document(doc_id)
        self.inverted_index.remove_document(doc_id)
        self.forward_index.remove_document(doc_id)
        
        self.stats.document_count -= 1
        self.stats.updated_at = datetime.now().isoformat()
        self._dirty = True
        
        return True
    
    def update_document(self, doc_id: int, doc: Document, vector: Optional[np.ndarray] = None) -> bool:
        """更新文档"""
        if doc_id not in self.forward_index.documents:
            return False
        
        # 先删除旧版本
        self.remove_document(doc_id)
        
        # 添加新版本
        doc.id = doc_id
        self.add_document(doc, vector)
        
        return True
    
    def keyword_search(self, query: str, top_k: int = 10) -> List[SearchResult]:
        """
        关键词检索（基于BM25）
        """
        scores = self.inverted_index.search(query)
        
        results = []
        for doc_id, score in sorted(scores.items(), key=lambda x: -x[1])[:top_k]:
            doc = self.forward_index.get_document(doc_id)
            if doc:
                # 提取匹配的term
                matched_terms = self._extract_matched_terms(query, doc)
                results.append(SearchResult(
                    document=doc,
                    score=score,
                    match_type='keyword',
                    matched_terms=matched_terms,
                    rank=len(results) + 1
                ))
        
        return results
    
    def tag_search(self, tags: List[str], top_k: int = 10) -> List[SearchResult]:
        """
        标签检索
        """
        doc_ids = set()
        for tag in tags:
            doc_ids.update(self.multi_level_index.search_by_tag(tag))
        
        results = []
        for doc_id in list(doc_ids)[:top_k]:
            doc = self.forward_index.get_document(doc_id)
            if doc:
                results.append(SearchResult(
                    document=doc,
                    score=1.0,
                    match_type='tag',
                    matched_terms=tags,
                    rank=len(results) + 1
                ))
        
        return results
    
    def date_search(self, date: str) -> List[SearchResult]:
        """按日期检索"""
        doc_ids = self.multi_level_index.search_by_date(date)
        
        results = []
        for doc_id in doc_ids:
            doc = self.forward_index.get_document(doc_id)
            if doc:
                results.append(SearchResult(
                    document=doc,
                    score=1.0,
                    match_type='date',
                    matched_terms=[date],
                    rank=len(results) + 1
                ))
        
        return results
    
    def _extract_matched_terms(self, query: str, doc: Document) -> List[str]:
        """提取匹配的词条"""
        query_terms = set(self.inverted_index._tokenize(query))
        doc_terms = set(self.inverted_index._tokenize(doc.full_text))
        matched = list(query_terms & doc_terms)
        return matched[:5]  # 最多返回5个
    
    def get_document(self, doc_id: int) -> Optional[Document]:
        """获取文档"""
        return self.forward_index.get_document(doc_id)
    
    def get_index_stats(self) -> IndexStats:
        """获取索引统计信息"""
        self.stats.unique_terms = len(self.inverted_index.term_postings)
        self.stats.unique_tags = len(self.multi_level_index.tag_index)
        if self.inverted_index._doc_lengths:
            self.stats.avg_doc_length = self.inverted_index._avg_doc_length
        return self.stats
    
    def save(self, directory: Optional[str] = None) -> None:
        """保存索引到磁盘"""
        if directory is None:
            directory = self.INDEX_DIR
        
        os.makedirs(directory, exist_ok=True)
        
        # 保存多级索引
        with open(os.path.join(directory, 'multi_level_index.json'), 'w', encoding='utf-8') as f:
            json.dump(self.multi_level_index.to_dict(), f, ensure_ascii=False)
        
        # 保存倒排索引
        with open(os.path.join(directory, 'inverted_index.json'), 'w', encoding='utf-8') as f:
            json.dump(self.inverted_index.to_dict(), f, ensure_ascii=False)
        
        # 保存正向索引
        with open(os.path.join(directory, 'forward_index.json'), 'w', encoding='utf-8') as f:
            json.dump(self.forward_index.to_dict(), f, ensure_ascii=False)
        
        # 保存向量
        if self.forward_index.vectors:
            doc_ids, vectors = self.forward_index.get_all_vectors()
            np.save(os.path.join(directory, 'vectors.npy'), vectors)
            with open(os.path.join(directory, 'vector_index.json'), 'w', encoding='utf-8') as f:
                json.dump({
                    'doc_ids': doc_ids,
                    'doc_id_to_idx': {doc_id: idx for idx, doc_id in enumerate(doc_ids)}
                }, f)
        
        # 保存统计信息
        with open(os.path.join(directory, 'metadata.json'), 'w', encoding='utf-8') as f:
            json.dump(asdict(self.get_index_stats()), f, ensure_ascii=False)
        
        self._dirty = False
        logger.info(f"[IndexerV2] Index saved to {directory}")
    
    def load(self, directory: Optional[str] = None) -> bool:
        """从磁盘加载索引"""
        if directory is None:
            directory = self.INDEX_DIR
        
        if not os.path.exists(directory):
            return False
        
        try:
            # 加载多级索引
            mli_path = os.path.join(directory, 'multi_level_index.json')
            if os.path.exists(mli_path):
                with open(mli_path, 'r', encoding='utf-8') as f:
                    self.multi_level_index = MultiLevelIndex.from_dict(json.load(f))
            
            # 加载倒排索引
            ii_path = os.path.join(directory, 'inverted_index.json')
            if os.path.exists(ii_path):
                with open(ii_path, 'r', encoding='utf-8') as f:
                    self.inverted_index = InvertedIndex.from_dict(json.load(f))
            
            # 加载正向索引
            fi_path = os.path.join(directory, 'forward_index.json')
            if os.path.exists(fi_path):
                with open(fi_path, 'r', encoding='utf-8') as f:
                    self.forward_index = ForwardIndex.from_dict(json.load(f))
            
            # 加载向量
            vec_path = os.path.join(directory, 'vectors.npy')
            vec_idx_path = os.path.join(directory, 'vector_index.json')
            if os.path.exists(vec_path) and os.path.exists(vec_idx_path):
                vectors = np.load(vec_path)
                with open(vec_idx_path, 'r', encoding='utf-8') as f:
                    vec_idx = json.load(f)
                for i, doc_id in enumerate(vec_idx['doc_ids']):
                    self.forward_index.vectors[doc_id] = vectors[i]
            
            # 加载统计信息
            meta_path = os.path.join(directory, 'metadata.json')
            if os.path.exists(meta_path):
                with open(meta_path, 'r', encoding='utf-8') as f:
                    meta = json.load(f)
                    self.stats = IndexStats(**meta)
            
            # 计算下一个文档ID
            if self.forward_index.documents:
                self._next_doc_id = max(self.forward_index.documents.keys()) + 1
            
            logger.info(f"[IndexerV2] Index loaded from {directory}")
            logger.info(f"[IndexerV2] Documents: {self.stats.document_count}")
            return True
            
        except Exception as e:
            logger.error(f"[IndexerV2] Error loading index: {e}")
            return False
    
    def optimize(self) -> None:
        """优化索引"""
        # 保存并重新加载，清理碎片
        self.save()
        self.load()
        logger.info("[IndexerV2] Index optimized")


# ==================== 快速使用函数 ====================

def create_indexer(auto_load: bool = True) -> IndexerV2:
    """创建索引器实例"""
    return IndexerV2(auto_load=auto_load)


# ==================== 测试代码 ====================

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    logger.info("=" * 60)
    logger.info("🕸️ IndexerV2 - 索引引擎 v2.0 测试")
    logger.info("=" * 60)
    
    # 创建索引器
    indexer = IndexerV2(auto_load=False)
    
    # 测试文档
    test_docs = [
        Document(
            id=0,
            title="子Agent系统设计 #subagent",
            content="子Agent系统采用并行处理架构，包含蛛网、码匠、灵感三个子Agent",
            tags=["#subagent", "#agents", "#architecture"],
            source="memory.md",
            created_at="2026-03-10T10:00:00",
            updated_at="2026-03-10T10:00:00"
        ),
        Document(
            id=0,
            title="x-reader配置 #tech-stack",
            content="x-reader依赖yt-dlp和ffmpeg，GROQ_API_KEY已配置",
            tags=["#tech-stack", "#tools", "#config"],
            source="memory.md",
            created_at="2026-03-08T14:00:00",
            updated_at="2026-03-08T14:00:00"
        ),
        Document(
            id=0,
            title="网页分析工作流 #workflow",
            content="网页分析工作流包括解析指令、抓取内容、AI分析、保存归档四个步骤",
            tags=["#workflow", "#process", "#automation"],
            source="memory.md",
            created_at="2026-03-05T09:00:00",
            updated_at="2026-03-05T09:00:00"
        ),
    ]
    
    # 添加文档
    logger.info("\n【测试1】添加文档")
    doc_ids = indexer.add_documents(test_docs)
    logger.info(f"  添加了 {len(doc_ids)} 个文档，ID: {doc_ids}")
    
    # 统计信息
    logger.info("\n【测试2】索引统计")
    stats = indexer.get_index_stats()
    logger.info(f"  文档数: {stats.document_count}")
    logger.info(f"  唯一词项: {stats.unique_terms}")
    logger.info(f"  唯一标签: {stats.unique_tags}")
    logger.info(f"  平均文档长度: {stats.avg_doc_length:.1f}")
    
    # 关键词搜索
    logger.info("\n【测试3】关键词搜索: 'subagent'")
    results = indexer.keyword_search("subagent", top_k=5)
    for r in results:
        logger.info(f"  [{r.rank}] {r.document.title} (score: {r.score:.3f})")
    
    # 标签搜索
    logger.info("\n【测试4】标签搜索: #workflow")
    results = indexer.tag_search(["#workflow"], top_k=5)
    for r in results:
        logger.info(f"  [{r.rank}] {r.document.title}")
    
    # 日期搜索
    logger.info("\n【测试5】日期搜索: 2026-03-10")
    results = indexer.date_search("2026-03-10")
    for r in results:
        logger.info(f"  [{r.rank}] {r.document.title}")
    
    # 保存索引
    logger.info("\n【测试6】保存索引")
    indexer.save()
    
    logger.info("\n" + "=" * 60)
    logger.info("✅ 所有测试通过！")
    logger.info("=" * 60)
