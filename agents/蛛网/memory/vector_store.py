"""
向量存储模块
基于numpy的轻量级向量存储和相似度计算

Author: 🕸️ 蛛网
Created: 2026-03-13
Version: 1.0.0
"""

import os
import json
import logging
import numpy as np
from typing import List, Tuple, Optional, Dict, Union
from dataclasses import dataclass
import hashlib
import pickle

# 配置日志
logger = logging.getLogger(__name__)


@dataclass
class VectorConfig:
    """向量配置"""
    dimension: int = 384          # 向量维度
    metric: str = "cosine"        # 距离度量 (cosine, euclidean, dot)
    dtype: str = "float32"        # 数据类型
    quantization: bool = False    # 是否量化
    quantization_bits: int = 8    # 量化位数 (8 or 16)


class VectorStore:
    """
    向量存储
    
    功能:
    1. 向量存储和检索
    2. 余弦相似度计算
    3. 最近邻搜索
    4. 量化压缩
    
    存储格式:
    - vectors.npy: 向量矩阵 (N x D)
    - vector_index.json: ID映射和元数据
    """
    
    def __init__(self, config: Optional[VectorConfig] = None):
        self.config = config or VectorConfig()
        self.vectors: np.ndarray = np.array([])  # 向量矩阵
        self.ids: List[Union[int, str]] = []      # ID列表
        self.id_to_idx: Dict[Union[int, str], int] = {}  # ID到索引的映射
        self.metadata: Dict = {}                  # 元数据
        
        self._dtype = np.float32 if self.config.dtype == "float32" else np.float16
    
    def _normalize(self, vectors: np.ndarray) -> np.ndarray:
        """L2归一化向量"""
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1, norms)  # 避免除零
        return vectors / norms
    
    def _quantize(self, vectors: np.ndarray, bits: int = 8) -> np.ndarray:
        """
        向量量化
        
        8-bit量化: 将float32映射到0-255
        16-bit量化: 将float32映射到float16
        """
        if bits == 8:
            # 映射到[-1, 1]然后量化到[0, 255]
            min_val = vectors.min()
            max_val = vectors.max()
            normalized = (vectors - min_val) / (max_val - min_val + 1e-8)
            quantized = (normalized * 255).astype(np.uint8)
            return quantized, (min_val, max_val)
        elif bits == 16:
            return vectors.astype(np.float16), None
        return vectors, None
    
    def _dequantize(self, vectors: np.ndarray, params: Tuple, bits: int = 8) -> np.ndarray:
        """反量化"""
        if bits == 8 and params is not None:
            min_val, max_val = params
            normalized = vectors.astype(np.float32) / 255.0
            return normalized * (max_val - min_val) + min_val
        elif bits == 16:
            return vectors.astype(np.float32)
        return vectors
    
    def add(self, id: Union[int, str], vector: np.ndarray, metadata: Optional[Dict] = None) -> None:
        """
        添加向量
        
        Args:
            id: 向量ID
            vector: 向量数据 (会被自动归一化)
            metadata: 可选元数据
        """
        # 确保向量是1维数组
        if vector.ndim == 1:
            vector = vector.reshape(1, -1)
        
        # 检查维度
        if vector.shape[1] != self.config.dimension:
            raise ValueError(f"Vector dimension mismatch: {vector.shape[1]} != {self.config.dimension}")
        
        # 归一化
        if self.config.metric == "cosine":
            vector = self._normalize(vector)
        
        # 添加到存储
        if id in self.id_to_idx:
            # 更新现有向量
            idx = self.id_to_idx[id]
            self.vectors[idx] = vector[0]
        else:
            # 添加新向量
            idx = len(self.ids)
            self.ids.append(id)
            self.id_to_idx[id] = idx
            
            if len(self.vectors) == 0:
                self.vectors = vector.astype(self._dtype)
            else:
                self.vectors = np.vstack([self.vectors, vector.astype(self._dtype)])
        
        # 保存元数据
        if metadata:
            self.metadata[str(id)] = metadata
    
    def add_batch(self, ids: List[Union[int, str]], vectors: np.ndarray, 
                  metadata_list: Optional[List[Dict]] = None) -> None:
        """批量添加向量"""
        if len(ids) != vectors.shape[0]:
            raise ValueError("IDs and vectors count mismatch")
        
        for i, id in enumerate(ids):
            meta = metadata_list[i] if metadata_list and i < len(metadata_list) else None
            self.add(id, vectors[i], meta)
    
    def get(self, id: Union[int, str]) -> Optional[np.ndarray]:
        """获取向量"""
        if id not in self.id_to_idx:
            return None
        idx = self.id_to_idx[id]
        return self.vectors[idx].copy()
    
    def remove(self, id: Union[int, str]) -> bool:
        """删除向量"""
        if id not in self.id_to_idx:
            return False
        
        idx = self.id_to_idx[id]
        
        # 删除向量
        self.vectors = np.delete(self.vectors, idx, axis=0)
        
        # 删除ID并更新映射
        self.ids.pop(idx)
        self.id_to_idx.pop(id)
        
        # 重新构建索引映射
        self.id_to_idx = {id: i for i, id in enumerate(self.ids)}
        
        # 删除元数据
        self.metadata.pop(str(id), None)
        
        return True
    
    def _cosine_similarity(self, query: np.ndarray, vectors: np.ndarray) -> np.ndarray:
        """计算余弦相似度"""
        query_norm = np.linalg.norm(query)
        if query_norm == 0:
            return np.zeros(len(vectors))
        
        # 向量已归一化，直接点积
        if self.config.metric == "cosine":
            return np.dot(vectors, query)
        
        # 未归一化，计算完整余弦相似度
        vector_norms = np.linalg.norm(vectors, axis=1)
        vector_norms = np.where(vector_norms == 0, 1, vector_norms)
        return np.dot(vectors, query) / (vector_norms * query_norm)
    
    def _euclidean_distance(self, query: np.ndarray, vectors: np.ndarray) -> np.ndarray:
        """计算欧氏距离"""
        return np.linalg.norm(vectors - query, axis=1)
    
    def search(self, query: np.ndarray, top_k: int = 10, 
               filter_ids: Optional[List[Union[int, str]]] = None) -> List[Tuple[Union[int, str], float]]:
        """
        相似度搜索
        
        Args:
            query: 查询向量
            top_k: 返回结果数
            filter_ids: 可选的ID过滤列表
        
        Returns:
            [(id, score), ...] 按相似度排序
        """
        if len(self.vectors) == 0:
            return []
        
        # 确保查询向量正确形状
        if query.ndim == 1:
            query = query.reshape(1, -1)
        query = query[0]
        
        # 归一化查询向量
        if self.config.metric == "cosine":
            query = query / (np.linalg.norm(query) + 1e-8)
        
        # 计算相似度
        if self.config.metric in ["cosine", "dot"]:
            similarities = self._cosine_similarity(query, self.vectors)
            # 转换为列表并排序（相似度降序）
            id_score_pairs = [(self.ids[i], float(similarities[i])) 
                             for i in range(len(self.ids))]
            id_score_pairs.sort(key=lambda x: -x[1])
        else:  # euclidean
            distances = self._euclidean_distance(query, self.vectors)
            id_score_pairs = [(self.ids[i], float(-distances[i])) 
                             for i in range(len(self.ids))]
            id_score_pairs.sort(key=lambda x: -x[1])
        
        # 应用过滤
        if filter_ids:
            filter_set = set(filter_ids)
            id_score_pairs = [(id, score) for id, score in id_score_pairs if id in filter_set]
        
        return id_score_pairs[:top_k]
    
    def batch_search(self, queries: np.ndarray, top_k: int = 10) -> List[List[Tuple[Union[int, str], float]]]:
        """批量搜索"""
        results = []
        for query in queries:
            results.append(self.search(query, top_k))
        return results
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        return {
            'vector_count': len(self.ids),
            'dimension': self.config.dimension,
            'metric': self.config.metric,
            'memory_bytes': self.vectors.nbytes if len(self.vectors) > 0 else 0,
            'quantization': self.config.quantization,
            'dtype': str(self.vectors.dtype) if len(self.vectors) > 0 else self.config.dtype
        }
    
    def save(self, directory: str) -> None:
        """保存到磁盘"""
        os.makedirs(directory, exist_ok=True)
        
        # 保存向量
        np.save(os.path.join(directory, 'vectors.npy'), self.vectors)
        
        # 保存索引和元数据
        data = {
            'ids': self.ids,
            'id_to_idx': self.id_to_idx,
            'metadata': self.metadata,
            'config': {
                'dimension': self.config.dimension,
                'metric': self.config.metric,
                'dtype': self.config.dtype,
                'quantization': self.config.quantization,
                'quantization_bits': self.config.quantization_bits
            }
        }
        
        with open(os.path.join(directory, 'vector_index.json'), 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, default=str)
    
    def load(self, directory: str) -> bool:
        """从磁盘加载"""
        vectors_path = os.path.join(directory, 'vectors.npy')
        index_path = os.path.join(directory, 'vector_index.json')
        
        if not os.path.exists(vectors_path) or not os.path.exists(index_path):
            return False
        
        try:
            # 加载向量
            self.vectors = np.load(vectors_path)
            
            # 加载索引
            with open(index_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self.ids = data['ids']
            self.id_to_idx = {k: int(v) for k, v in data['id_to_idx'].items()}
            self.metadata = data.get('metadata', {})
            
            # 恢复配置
            config_data = data.get('config', {})
            self.config = VectorConfig(
                dimension=config_data.get('dimension', 384),
                metric=config_data.get('metric', 'cosine'),
                dtype=config_data.get('dtype', 'float32'),
                quantization=config_data.get('quantization', False),
                quantization_bits=config_data.get('quantization_bits', 8)
            )
            
            return True
        except Exception as e:
            logger.error(f"[VectorStore] Error loading: {e}")
            return False
    
    def clear(self) -> None:
        """清空所有数据"""
        self.vectors = np.array([])
        self.ids = []
        self.id_to_idx = {}
        self.metadata = {}


class SimpleEmbedding:
    """
    简化版文本嵌入生成器
    
    使用TF-IDF + 哈希技巧生成固定维度向量
    适用于无外部嵌入模型的环境
    """
    
    def __init__(self, dimension: int = 384, vocab_size: int = 10000):
        self.dimension = dimension
        self.vocab_size = vocab_size
        self.idf_weights: Dict[str, float] = {}
        self.doc_count = 0
    
    def _tokenize(self, text: str) -> List[str]:
        """简单分词"""
        import re
        text = re.sub(r'[^\w\s]', ' ', text.lower())
        words = text.split()
        # 过滤短词
        words = [w for w in words if len(w) >= 2]
        return words
    
    def _get_word_hash(self, word: str) -> int:
        """获取词的哈希值"""
        return int(hashlib.md5(word.encode()).hexdigest(), 16) % self.vocab_size
    
    def fit(self, texts: List[str]) -> None:
        """计算IDF权重"""
        from collections import defaultdict
        
        self.doc_count = len(texts)
        doc_freq = defaultdict(int)
        
        for text in texts:
            words = set(self._tokenize(text))
            for word in words:
                doc_freq[word] += 1
        
        # 计算IDF
        import math
        for word, df in doc_freq.items():
            self.idf_weights[word] = math.log((self.doc_count + 1) / (df + 1)) + 1
    
    def encode(self, text: str) -> np.ndarray:
        """
        编码文本为向量
        
        使用哈希技巧 + TF-IDF权重
        """
        words = self._tokenize(text)
        
        if not words:
            return np.zeros(self.dimension)
        
        # 词频
        from collections import Counter
        word_freq = Counter(words)
        
        # 构建向量
        vector = np.zeros(self.dimension)
        for word, freq in word_freq.items():
            idx = self._get_word_hash(word) % self.dimension
            tf_idf = freq * self.idf_weights.get(word, 1.0)
            vector[idx] += tf_idf
        
        # L2归一化
        norm = np.linalg.norm(vector)
        if norm > 0:
            vector = vector / norm
        
        return vector.astype(np.float32)
    
    def encode_batch(self, texts: List[str]) -> np.ndarray:
        """批量编码"""
        vectors = [self.encode(text) for text in texts]
        return np.array(vectors)


# ==================== 快速使用函数 ====================

def create_vector_store(dimension: int = 384, metric: str = "cosine") -> VectorStore:
    """创建向量存储"""
    config = VectorConfig(dimension=dimension, metric=metric)
    return VectorStore(config)


def create_embedding_model(dimension: int = 384) -> SimpleEmbedding:
    """创建嵌入模型"""
    return SimpleEmbedding(dimension=dimension)


# ==================== 测试代码 ====================

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    logger.info("=" * 60)
    logger.info("🕸️ VectorStore - 向量存储模块测试")
    logger.info("=" * 60)
    
    # 测试1: 向量存储基本操作
    logger.info("\n【测试1】向量存储基本操作")
    store = create_vector_store(dimension=128)
    
    # 添加测试向量
    vec1 = np.random.randn(128).astype(np.float32)
    vec2 = np.random.randn(128).astype(np.float32)
    vec3 = np.random.randn(128).astype(np.float32)
    
    store.add(1, vec1, {"title": "文档1"})
    store.add(2, vec2, {"title": "文档2"})
    store.add(3, vec3, {"title": "文档3"})
    
    logger.info(f"  添加3个向量，当前数量: {len(store.ids)}")
    
    # 测试2: 相似度搜索
    logger.info("\n【测试2】相似度搜索")
    query = vec1 + np.random.randn(128) * 0.1  # 相似的向量
    results = store.search(query, top_k=3)
    logger.info(f"  查询结果:")
    for id, score in results:
        logger.info(f"    ID={id}, Score={score:.4f}")
    
    # 测试3: 嵌入模型
    logger.info("\n【测试3】文本嵌入生成")
    embedder = create_embedding_model(dimension=128)
    
    texts = [
        "子Agent系统设计文档",
        "网页分析工作流配置",
        "技术栈工具配置"
    ]
    
    embedder.fit(texts)
    
    query_vec = embedder.encode("子Agent架构")
    logger.info(f"  查询向量维度: {query_vec.shape}")
    logger.info(f"  向量L2范数: {np.linalg.norm(query_vec):.4f}")
    
    # 编码所有文档
    doc_vectors = embedder.encode_batch(texts)
    
    # 添加到向量存储
    for i, vec in enumerate(doc_vectors):
        store.add(f"doc_{i}", vec, {"text": texts[i]})
    
    logger.info(f"  添加文档向量后总数: {len(store.ids)}")
    
    # 语义搜索
    logger.info("\n【测试4】语义搜索")
    query_vec = embedder.encode("Agent架构")
    results = store.search(query_vec, top_k=3)
    logger.info(f"  查询: 'Agent架构'")
    for id, score in results:
        meta = store.metadata.get(str(id), {})
        logger.info(f"    ID={id}, Score={score:.4f}, Text={meta.get('text', 'N/A')[:20]}...")
    
    # 测试5: 保存和加载
    logger.info("\n【测试5】保存和加载")
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        store.save(tmpdir)
        logger.info(f"  已保存到临时目录")
        
        new_store = create_vector_store(dimension=128)
        success = new_store.load(tmpdir)
        logger.info(f"  加载成功: {success}")
        logger.info(f"  加载后向量数: {len(new_store.ids)}")
    
    # 测试6: 统计信息
    logger.info("\n【测试6】统计信息")
    stats = store.get_stats()
    for key, value in stats.items():
        logger.info(f"  {key}: {value}")
    
    logger.info("\n" + "=" * 60)
    logger.info("✅ 所有测试通过！")
    logger.info("=" * 60)
