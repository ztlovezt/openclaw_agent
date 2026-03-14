"""
Tests for EvoMap Integration Module
Tests: EvoMapClient, EvoMapIntegration, SyncResult, EvoMapPattern
"""
import pytest
import time
from datetime import datetime, timedelta

from evomap_integration import (
    EvoMapClient, EvoMapIntegration, SyncResult, EvoMapPattern,
    SyncDirection, SyncStatus
)
from pattern_library import PatternLibrary, OptimizationPattern, PatternCategory


# ===== EvoMapPattern Tests =====

class TestEvoMapPattern:
    """测试 EvoMapPattern 数据类"""
    
    def test_pattern_creation(self):
        """测试创建 EvoMapPattern"""
        pattern = EvoMapPattern(
            id="test_pattern",
            name="Test Pattern",
            category="optimization",
            description="A test pattern",
            transformation={"before": ".*", "after": "optimized"},
            success_metrics={"success_rate": 0.85},
            origin_instance="instance_001"
        )
        
        assert pattern.id == "test_pattern"
        assert pattern.global_score == 0.0
        assert pattern.validation_count == 0
        
    def test_default_timestamps(self):
        """测试默认时间戳"""
        pattern = EvoMapPattern(
            id="ts_test",
            name="Timestamp Test",
            category="structure",
            description="Testing timestamps",
            transformation={},
            success_metrics={},
            origin_instance="instance_001"
        )
        
        assert pattern.created_at is not None
        assert pattern.updated_at is not None
        
    def test_to_dict(self):
        """测试转换为字典"""
        pattern = EvoMapPattern(
            id="dict_test",
            name="Dict Test",
            category="clarity",
            description="Testing to_dict",
            transformation={"before": "old", "after": "new"},
            success_metrics={"rate": 0.9},
            origin_instance="instance_002",
            version=2,
            validation_count=10,
            global_score=0.85,
            tags=["test", "clarity"]
        )
        
        pattern_dict = pattern.to_dict()
        
        assert pattern_dict["id"] == "dict_test"
        assert pattern_dict["version"] == 2
        assert pattern_dict["validation_count"] == 10
        assert pattern_dict["global_score"] == 0.85
        assert "transformation" in pattern_dict
        assert "success_metrics" in pattern_dict
        
    def test_from_dict(self):
        """测试从字典创建"""
        data = {
            "id": "from_dict",
            "name": "From Dict",
            "category": "format",
            "description": "Created from dict",
            "transformation": {"before": ".*", "after": "formatted"},
            "success_metrics": {"success_rate": 0.8},
            "origin_instance": "instance_003",
            "version": 1,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "validation_count": 5,
            "global_score": 0.75,
            "tags": ["format"]
        }
        
        pattern = EvoMapPattern.from_dict(data)
        
        assert pattern.id == "from_dict"
        assert pattern.category == "format"
        assert pattern.validation_count == 5
        assert pattern.global_score == 0.75


# ===== EvoMapClient Tests =====

class TestEvoMapClient:
    """测试 EvoMapClient 类"""
    
    def test_initialization(self):
        """测试初始化"""
        client = EvoMapClient()
        assert client.endpoint == "https://evomap.ralph.loop/api/v1"
        assert client.instance_id is not None
        assert client.instance_id.startswith("instance_")
        
    def test_custom_endpoint(self):
        """测试自定义端点"""
        client = EvoMapClient(endpoint="https://custom.endpoint/api")
        assert client.endpoint == "https://custom.endpoint/api"
        
    def test_unique_instance_ids(self):
        """测试实例 ID 唯一性"""
        client1 = EvoMapClient()
        time.sleep(0.01)  # 确保时间戳不同
        client2 = EvoMapClient()
        
        assert client1.instance_id != client2.instance_id
        
    def test_upload_pattern(self):
        """测试上传模式"""
        client = EvoMapClient()
        pattern = EvoMapPattern(
            id="upload_test",
            name="Upload Test",
            category="optimization",
            description="Testing upload",
            transformation={"after": "optimized"},
            success_metrics={"rate": 0.9},
            origin_instance=client.instance_id
        )
        
        result = client.upload_pattern(pattern)
        assert result is True
        assert "upload_test" in client._mock_storage
        
    def test_upload_pattern_version_increment(self):
        """测试上传时版本递增"""
        client = EvoMapClient()
        pattern = EvoMapPattern(
            id="version_test",
            name="Version Test",
            category="optimization",
            description="Testing version",
            transformation={},
            success_metrics={},
            origin_instance=client.instance_id,
            version=1
        )
        
        client.upload_pattern(pattern)
        assert client._mock_storage["version_test"].version == 1
        
        # 再次上传相同 ID
        client.upload_pattern(pattern)
        assert client._mock_storage["version_test"].version == 2
        
    def test_download_patterns(self):
        """测试下载模式"""
        client = EvoMapClient()
        
        # 先上传一些模式
        for i in range(5):
            pattern = EvoMapPattern(
                id=f"download_{i}",
                name=f"Download {i}",
                category="optimization" if i % 2 == 0 else "structure",
                description=f"Pattern {i}",
                transformation={},
                success_metrics={},
                origin_instance=client.instance_id,
                global_score=0.5 + i * 0.1
            )
            client.upload_pattern(pattern)
        
        # 下载所有模式
        patterns = client.download_patterns()
        assert len(patterns) == 5
        
    def test_download_patterns_with_category_filter(self):
        """测试按类别过滤下载"""
        client = EvoMapClient()
        
        # 上传不同类别的模式
        opt_pattern = EvoMapPattern(
            id="opt_1", name="Opt 1", category="optimization",
            description="Opt pattern", transformation={}, success_metrics={},
            origin_instance=client.instance_id
        )
        struct_pattern = EvoMapPattern(
            id="struct_1", name="Struct 1", category="structure",
            description="Struct pattern", transformation={}, success_metrics={},
            origin_instance=client.instance_id
        )
        
        client.upload_pattern(opt_pattern)
        client.upload_pattern(struct_pattern)
        
        # 下载 optimization 类别的模式
        patterns = client.download_patterns(category="optimization")
        assert len(patterns) == 1
        assert patterns[0].category == "optimization"
        
    def test_download_patterns_with_min_score(self):
        """测试按最小分数过滤"""
        client = EvoMapClient()
        
        # 上传不同分数的模式
        low_score = EvoMapPattern(
            id="low", name="Low", category="clarity",
            description="Low score", transformation={}, success_metrics={},
            origin_instance=client.instance_id, global_score=0.3
        )
        high_score = EvoMapPattern(
            id="high", name="High", category="clarity",
            description="High score", transformation={}, success_metrics={},
            origin_instance=client.instance_id, global_score=0.9
        )
        
        client.upload_pattern(low_score)
        client.upload_pattern(high_score)
        
        # 下载高分模式
        patterns = client.download_patterns(min_score=0.5)
        assert len(patterns) == 1
        assert patterns[0].id == "high"
        
    def test_download_patterns_sorted_by_score(self):
        """测试下载模式按分数排序"""
        client = EvoMapClient()
        
        # 上传不同分数的模式
        for score in [0.3, 0.7, 0.5]:
            pattern = EvoMapPattern(
                id=f"score_{int(score*10)}",
                name=f"Score {score}",
                category="clarity",
                description=f"Score {score}",
                transformation={}, success_metrics={},
                origin_instance=client.instance_id,
                global_score=score
            )
            client.upload_pattern(pattern)
        
        patterns = client.download_patterns()
        
        # 应该按分数降序排列
        assert patterns[0].global_score >= patterns[1].global_score
        assert patterns[1].global_score >= patterns[2].global_score
        
    def test_validate_pattern_success(self):
        """测试验证模式成功"""
        client = EvoMapClient()
        pattern = EvoMapPattern(
            id="validate_test",
            name="Validate Test",
            category="clarity",
            description="Testing validation",
            transformation={}, success_metrics={},
            origin_instance=client.instance_id,
            global_score=0.5
        )
        client.upload_pattern(pattern)
        
        result = client.validate_pattern("validate_test", success=True)
        assert result is True
        assert client._mock_storage["validate_test"].validation_count == 1
        assert client._mock_storage["validate_test"].global_score > 0.5
        
    def test_validate_pattern_failure(self):
        """测试验证模式失败"""
        client = EvoMapClient()
        pattern = EvoMapPattern(
            id="validate_fail",
            name="Validate Fail",
            category="clarity",
            description="Testing validation fail",
            transformation={}, success_metrics={},
            origin_instance=client.instance_id,
            global_score=0.5
        )
        client.upload_pattern(pattern)
        
        result = client.validate_pattern("validate_fail", success=False)
        assert result is True
        assert client._mock_storage["validate_fail"].validation_count == 1
        assert client._mock_storage["validate_fail"].global_score < 0.5
        
    def test_validate_pattern_nonexistent(self):
        """测试验证不存在的模式"""
        client = EvoMapClient()
        result = client.validate_pattern("nonexistent", success=True)
        assert result is False
        
    def test_validate_score_bounds(self):
        """测试验证分数边界"""
        client = EvoMapClient()
        
        # 测试上限
        pattern_max = EvoMapPattern(
            id="score_max", name="Max", category="clarity",
            description="Max score", transformation={}, success_metrics={},
            origin_instance=client.instance_id, global_score=0.99
        )
        client.upload_pattern(pattern_max)
        
        for _ in range(100):
            client.validate_pattern("score_max", success=True)
        assert client._mock_storage["score_max"].global_score <= 1.0
        
        # 测试下限
        pattern_min = EvoMapPattern(
            id="score_min", name="Min", category="clarity",
            description="Min score", transformation={}, success_metrics={},
            origin_instance=client.instance_id, global_score=0.01
        )
        client.upload_pattern(pattern_min)
        
        for _ in range(100):
            client.validate_pattern("score_min", success=False)
        assert client._mock_storage["score_min"].global_score >= 0.0
        
    def test_get_trending_patterns(self):
        """测试获取热门模式"""
        client = EvoMapClient()
        
        # 创建不同热度的模式
        patterns = [
            ("trend_high", 0.9, 50),   # 高评分，多验证
            ("trend_med", 0.7, 20),    # 中等
            ("trend_low", 0.5, 5),     # 低
        ]
        
        for pid, score, validations in patterns:
            pattern = EvoMapPattern(
                id=pid, name=pid, category="clarity",
                description=pid, transformation={}, success_metrics={},
                origin_instance=client.instance_id,
                global_score=score, validation_count=validations
            )
            client.upload_pattern(pattern)
        
        trending = client.get_trending_patterns(limit=2)
        
        assert len(trending) == 2
        # 最热的是高评分+多验证的模式
        assert trending[0].id == "trend_high"
        
    def test_query_similar(self):
        """测试查询相似模式"""
        client = EvoMapClient()
        
        # 上传一些模式
        pattern1 = EvoMapPattern(
            id="neural_network",
            name="Neural Network Pattern",
            category="clarity",
            description="Optimization for neural network prompts",
            transformation={}, success_metrics={},
            origin_instance=client.instance_id
        )
        pattern2 = EvoMapPattern(
            id="data_analysis",
            name="Data Analysis Pattern",
            category="structure",
            description="Structure for data analysis tasks",
            transformation={}, success_metrics={},
            origin_instance=client.instance_id
        )
        
        client.upload_pattern(pattern1)
        client.upload_pattern(pattern2)
        
        # 查询与 neural network 相关的
        results = client.query_similar("neural network optimization", limit=1)
        
        assert len(results) >= 1
        assert results[0].id == "neural_network"
        
    def test_query_similar_no_match(self):
        """测试查询无匹配"""
        client = EvoMapClient()
        
        pattern = EvoMapPattern(
            id="specific_pattern",
            name="Specific",
            category="clarity",
            description="Very specific description",
            transformation={}, success_metrics={},
            origin_instance=client.instance_id
        )
        client.upload_pattern(pattern)
        
        # 查询不相关的关键词
        results = client.query_similar("completely unrelated xyz", limit=5)
        assert len(results) == 0


# ===== SyncResult Tests =====

class TestSyncResult:
    """测试 SyncResult 数据类"""
    
    def test_sync_result_creation(self):
        """测试创建 SyncResult"""
        result = SyncResult(
            direction=SyncDirection.UPLOAD,
            status=SyncStatus.SUCCESS,
            uploaded_count=5,
            downloaded_count=0
        )
        
        assert result.direction == SyncDirection.UPLOAD
        assert result.status == SyncStatus.SUCCESS
        assert result.uploaded_count == 5
        
    def test_to_dict(self):
        """测试转换为字典"""
        result = SyncResult(
            direction=SyncDirection.BIDIRECTIONAL,
            status=SyncStatus.SUCCESS,
            uploaded_count=3,
            downloaded_count=2,
            conflicts=[{"id": "c1"}],
            errors=[]
        )
        
        result_dict = result.to_dict()
        
        assert result_dict["direction"] == "bidirectional"
        assert result_dict["status"] == "success"
        assert result_dict["uploaded_count"] == 3
        assert result_dict["downloaded_count"] == 2
        assert result_dict["conflicts_count"] == 1


# ===== EvoMapIntegration Tests =====

class TestEvoMapIntegration:
    """测试 EvoMapIntegration 类"""
    
    def test_initialization(self, mock_evomap_config):
        """测试初始化"""
        library = PatternLibrary()
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        assert integration.pattern_library == library
        assert integration.client == client
        assert integration.config["auto_sync"] == False
        assert integration.last_sync is None
        
    def test_default_config(self):
        """测试默认配置"""
        library = PatternLibrary()
        integration = EvoMapIntegration(library)
        
        assert integration.config["auto_sync"] == EvoMapIntegration.DEFAULT_CONFIG["auto_sync"]
        assert integration.config["sync_interval_minutes"] == 60
        assert integration.config["conflict_resolution"] == "newest"
        
    def test_sync_upload(self, mock_evomap_config):
        """测试上传同步"""
        library = PatternLibrary()
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        # 设置模式库中的模式满足上传条件
        for pattern in library.patterns.values():
            pattern.usage_count = 10
            pattern.success_rate = 0.8
            pattern.source = "local"
        
        result = integration.sync(SyncDirection.UPLOAD)
        
        assert result.direction == SyncDirection.UPLOAD
        assert result.status == SyncStatus.SUCCESS
        assert result.uploaded_count > 0
        assert integration.last_sync is not None
        
    def test_sync_download(self, mock_evomap_config):
        """测试下载同步"""
        library = PatternLibrary()
        client = EvoMapClient()
        
        # 先在客户端添加一些全局模式
        pattern = EvoMapPattern(
            id="global_pattern",
            name="Global Pattern",
            category="clarity",
            description="Global pattern from EvoMap",
            transformation={"after": "optimized"},
            success_metrics={"rate": 0.9},
            origin_instance="other_instance",
            global_score=0.8
        )
        client.upload_pattern(pattern)
        
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        result = integration.sync(SyncDirection.DOWNLOAD)
        
        assert result.direction == SyncDirection.DOWNLOAD
        assert result.status == SyncStatus.SUCCESS
        assert result.downloaded_count > 0
        
    def test_sync_bidirectional(self, mock_evomap_config):
        """测试双向同步"""
        library = PatternLibrary()
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        # 准备上传的模式
        for pattern in library.patterns.values():
            pattern.usage_count = 10
            pattern.success_rate = 0.8
            pattern.source = "local"
        
        # 准备下载的模式
        pattern = EvoMapPattern(
            id="download_pattern",
            name="Download Pattern",
            category="structure",
            description="To be downloaded",
            transformation={"after": "optimized"},
            success_metrics={"rate": 0.85},
            origin_instance="other_instance",
            global_score=0.7
        )
        client.upload_pattern(pattern)
        
        result = integration.sync(SyncDirection.BIDIRECTIONAL)
        
        assert result.direction == SyncDirection.BIDIRECTIONAL
        assert result.status == SyncStatus.SUCCESS
        assert result.uploaded_count > 0
        assert result.downloaded_count > 0
        
    def test_sync_upload_disabled(self, mock_evomap_config):
        """测试禁用上传"""
        mock_evomap_config["upload_enabled"] = False
        
        library = PatternLibrary()
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        result = integration.sync(SyncDirection.UPLOAD)
        
        assert result.uploaded_count == 0
        
    def test_sync_download_disabled(self, mock_evomap_config):
        """测试禁用下载"""
        mock_evomap_config["download_enabled"] = False
        
        library = PatternLibrary()
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        result = integration.sync(SyncDirection.DOWNLOAD)
        
        assert result.downloaded_count == 0
        
    def test_sync_tracks_history(self, mock_evomap_config):
        """测试同步历史记录"""
        library = PatternLibrary()
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        integration.sync(SyncDirection.UPLOAD)
        integration.sync(SyncDirection.DOWNLOAD)
        
        assert len(integration.sync_history) == 2
        
    def test_upload_local_patterns_filters(self, mock_evomap_config):
        """测试上传时的过滤条件"""
        library = PatternLibrary()
        
        # 添加一个低成功率的模式
        low_success = OptimizationPattern(
            id="low_success",
            name="Low Success",
            category=PatternCategory.CLARITY,
            description="Low success rate",
            success_rate=0.3,  # 低于阈值
            usage_count=10,
            source="local"
        )
        library.add_pattern(low_success)
        
        # 添加一个低使用次数的模式
        low_usage = OptimizationPattern(
            id="low_usage",
            name="Low Usage",
            category=PatternCategory.CLARITY,
            description="Low usage count",
            success_rate=0.8,
            usage_count=2,  # 低于阈值
            source="local"
        )
        library.add_pattern(low_usage)
        
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        uploaded = integration._upload_local_patterns()
        
        # 这两个模式不应该被上传
        assert "low_success" not in client._mock_storage
        assert "low_usage" not in client._mock_storage
        
    def test_upload_skips_evomap_source(self, mock_evomap_config):
        """测试跳过来自 EvoMap 的模式"""
        library = PatternLibrary()
        
        # 添加一个来自 EvoMap 的模式
        from_evomap = OptimizationPattern(
            id="from_evomap",
            name="From EvoMap",
            category=PatternCategory.CLARITY,
            description="From EvoMap",
            success_rate=0.8,
            usage_count=10,
            source="evomap"  # 来自 EvoMap
        )
        library.add_pattern(from_evomap)
        
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        uploaded = integration._upload_local_patterns()
        
        assert "from_evomap" not in client._mock_storage
        
    def test_conflict_resolution_local(self, mock_evomap_config):
        """测试冲突解决 - 本地优先"""
        mock_evomap_config["conflict_resolution"] = "local"
        
        library = PatternLibrary()
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        # 创建冲突
        local_pattern = OptimizationPattern(
            id="conflict_test",
            name="Local Pattern",
            category=PatternCategory.CLARITY,
            description="Local version",
            created_at=datetime.now().isoformat()
        )
        library.add_pattern(local_pattern)
        
        global_pattern = EvoMapPattern(
            id="conflict_test",
            name="Global Pattern",
            category="clarity",
            description="Global version",
            transformation={}, success_metrics={},
            origin_instance="other",
            updated_at=datetime.now().isoformat()
        )
        
        result = integration._resolve_conflict(local_pattern, global_pattern)
        assert result is False  # 保留本地，不导入
        
    def test_conflict_resolution_global(self, mock_evomap_config):
        """测试冲突解决 - 全局优先"""
        mock_evomap_config["conflict_resolution"] = "global"
        
        library = PatternLibrary()
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        local_pattern = OptimizationPattern(
            id="conflict_global",
            name="Local",
            category=PatternCategory.CLARITY,
            description="Local"
        )
        global_pattern = EvoMapPattern(
            id="conflict_global",
            name="Global",
            category="clarity",
            description="Global",
            transformation={}, success_metrics={},
            origin_instance="other"
        )
        
        result = integration._resolve_conflict(local_pattern, global_pattern)
        assert result is True  # 使用全局版本
        
    def test_conflict_resolution_newest(self, mock_evomap_config):
        """测试冲突解决 - 最新优先"""
        mock_evomap_config["conflict_resolution"] = "newest"
        
        library = PatternLibrary()
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        # 本地更新较新
        local_pattern = OptimizationPattern(
            id="conflict_newest",
            name="Local",
            category=PatternCategory.CLARITY,
            description="Local",
            last_used=datetime.now().isoformat()
        )
        global_pattern = EvoMapPattern(
            id="conflict_newest",
            name="Global",
            category="clarity",
            description="Global",
            transformation={}, success_metrics={},
            origin_instance="other",
            updated_at=(datetime.now() - timedelta(hours=1)).isoformat()
        )
        
        result = integration._resolve_conflict(local_pattern, global_pattern)
        assert result is False  # 本地更新，保留本地
        
    def test_conflict_resolution_manual(self, mock_evomap_config):
        """测试冲突解决 - 手动模式"""
        mock_evomap_config["conflict_resolution"] = "manual"
        
        library = PatternLibrary()
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        local_pattern = OptimizationPattern(
            id="conflict_manual",
            name="Local",
            category=PatternCategory.CLARITY,
            description="Local"
        )
        global_pattern = EvoMapPattern(
            id="conflict_manual",
            name="Global",
            category="clarity",
            description="Global",
            transformation={}, success_metrics={},
            origin_instance="other"
        )
        
        result = integration._resolve_conflict(local_pattern, global_pattern)
        assert result is False  # 手动模式，记录但不导入
        assert len(integration.conflict_log) == 1
        
    def test_query_global(self, mock_evomap_config):
        """测试查询全局模式"""
        library = PatternLibrary()
        client = EvoMapClient()
        
        # 添加全局模式
        pattern = EvoMapPattern(
            id="query_test",
            name="Query Test Pattern",
            category="clarity",
            description="Testing query functionality",
            transformation={}, success_metrics={},
            origin_instance="test"
        )
        client.upload_pattern(pattern)
        
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        results = integration.query_global("test query", limit=5)
        
        assert isinstance(results, list)
        
    def test_validate_global_pattern(self, mock_evomap_config):
        """测试验证全局模式"""
        library = PatternLibrary()
        client = EvoMapClient()
        
        pattern = EvoMapPattern(
            id="validate_global",
            name="Validate Global",
            category="clarity",
            description="To validate",
            transformation={}, success_metrics={},
            origin_instance="test",
            global_score=0.5
        )
        client.upload_pattern(pattern)
        
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        result = integration.validate_global_pattern("validate_global", success=True)
        
        assert result is True
        assert client._mock_storage["validate_global"].global_score > 0.5
        
    def test_get_fusion_suggestions(self, mock_evomap_config):
        """测试获取融合建议"""
        library = PatternLibrary()
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        suggestions = integration.get_fusion_suggestions("test prompt")
        
        assert isinstance(suggestions, list)
        # 可能包含本地和全局建议
        sources = [s.get("source") for s in suggestions]
        assert all(s in ["local", "global"] for s in sources if s)
        
    def test_dual_track_optimize(self, mock_evomap_config):
        """测试双轨优化"""
        library = PatternLibrary()
        client = EvoMapClient()
        
        # 添加全局模式
        pattern = EvoMapPattern(
            id="dual_track",
            name="Dual Track Pattern",
            category="clarity",
            description="Dual track",
            transformation={"after": "Enhanced: {original_prompt}"},
            success_metrics={},
            origin_instance="test"
        )
        client.upload_pattern(pattern)
        
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        result = integration.dual_track_optimize("test prompt")
        
        assert isinstance(result, str)
        assert len(result) > 0
        
    def test_get_stats(self, mock_evomap_config):
        """测试获取统计信息"""
        library = PatternLibrary()
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        # 执行一次同步
        integration.sync(SyncDirection.UPLOAD)
        
        stats = integration.get_stats()
        
        assert "instance_id" in stats
        assert "last_sync" in stats
        assert "sync_count" in stats
        assert stats["instance_id"] == client.instance_id
        assert stats["sync_count"] == 1
        
    def test_auto_sync_if_needed_no_last_sync(self, mock_evomap_config):
        """测试按需自动同步 - 无上次同步"""
        mock_evomap_config["auto_sync"] = True
        
        library = PatternLibrary()
        for pattern in library.patterns.values():
            pattern.usage_count = 10
            pattern.success_rate = 0.8
            pattern.source = "local"
            
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        result = integration.auto_sync_if_needed()
        
        assert result is not None
        assert integration.last_sync is not None
        
    def test_auto_sync_if_needed_recent_sync(self, mock_evomap_config):
        """测试按需自动同步 - 最近已同步"""
        mock_evomap_config["auto_sync"] = True
        mock_evomap_config["sync_interval_minutes"] = 60
        
        library = PatternLibrary()
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        # 设置最近同步时间
        integration.last_sync = datetime.now()
        
        result = integration.auto_sync_if_needed()
        
        # 不应该触发同步
        assert result is None
        
    def test_auto_sync_if_needed_old_sync(self, mock_evomap_config):
        """测试按需自动同步 - 旧同步"""
        mock_evomap_config["auto_sync"] = True
        mock_evomap_config["sync_interval_minutes"] = 60
        
        library = PatternLibrary()
        for pattern in library.patterns.values():
            pattern.usage_count = 10
            pattern.success_rate = 0.8
            pattern.source = "local"
            
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        # 设置旧同步时间
        integration.last_sync = datetime.now() - timedelta(hours=2)
        
        result = integration.auto_sync_if_needed()
        
        # 应该触发同步
        assert result is not None
        
    def test_auto_sync_disabled(self, mock_evomap_config):
        """测试自动同步被禁用"""
        mock_evomap_config["auto_sync"] = False
        
        library = PatternLibrary()
        client = EvoMapClient()
        integration = EvoMapIntegration(library, client, mock_evomap_config)
        
        result = integration.auto_sync_if_needed()
        
        assert result is None
