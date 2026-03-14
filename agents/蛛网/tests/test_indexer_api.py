"""
IndexerAPI 单元测试
测试API接口和auto_save功能
"""

import os
import sys
import json
import logging
import tempfile
import numpy as np
import pytest
from unittest.mock import patch, MagicMock

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from memory.indexer_api import (
    IndexerAPI, IndexerAPIConfig, SearchMode, QueryResult
)

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TestIndexerAPIConfig:
    """测试API配置"""
    
    def test_default_config(self):
        """测试默认配置"""
        config = IndexerAPIConfig()
        assert config.vector_dimension == 384
        assert config.default_top_k == 10
        assert config.hybrid_alpha == 0.5
        assert config.use_cache is True
        assert config.auto_save is True
        assert config.auto_save_interval == 10
    
    def test_custom_config(self):
        """测试自定义配置"""
        config = IndexerAPIConfig(
            vector_dimension=256,
            default_top_k=20,
            hybrid_alpha=0.7,
            auto_save=False
        )
        assert config.vector_dimension == 256
        assert config.default_top_k == 20
        assert config.hybrid_alpha == 0.7
        assert config.auto_save is False


class TestIndexerAPI:
    """测试IndexerAPI主类"""
    
    @pytest.fixture
    def api(self):
        """创建测试用的API实例"""
        config = IndexerAPIConfig(auto_save=False)
        return IndexerAPI(config)
    
    def test_initialization(self, api):
        """测试初始化"""
        assert api.indexer is not None
        assert api.vector_store is not None
        assert api.semantic_search is not None
        assert api.tag_graph is not None
        assert api.query_count == 0
    
    def test_index_document(self, api):
        """测试索引单个文档"""
        doc_id = api.index_document(
            title="测试文档",
            content="这是测试内容",
            tags=["#test"],
            source="test.md"
        )
        
        assert doc_id > 0
        assert api.update_count == 1
    
    def test_index_documents(self, api):
        """测试批量索引文档"""
        documents = [
            {
                'title': f'文档{i}',
                'content': f'内容{i}',
                'tags': ['#test'],
                'source': 'test.md'
            }
            for i in range(5)
        ]
        
        doc_ids = api.index_documents(documents)
        
        assert len(doc_ids) == 5
        assert api.update_count == 5
    
    def test_update_document(self, api):
        """测试更新文档"""
        # 先索引文档
        doc_id = api.index_document(
            title="旧标题",
            content="旧内容",
            tags=["#test"],
            source="test.md"
        )
        
        # 更新文档
        success = api.update_document(doc_id, title="新标题", content="新内容")
        
        assert success is True
        doc = api.get_document(doc_id)
        assert doc.title == "新标题"
        assert doc.content == "新内容"
    
    def test_delete_document(self, api):
        """测试删除文档"""
        doc_id = api.index_document(
            title="测试",
            content="内容",
            tags=["#test"],
            source="test.md"
        )
        
        success = api.delete_document(doc_id)
        
        assert success is True
    
    def test_search_keyword(self, api):
        """测试关键词搜索"""
        # 索引测试文档
        api.index_document(
            title="Python编程教程",
            content="Python编程详细教程内容",
            tags=["#python"],
            source="test.md"
        )
        api.index_document(
            title="Java编程指南",
            content="Java编程详细指南内容",
            tags=["#java"],
            source="test.md"
        )
        
        result = api.search("Python编程", SearchMode.KEYWORD, top_k=5)
        
        assert result.total_hits >= 0
        assert result.search_mode == "keyword"
        assert result.query_time_ms >= 0
    
    def test_search_tag(self, api):
        """测试标签搜索"""
        api.index_document(
            title="文档1",
            content="内容1",
            tags=["#python", "#programming"],
            source="test.md"
        )
        
        result = api.search("#python", SearchMode.TAG, top_k=5)
        
        assert result.total_hits > 0
        assert result.search_mode == "tag"
    
    def test_search_semantic(self, api):
        """测试语义搜索"""
        # 索引多个文档以训练嵌入模型
        for i in range(5):
            api.index_document(
                title=f"文档{i}",
                content=f"这是文档{i}的内容，关于编程和开发",
                tags=["#test"],
                source="test.md"
            )
        
        result = api.search("编程开发", SearchMode.SEMANTIC, top_k=3)
        
        assert result.total_hits >= 0
        assert result.search_mode == "semantic"
    
    def test_search_hybrid(self, api):
        """测试混合搜索"""
        # 索引多个文档
        for i in range(5):
            api.index_document(
                title=f"文档{i}",
                content=f"内容{i}",
                tags=["#test"],
                source="test.md"
            )
        
        result = api.search("文档", SearchMode.HYBRID, top_k=3)
        
        assert result.total_hits >= 0
        assert result.search_mode == "hybrid"
    
    def test_search_caching(self, api):
        """测试搜索缓存"""
        api.index_document(
            title="测试缓存",
            content="缓存测试内容",
            tags=["#test"],
            source="test.md"
        )
        
        # 第一次搜索
        result1 = api.search("缓存", SearchMode.KEYWORD, top_k=5)
        
        # 第二次相同搜索（应该使用缓存）
        result2 = api.search("缓存", SearchMode.KEYWORD, top_k=5)
        
        assert len(api.query_cache) > 0
    
    def test_get_related_tags(self, api):
        """测试获取相关标签"""
        api.index_document(
            title="文档1",
            content="内容1",
            tags=["#python", "#programming", "#coding"],
            source="test.md"
        )
        api.index_document(
            title="文档2",
            content="内容2",
            tags=["#python", "#tutorial"],
            source="test.md"
        )
        
        api.tag_graph.build_graph()
        related = api.get_related_tags("#python", top_k=3)
        
        assert isinstance(related, list)
    
    def test_recommend_tags(self, api):
        """测试标签推荐"""
        api.index_document(
            title="文档1",
            content="内容1",
            tags=["#python", "#programming"],
            source="test.md"
        )
        api.index_document(
            title="文档2",
            content="内容2",
            tags=["#python", "#coding"],
            source="test.md"
        )
        
        recommendations = api.recommend_tags(["#python"], top_k=3)
        
        assert isinstance(recommendations, list)
    
    def test_get_index_stats(self, api):
        """测试获取索引统计"""
        api.index_document(
            title="测试统计",
            content="统计测试",
            tags=["#test"],
            source="test.md"
        )
        
        stats = api.get_index_stats()
        
        assert 'indexer' in stats
        assert 'tags' in stats
        assert 'queries' in stats
        assert stats['indexer']['document_count'] >= 1


class TestIndexerAPIAutoSave:
    """测试Auto Save功能"""
    
    def test_auto_save_trigger(self):
        """测试自动保存触发"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = IndexerAPIConfig(
                index_dir=tmpdir,
                auto_save=True,
                auto_save_interval=3
            )
            api = IndexerAPI(config)
            
            # 添加3个文档（应该触发自动保存）
            with patch.object(api, 'save') as mock_save:
                for i in range(3):
                    api.index_document(
                        title=f"文档{i}",
                        content=f"内容{i}",
                        tags=["#test"],
                        source="test.md"
                    )
                
                # 第三次添加后应该触发保存
                mock_save.assert_called_once()
    
    def test_auto_save_disabled(self):
        """测试禁用自动保存"""
        config = IndexerAPIConfig(auto_save=False)
        api = IndexerAPI(config)
        
        with patch.object(api, 'save') as mock_save:
            for i in range(10):
                api.index_document(
                    title=f"文档{i}",
                    content=f"内容{i}",
                    tags=["#test"],
                    source="test.md"
                )
            
            # 不应该调用保存
            mock_save.assert_not_called()
    
    def test_auto_save_interval(self):
        """测试自动保存间隔"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = IndexerAPIConfig(
                index_dir=tmpdir,
                auto_save=True,
                auto_save_interval=5
            )
            api = IndexerAPI(config)
            
            with patch.object(api, 'save') as mock_save:
                # 添加4个文档（不应该触发保存）
                for i in range(4):
                    api.index_document(
                        title=f"文档{i}",
                        content=f"内容{i}",
                        tags=["#test"],
                        source="test.md"
                    )
                
                mock_save.assert_not_called()
                
                # 添加第5个文档（应该触发保存）
                api.index_document(
                    title="文档4",
                    content="内容4",
                    tags=["#test"],
                    source="test.md"
                )
                
                mock_save.assert_called_once()


class TestIndexerAPIPersistence:
    """测试持久化功能"""
    
    def test_save_and_load(self):
        """测试保存和加载"""
        with tempfile.TemporaryDirectory() as tmpdir:
            # 创建并填充API
            config = IndexerAPIConfig(index_dir=tmpdir, auto_save=False)
            api = IndexerAPI(config)
            
            doc_id = api.index_document(
                title="测试持久化",
                content="持久化测试内容",
                tags=["#test"],
                source="test.md"
            )
            
            # 保存
            api.save()
            
            # 创建新的API实例并加载
            new_api = IndexerAPI(config)
            new_api.load()
            
            # 验证数据
            doc = new_api.get_document(doc_id)
            assert doc is not None
            assert doc.title == "测试持久化"
    
    def test_load_nonexistent_directory(self):
        """测试加载不存在的目录"""
        config = IndexerAPIConfig(index_dir="/nonexistent/path", auto_save=False)
        api = IndexerAPI(config)
        
        result = api.load()
        
        assert result is False


class TestIndexerAPIV1Compat:
    """测试v1兼容接口"""
    
    @pytest.fixture
    def api(self):
        """创建测试用的API实例"""
        config = IndexerAPIConfig(auto_save=False)
        return IndexerAPI(config)
    
    def test_search_v1_compat(self, api):
        """测试v1兼容搜索"""
        api.index_document(
            title="测试v1兼容",
            content="v1兼容测试内容",
            tags=["#test"],
            source="test.md"
        )
        
        results = api.search_v1_compat("v1兼容", top_k=5)
        
        assert isinstance(results, list)
    
    def test_get_entries_by_tag_v1_compat(self, api):
        """测试v1兼容标签获取"""
        api.index_document(
            title="文档1",
            content="内容1",
            tags=["#python"],
            source="test.md"
        )
        
        results = api.get_entries_by_tag_v1_compat("#python")
        
        assert isinstance(results, list)


class TestIndexerAPIEdgeCases:
    """测试边界情况"""
    
    def test_search_empty_query(self):
        """测试空查询"""
        config = IndexerAPIConfig(auto_save=False)
        api = IndexerAPI(config)
        
        result = api.search("", SearchMode.KEYWORD, top_k=5)
        
        assert result.total_hits == 0
    
    def test_update_nonexistent_document(self):
        """测试更新不存在的文档"""
        config = IndexerAPIConfig(auto_save=False)
        api = IndexerAPI(config)
        
        success = api.update_document(999, title="新标题")
        
        assert success is False
    
    def test_delete_nonexistent_document(self):
        """测试删除不存在的文档"""
        config = IndexerAPIConfig(auto_save=False)
        api = IndexerAPI(config)
        
        success = api.delete_document(999)
        
        assert success is False
    
    def test_get_nonexistent_document(self):
        """测试获取不存在的文档"""
        config = IndexerAPIConfig(auto_save=False)
        api = IndexerAPI(config)
        
        doc = api.get_document(999)
        
        assert doc is None
    
    def test_clear_cache(self):
        """测试清空缓存"""
        config = IndexerAPIConfig(auto_save=False, use_cache=True)
        api = IndexerAPI(config)
        
        api.index_document(
            title="测试缓存",
            content="缓存测试",
            tags=["#test"],
            source="test.md"
        )
        
        api.search("缓存", SearchMode.KEYWORD)
        assert len(api.query_cache) > 0
        
        api.clear_cache()
        assert len(api.query_cache) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
