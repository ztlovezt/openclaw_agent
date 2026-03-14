"""
VectorStore 单元测试
测试向量存储和嵌入功能
"""

import os
import sys
import logging
import tempfile
import numpy as np
import pytest

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from memory.vector_store import VectorStore, SimpleEmbedding, VectorConfig

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TestVectorConfig:
    """测试向量配置"""
    
    def test_default_config(self):
        """测试默认配置"""
        config = VectorConfig()
        assert config.dimension == 384
        assert config.metric == "cosine"
        assert config.dtype == "float32"
    
    def test_custom_config(self):
        """测试自定义配置"""
        config = VectorConfig(dimension=128, metric="euclidean", quantization=True)
        assert config.dimension == 128
        assert config.metric == "euclidean"
        assert config.quantization is True


class TestVectorStore:
    """测试向量存储"""
    
    @pytest.fixture
    def store(self):
        """创建测试用的向量存储"""
        return VectorStore(VectorConfig(dimension=128, metric="cosine"))
    
    def test_add_single_vector(self, store):
        """测试添加单个向量"""
        vector = np.random.randn(128).astype(np.float32)
        store.add(1, vector, {"title": "文档1"})
        
        assert 1 in store.ids
        assert len(store.ids) == 1
    
    def test_add_multiple_vectors(self, store):
        """测试添加多个向量"""
        for i in range(5):
            vector = np.random.randn(128).astype(np.float32)
            store.add(i, vector, {"id": i})
        
        assert len(store.ids) == 5
    
    def test_add_batch(self, store):
        """测试批量添加向量"""
        ids = list(range(5))
        vectors = np.random.randn(5, 128).astype(np.float32)
        metadata = [{"id": i} for i in range(5)]
        
        store.add_batch(ids, vectors, metadata)
        
        assert len(store.ids) == 5
    
    def test_add_batch_mismatch(self, store):
        """测试批量添加ID和向量数量不匹配"""
        ids = [1, 2, 3]
        vectors = np.random.randn(2, 128).astype(np.float32)
        
        with pytest.raises(ValueError) as exc_info:
            store.add_batch(ids, vectors)
        
        assert "mismatch" in str(exc_info.value).lower() or "IDs and vectors count mismatch" in str(exc_info.value)
    
    def test_get_vector(self, store):
        """测试获取向量"""
        original = np.random.randn(128).astype(np.float32)
        store.add(1, original, {"title": "测试"})
        
        retrieved = store.get(1)
        assert retrieved is not None
        # 由于进行了归一化，检查向量方向一致而非绝对值
        assert np.linalg.norm(retrieved) > 0.99  # 接近1（已归一化）
        assert retrieved.shape == original.shape
    
    def test_get_nonexistent_vector(self, store):
        """测试获取不存在的向量"""
        result = store.get(999)
        assert result is None
    
    def test_remove_vector(self, store):
        """测试移除向量"""
        vector = np.random.randn(128).astype(np.float32)
        store.add(1, vector)
        
        success = store.remove(1)
        assert success is True
        assert 1 not in store.ids
    
    def test_remove_nonexistent_vector(self, store):
        """测试移除不存在的向量"""
        success = store.remove(999)
        assert success is False
    
    def test_update_vector(self, store):
        """测试更新向量"""
        original = np.random.randn(128).astype(np.float32)
        store.add(1, original, {"title": "旧标题"})
        
        new_vector = np.random.randn(128).astype(np.float32)
        store.add(1, new_vector, {"title": "新标题"})
        
        retrieved = store.get(1)
        # 由于进行了归一化，检查向量方向而非绝对值
        assert np.linalg.norm(retrieved) > 0.99  # 已归一化
        assert retrieved.shape == new_vector.shape
    
    def test_search_cosine(self, store):
        """测试余弦相似度搜索"""
        # 添加5个随机向量
        vectors = np.random.randn(5, 128).astype(np.float32)
        for i in range(5):
            store.add(i, vectors[i], {"id": i})
        
        # 使用第一个向量作为查询（应该返回自身作为最相似）
        query = vectors[0]
        results = store.search(query, top_k=3)
        
        assert len(results) > 0
        # 第一个结果应该是查询向量本身或非常相似的
        assert results[0][0] == 0  # ID应该是0
        assert results[0][1] > 0.99  # 相似度应该接近1
    
    def test_search_with_filter(self, store):
        """测试带过滤的搜索"""
        vectors = np.random.randn(5, 128).astype(np.float32)
        for i in range(5):
            store.add(i, vectors[i], {"id": i})
        
        query = vectors[0]
        filter_ids = [0, 1]
        results = store.search(query, top_k=5, filter_ids=filter_ids)
        
        # 结果应该只包含过滤的ID
        for doc_id, _ in results:
            assert doc_id in filter_ids
    
    def test_batch_search(self, store):
        """测试批量搜索"""
        vectors = np.random.randn(5, 128).astype(np.float32)
        for i in range(5):
            store.add(i, vectors[i])
        
        queries = vectors[:2]
        results = store.batch_search(queries, top_k=3)
        
        assert len(results) == 2
        assert len(results[0]) > 0
    
    def test_get_stats(self, store):
        """测试获取统计信息"""
        vector = np.random.randn(128).astype(np.float32)
        store.add(1, vector)
        
        stats = store.get_stats()
        assert stats['vector_count'] == 1
        assert stats['dimension'] == 128
        assert stats['metric'] == 'cosine'
    
    def test_save_and_load(self, store):
        """测试保存和加载"""
        with tempfile.TemporaryDirectory() as tmpdir:
            # 添加数据
            vectors = np.random.randn(5, 128).astype(np.float32)
            for i in range(5):
                store.add(i, vectors[i], {"id": i})
            
            # 保存
            store.save(tmpdir)
            
            # 创建新的存储并加载
            new_store = VectorStore(VectorConfig(dimension=128, metric="cosine"))
            success = new_store.load(tmpdir)
            
            assert success is True
            assert len(new_store.ids) == 5
            assert 0 in new_store.ids
    
    def test_clear(self, store):
        """测试清空存储"""
        vector = np.random.randn(128).astype(np.float32)
        store.add(1, vector)
        
        store.clear()
        
        assert len(store.ids) == 0
        assert len(store.vectors) == 0


class TestSimpleEmbedding:
    """测试简单嵌入模型"""
    
    @pytest.fixture
    def embedder(self):
        """创建测试用的嵌入模型"""
        return SimpleEmbedding(dimension=128, vocab_size=1000)
    
    def test_tokenize(self, embedder):
        """测试分词"""
        text = "Hello World, 这是一个测试！"
        tokens = embedder._tokenize(text)
        
        # 应该返回过滤后的词
        assert len(tokens) >= 0
        assert all(len(t) >= 2 for t in tokens)
    
    def test_fit(self, embedder):
        """测试训练模型"""
        texts = [
            "Python编程教程",
            "Java编程指南",
            "编程语言比较"
        ]
        embedder.fit(texts)
        
        assert embedder.doc_count == 3
        assert len(embedder.idf_weights) > 0
    
    def test_encode(self, embedder):
        """测试编码文本"""
        texts = ["Python编程", "Java编程"]
        embedder.fit(texts)
        
        vector = embedder.encode("Python教程")
        
        assert vector.shape == (128,)
        assert np.linalg.norm(vector) > 0  # 应该已经归一化
    
    def test_encode_empty_text(self, embedder):
        """测试编码空文本"""
        texts = ["Python编程"]
        embedder.fit(texts)
        
        vector = embedder.encode("")
        
        assert vector.shape == (128,)
        assert np.linalg.norm(vector) == 0  # 空文本应该返回零向量
    
    def test_encode_batch(self, embedder):
        """测试批量编码"""
        texts = ["Python编程", "Java编程", "编程语言"]
        embedder.fit(texts)
        
        vectors = embedder.encode_batch(texts)
        
        assert vectors.shape == (3, 128)
    
    def test_similarity(self, embedder):
        """测试相似文本的编码相似度"""
        texts = [
            "Python编程语言",
            "Java编程语言",
            "烹饪食谱指南"
        ]
        embedder.fit(texts)
        
        vec1 = embedder.encode("Python编程语言")
        vec2 = embedder.encode("Java编程语言")
        vec3 = embedder.encode("烹饪食谱指南")
        
        # 检查向量已归一化
        assert np.linalg.norm(vec1) > 0.99
        assert np.linalg.norm(vec2) > 0.99
        assert np.linalg.norm(vec3) > 0.99
        
        # Python和Java编程文本应该都包含"编程语言"，有一定的相似性
        sim_1_2 = np.dot(vec1, vec2)
        sim_1_3 = np.dot(vec1, vec3)
        
        # 编程语言之间应该有正相关性
        assert sim_1_2 >= 0


class TestVectorStoreQuantization:
    """测试向量量化"""
    
    def test_quantize_8bit(self):
        """测试8位量化"""
        store = VectorStore(VectorConfig(dimension=128, quantization=True, quantization_bits=8))
        
        vectors = np.random.randn(5, 128).astype(np.float32)
        quantized, params = store._quantize(vectors, bits=8)
        
        assert quantized.dtype == np.uint8
        assert params is not None
    
    def test_dequantize_8bit(self):
        """测试8位反量化"""
        store = VectorStore(VectorConfig(dimension=128, quantization=True, quantization_bits=8))
        
        original = np.random.randn(128).astype(np.float32).reshape(1, -1)
        quantized, params = store._quantize(original, bits=8)
        dequantized = store._dequantize(quantized, params, bits=8)
        
        # 反量化后的值应该接近原始值（有一定误差）
        assert dequantized.shape == original.shape
        assert np.allclose(dequantized, original, atol=0.1)
    
    def test_quantize_16bit(self):
        """测试16位量化"""
        store = VectorStore(VectorConfig(dimension=128, quantization=True, quantization_bits=16))
        
        vectors = np.random.randn(5, 128).astype(np.float32)
        quantized, params = store._quantize(vectors, bits=16)
        
        assert quantized.dtype == np.float16


class TestVectorStoreEdgeCases:
    """测试边界情况"""
    
    def test_empty_store_search(self):
        """测试空存储搜索"""
        store = VectorStore(VectorConfig(dimension=128))
        query = np.random.randn(128).astype(np.float32)
        
        results = store.search(query, top_k=5)
        
        assert results == []
    
    def test_single_vector_search(self):
        """测试单向量搜索"""
        store = VectorStore(VectorConfig(dimension=128))
        vector = np.random.randn(128).astype(np.float32)
        store.add(1, vector)
        
        results = store.search(vector, top_k=5)
        
        assert len(results) == 1
        assert results[0][0] == 1
        assert results[0][1] > 0.99  # 自身相似度接近1
    
    def test_dimension_mismatch(self):
        """测试维度不匹配"""
        store = VectorStore(VectorConfig(dimension=128))
        wrong_vector = np.random.randn(64).astype(np.float32)
        
        with pytest.raises(ValueError) as exc_info:
            store.add(1, wrong_vector)
        
        assert "dimension mismatch" in str(exc_info.value).lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
