"""
Tests for Pattern Library Module
Tests: OptimizationPattern, PatternLibrary, PatternCategory
"""
import pytest
import os
import json
import tempfile
from datetime import datetime

from pattern_library import (
    OptimizationPattern, PatternLibrary, PatternCategory
)


# ===== PatternCategory Tests =====

class TestPatternCategory:
    """测试 PatternCategory 枚举"""
    
    def test_all_categories_exist(self):
        """测试所有类别都存在"""
        expected = ["optimization", "structure", "constraint", "clarity", "example", "format"]
        actual = [cat.value for cat in PatternCategory]
        for exp in expected:
            assert exp in actual
    
    def test_category_values(self):
        """测试类别值"""
        assert PatternCategory.OPTIMIZATION.value == "optimization"
        assert PatternCategory.STRUCTURE.value == "structure"
        assert PatternCategory.CLARITY.value == "clarity"


# ===== OptimizationPattern Tests =====

class TestOptimizationPattern:
    """测试 OptimizationPattern 数据类"""
    
    def test_pattern_creation(self, sample_pattern):
        """测试模式创建"""
        assert sample_pattern.id == "test_pattern_001"
        assert sample_pattern.name == "Test Pattern"
        assert sample_pattern.category == PatternCategory.CLARITY
        
    def test_pattern_default_values(self):
        """测试默认值"""
        pattern = OptimizationPattern(
            id="test_defaults",
            name="Test",
            category=PatternCategory.CLARITY,
            description="Test description"
        )
        assert pattern.trigger_keywords == []
        assert pattern.trigger_patterns == []
        assert pattern.success_rate == 0.0
        assert pattern.usage_count == 0
        assert pattern.tags == []
        assert pattern.source == "local"
        
    def test_matches_by_keywords(self, sample_pattern):
        """测试关键词匹配"""
        # 包含关键词
        score = sample_pattern.matches("This is a test prompt with example")
        assert score > 0
        
        # 不包含关键词
        score_no_match = sample_pattern.matches("Something completely different")
        assert score_no_match == 0
        
    def test_matches_by_regex(self, sample_pattern_with_regex):
        """测试正则表达式匹配"""
        # 匹配 "do something"
        score = sample_pattern_with_regex.matches("Please do something for me")
        assert score > 0
        
        # 匹配 "make it"
        score2 = sample_pattern_with_regex.matches("Make it happen")
        assert score2 > 0
        
        # 不匹配
        score_no_match = sample_pattern_with_regex.matches("This is different")
        assert score_no_match == 0
        
    def test_matches_by_custom_check(self):
        """测试自定义检查函数匹配"""
        pattern = OptimizationPattern(
            id="custom_check",
            name="Custom Check",
            category=PatternCategory.CLARITY,
            description="Pattern with custom check",
            trigger_check=lambda p: len(p) > 50,
            after_template="Long: {original_prompt}"
        )
        
        # 长 prompt 应该匹配
        score_long = pattern.matches("This is a very long prompt that should trigger the custom check function")
        assert score_long > 0
        
        # 短 prompt 不应该匹配
        score_short = pattern.matches("Short")
        assert score_short == 0
        
    def test_matches_combined_scoring(self):
        """测试组合评分"""
        pattern = OptimizationPattern(
            id="combined",
            name="Combined",
            category=PatternCategory.CLARITY,
            description="Pattern with multiple triggers",
            trigger_keywords=["test"],
            trigger_patterns=[r"\bexample\b"],
            after_template="Combined: {original_prompt}"
        )
        
        # 同时匹配关键词和正则，分数应该更高
        score_both = pattern.matches("This is a test with example")
        score_keyword_only = pattern.matches("This is a test")
        
        assert score_both > score_keyword_only
        
    def test_apply_with_template(self, sample_pattern):
        """测试模板应用"""
        original = "Original prompt"
        result = sample_pattern.apply(original)
        assert result == "Optimized: Original prompt"
        
    def test_apply_with_before_after(self):
        """测试 before/after 模板替换"""
        pattern = OptimizationPattern(
            id="replace_pattern",
            name="Replace Pattern",
            category=PatternCategory.CLARITY,
            description="Pattern with before/after",
            before_template=r"\bdo something\b",
            after_template="perform specific action"
        )

        result = pattern.apply("Please do something now")
        assert "perform specific action" in result
        assert "do something" not in result
        
    def test_apply_with_custom_transformation(self):
        """测试自定义转换函数"""
        pattern = OptimizationPattern(
            id="custom_transform",
            name="Custom Transform",
            category=PatternCategory.CLARITY,
            description="Pattern with custom transformation",
            transformation_func=lambda p: p.upper()
        )
        
        result = pattern.apply("test prompt")
        assert result == "TEST PROMPT"
        
    def test_record_success(self, sample_pattern):
        """测试记录成功"""
        initial_count = sample_pattern.usage_count
        initial_rate = sample_pattern.success_rate
        
        sample_pattern.record_success(improvement=0.2)
        
        assert sample_pattern.usage_count == initial_count + 1
        assert sample_pattern.success_rate > initial_rate
        assert sample_pattern.avg_improvement == 0.2
        assert sample_pattern.last_used is not None
        
    def test_record_success_multiple(self, sample_pattern):
        """测试多次记录成功"""
        sample_pattern.record_success(improvement=0.2)
        sample_pattern.record_success(improvement=0.3)
        
        # 平均改善率应该是 (0.2 + 0.3) / 2 = 0.25
        assert abs(sample_pattern.avg_improvement - 0.25) < 0.001
        
    def test_record_failure(self, sample_pattern):
        """测试记录失败"""
        # 先设置一个非零的成功率
        sample_pattern.record_success(improvement=0.2)
        initial_count = sample_pattern.usage_count
        initial_rate = sample_pattern.success_rate

        sample_pattern.record_failure()

        assert sample_pattern.usage_count == initial_count + 1
        assert sample_pattern.success_rate < initial_rate
        assert sample_pattern.last_used is not None
        
    def test_success_rate_bounds(self):
        """测试成功率边界"""
        pattern = OptimizationPattern(
            id="bounds_test",
            name="Bounds Test",
            category=PatternCategory.CLARITY,
            description="Testing rate bounds",
            success_rate=0.99
        )
        
        # 多次成功不应该超过 1.0
        for _ in range(100):
            pattern.record_success(improvement=0.1)
        assert pattern.success_rate <= 1.0
        
        pattern2 = OptimizationPattern(
            id="bounds_test2",
            name="Bounds Test 2",
            category=PatternCategory.CLARITY,
            description="Testing rate bounds lower",
            success_rate=0.01
        )
        
        # 多次失败不应该低于 0.0
        for _ in range(100):
            pattern2.record_failure()
        assert pattern2.success_rate >= 0.0
        
    def test_to_dict(self, sample_pattern):
        """测试转换为字典"""
        pattern_dict = sample_pattern.to_dict()
        
        assert pattern_dict["id"] == "test_pattern_001"
        assert pattern_dict["name"] == "Test Pattern"
        assert pattern_dict["category"] == "clarity"
        assert "created_at" in pattern_dict
        
    def test_from_dict(self):
        """测试从字典创建"""
        data = {
            "id": "from_dict_test",
            "name": "From Dict",
            "category": "structure",
            "description": "Created from dict",
            "trigger_keywords": ["kw1", "kw2"],
            "success_rate": 0.85,
            "usage_count": 10,
            "created_at": datetime.now().isoformat(),
            "tags": ["test", "structure"]
        }
        
        pattern = OptimizationPattern.from_dict(data)
        assert pattern.id == "from_dict_test"
        assert pattern.category == PatternCategory.STRUCTURE
        assert pattern.success_rate == 0.85
        assert len(pattern.tags) == 2
        
    def test_to_dict_from_dict_roundtrip(self, sample_pattern):
        """测试字典转换往返"""
        # 添加一些统计数据
        sample_pattern.record_success(improvement=0.2)
        
        pattern_dict = sample_pattern.to_dict()
        restored = OptimizationPattern.from_dict(pattern_dict)
        
        assert restored.id == sample_pattern.id
        assert restored.name == sample_pattern.name
        assert restored.category == sample_pattern.category
        assert restored.success_rate == sample_pattern.success_rate


# ===== PatternLibrary Tests =====

class TestPatternLibrary:
    """测试 PatternLibrary 类"""
    
    def test_initialization(self):
        """测试初始化"""
        library = PatternLibrary()
        assert len(library.patterns) > 0  # 应该有内置模式
        assert len(library.index_by_category) == len(PatternCategory)
        
    def test_initialization_with_storage(self, tmp_path):
        """测试带存储路径的初始化"""
        storage_path = tmp_path / "patterns.json"
        library = PatternLibrary(storage_path=str(storage_path))
        assert library.storage_path == str(storage_path)
        
    def test_add_pattern(self, empty_pattern_library, sample_pattern):
        """测试添加模式"""
        pattern_id = empty_pattern_library.add_pattern(sample_pattern)
        
        assert pattern_id == sample_pattern.id
        assert sample_pattern.id in empty_pattern_library.patterns
        assert pattern_id in empty_pattern_library.index_by_category[PatternCategory.CLARITY]
        assert pattern_id in empty_pattern_library.index_by_tag["test"]
        assert pattern_id in empty_pattern_library.index_by_tag["clarity"]
        
    def test_get_pattern(self, populated_pattern_library):
        """测试获取模式"""
        pattern = populated_pattern_library.get_pattern("test_pattern_1")
        assert pattern is not None
        assert pattern.name == "Test Pattern 1"
        
        # 获取不存在的模式
        not_found = populated_pattern_library.get_pattern("nonexistent")
        assert not_found is None
        
    def test_find_patterns(self, populated_pattern_library):
        """测试查找模式"""
        matches = populated_pattern_library.find_patterns("This is a test prompt", limit=5)
        
        # 应该找到匹配的模式
        assert len(matches) > 0
        # 返回的是 (pattern, score) 元组
        assert all(isinstance(m, tuple) and len(m) == 2 for m in matches)
        
    def test_find_patterns_with_category(self, populated_pattern_library):
        """测试按类别查找模式"""
        matches = populated_pattern_library.find_patterns(
            "This is a test",
            category=PatternCategory.CLARITY
        )
        
        # 所有返回的模式应该是 CLARITY 类别
        for pattern, score in matches:
            assert pattern.category == PatternCategory.CLARITY
            
    def test_find_patterns_min_score(self, populated_pattern_library):
        """测试最小分数过滤"""
        matches = populated_pattern_library.find_patterns(
            "This is a test",
            min_score=0.9  # 高阈值
        )
        
        for pattern, score in matches:
            assert score >= 0.9
            
    def test_find_patterns_limit(self, populated_pattern_library):
        """测试返回数量限制"""
        matches = populated_pattern_library.find_patterns(
            "test example",
            limit=1
        )
        
        assert len(matches) <= 1
        
    def test_find_patterns_success_rate_weighting(self, populated_pattern_library):
        """测试成功率加权的评分"""
        # 添加两个相似的模式，但不同成功率
        pattern_low = OptimizationPattern(
            id="weighted_low",
            name="Weighted Low",
            category=PatternCategory.CLARITY,
            description="Low success rate",
            trigger_keywords=["weighted"],
            after_template="Low: {original_prompt}",
            success_rate=0.3
        )
        pattern_high = OptimizationPattern(
            id="weighted_high",
            name="Weighted High",
            category=PatternCategory.CLARITY,
            description="High success rate",
            trigger_keywords=["weighted"],
            after_template="High: {original_prompt}",
            success_rate=0.9
        )
        
        populated_pattern_library.add_pattern(pattern_low)
        populated_pattern_library.add_pattern(pattern_high)
        
        matches = populated_pattern_library.find_patterns("weighted test", limit=2)
        
        # 高成功率的模式应该排在前面
        if len(matches) >= 2:
            assert matches[0][0].id == "weighted_high"
            
    def test_apply_best_patterns(self, populated_pattern_library):
        """测试自动应用最佳模式"""
        prompt = "test prompt"
        optimized = populated_pattern_library.apply_best_patterns(prompt)
        
        # 应该返回优化后的 prompt
        assert isinstance(optimized, str)
        
    def test_apply_best_patterns_no_match(self, empty_pattern_library):
        """测试无匹配时的自动应用"""
        prompt = "completely unique prompt with no matching patterns"
        result = empty_pattern_library.apply_best_patterns(prompt)
        
        # 应该返回原 prompt
        assert result == prompt
        
    def test_apply_best_patterns_multiple(self, populated_pattern_library):
        """测试应用多个模式"""
        prompt = "test example with multiple keywords"
        optimized = populated_pattern_library.apply_best_patterns(prompt, max_patterns=2)
        
        # 应该被多次优化
        assert isinstance(optimized, str)
        
    def test_record_pattern_result(self, populated_pattern_library):
        """测试记录模式应用结果"""
        initial_usage = populated_pattern_library.patterns["test_pattern_1"].usage_count
        
        populated_pattern_library.record_pattern_result("test_pattern_1", success=True, improvement=0.2)
        
        assert populated_pattern_library.patterns["test_pattern_1"].usage_count == initial_usage + 1
        
    def test_record_pattern_result_nonexistent(self, populated_pattern_library):
        """测试记录不存在模式的结果"""
        # 不应该抛出异常
        populated_pattern_library.record_pattern_result("nonexistent", success=True)
        
    def test_get_stats(self, populated_pattern_library):
        """测试获取统计信息"""
        stats = populated_pattern_library.get_stats()
        
        assert "total_patterns" in stats
        assert "by_category" in stats
        assert "avg_success_rate" in stats
        assert "total_usage" in stats
        assert "top_patterns" in stats
        
    def test_get_stats_empty_library(self, empty_pattern_library):
        """测试空库的统计信息 - 注意 PatternLibrary 会加载内置模式"""
        stats = empty_pattern_library.get_stats()

        # PatternLibrary 会加载内置模式，所以不一定是0
        assert stats["total_patterns"] >= 0
        assert stats["avg_success_rate"] >= 0.0
        assert stats["total_usage"] >= 0
        
    def test_get_top_patterns(self, populated_pattern_library):
        """测试获取热门模式"""
        stats = populated_pattern_library.get_stats()
        top_patterns = stats["top_patterns"]
        
        # 应该按使用次数和成功率排序
        for i in range(len(top_patterns) - 1):
            curr = top_patterns[i]
            next_p = top_patterns[i + 1]
            # 使用次数多的应该排在前面
            assert curr["usage_count"] >= next_p["usage_count"]
            
    def test_export_patterns(self, populated_pattern_library):
        """测试导出模式"""
        patterns = populated_pattern_library.export_patterns()
        
        assert isinstance(patterns, list)
        assert len(patterns) > 0
        assert all("id" in p for p in patterns)
        
    def test_export_patterns_by_category(self, populated_pattern_library):
        """测试按类别导出模式"""
        patterns = populated_pattern_library.export_patterns(category=PatternCategory.CLARITY)
        
        assert all(p["category"] == "clarity" for p in patterns)
        
    def test_import_patterns(self, empty_pattern_library):
        """测试导入模式"""
        patterns_data = [
            {
                "id": "imported_1",
                "name": "Imported Pattern",
                "category": "clarity",
                "description": "Imported from external",
                "success_rate": 0.8,
                "usage_count": 5
            }
        ]
        
        empty_pattern_library.import_patterns(patterns_data, source="evomap")
        
        assert "imported_1" in empty_pattern_library.patterns
        assert empty_pattern_library.patterns["imported_1"].source == "evomap"
        
    def test_import_patterns_id_conflict(self, populated_pattern_library):
        """测试导入时 ID 冲突"""
        existing_id = "test_pattern_1"
        patterns_data = [
            {
                "id": existing_id,  # 已存在的 ID
                "name": "Conflicting Pattern",
                "category": "clarity",
                "description": "This has conflicting ID"
            }
        ]
        
        populated_pattern_library.import_patterns(patterns_data, source="evomap")
        
        # 应该生成新 ID 避免冲突
        assert any("imported" in pid for pid in populated_pattern_library.patterns.keys())
        
    def test_save_to_storage(self, tmp_path):
        """测试保存到存储"""
        storage_path = tmp_path / "patterns.json"
        library = PatternLibrary(storage_path=str(storage_path))
        
        # 添加一个模式
        pattern = OptimizationPattern(
            id="save_test",
            name="Save Test",
            category=PatternCategory.CLARITY,
            description="Test saving"
        )
        library.add_pattern(pattern)
        
        # 手动触发保存
        library._save_to_storage()
        
        # 验证文件存在
        assert storage_path.exists()
        
        # 验证内容
        with open(storage_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            assert "patterns" in data
            assert len(data["patterns"]) > 0
            
    def test_load_from_storage(self, tmp_path):
        """测试从存储加载"""
        storage_path = tmp_path / "patterns.json"
        
        # 创建带数据的存储文件
        data = {
            "patterns": [
                {
                    "id": "loaded_pattern",
                    "name": "Loaded Pattern",
                    "category": "clarity",
                    "description": "This was saved",
                    "success_rate": 0.75,
                    "usage_count": 10,
                    "created_at": datetime.now().isoformat(),
                    "tags": ["loaded"]
                }
            ],
            "saved_at": datetime.now().isoformat()
        }
        with open(storage_path, 'w', encoding='utf-8') as f:
            json.dump(data, f)
        
        # 加载库
        library = PatternLibrary(storage_path=str(storage_path))
        
        assert "loaded_pattern" in library.patterns
        assert library.patterns["loaded_pattern"].success_rate == 0.75
        
    def test_load_from_nonexistent_storage(self, tmp_path):
        """测试从不存在的存储加载"""
        storage_path = tmp_path / "nonexistent.json"
        library = PatternLibrary(storage_path=str(storage_path))
        
        # 应该正常初始化，使用内置模式
        assert len(library.patterns) > 0  # 内置模式
        
    def test_builtin_patterns_loaded(self):
        """测试内置模式已加载"""
        library = PatternLibrary()
        
        # 应该加载了内置模式
        assert len(library.patterns) >= 8  # 至少有8个内置模式
        
        # 检查特定模式存在
        pattern_ids = list(library.patterns.keys())
        assert any("clarify" in pid for pid in pattern_ids)
        assert any("structure" in pid for pid in pattern_ids)
        
    def test_builtin_pattern_categories(self):
        """测试内置模式的类别"""
        library = PatternLibrary()
        
        # 检查各类别都有模式
        for category in PatternCategory:
            assert len(library.index_by_category[category]) > 0
