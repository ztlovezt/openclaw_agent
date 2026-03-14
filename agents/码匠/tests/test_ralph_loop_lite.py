"""
Tests for Ralph Loop Lite Core Module
Tests: RalphLoopLite, ReflectionGenerator, PromptOptimizer, EffectivenessEvaluator
"""
import pytest
import hashlib
from datetime import datetime

from ralph_loop_lite import (
    ExecutionResult, Issue, ReflectionResult, EvaluationScore,
    OptimizationResult, ABTestResult,
    IssueSeverity, OptimizationStatus,
    ReflectionGenerator, PromptOptimizer, EffectivenessEvaluator, RalphLoopLite,
    mock_execution_func
)


# ===== ExecutionResult Tests =====

class TestExecutionResult:
    """测试 ExecutionResult 数据类"""
    
    def test_execution_result_creation(self, sample_execution_result):
        """测试 ExecutionResult 创建"""
        assert sample_execution_result.prompt_id == "test_001"
        assert sample_execution_result.status == "success"
        assert sample_execution_result.latency_ms == 500
        
    def test_execution_result_to_dict(self, sample_execution_result):
        """测试 to_dict 方法"""
        result_dict = sample_execution_result.to_dict()
        assert result_dict["prompt_id"] == "test_001"
        assert result_dict["status"] == "success"
        assert result_dict["latency_ms"] == 500
        assert "timestamp" in result_dict
        
    def test_execution_result_with_empty_output(self):
        """测试空输出的执行结果"""
        result = ExecutionResult(
            prompt_id="empty_test",
            output="",
            latency_ms=100,
            status="success"
        )
        assert result.output == ""
        assert result.status == "success"


# ===== Issue Tests =====

class TestIssue:
    """测试 Issue 数据类"""
    
    def test_issue_creation(self, sample_issue):
        """测试 Issue 创建"""
        assert sample_issue.id == "issue_001"
        assert sample_issue.severity == IssueSeverity.MEDIUM
        assert sample_issue.confidence == 0.8
        
    def test_issue_severity_levels(self):
        """测试所有严重程度级别"""
        for severity in IssueSeverity:
            issue = Issue(
                id=f"test_{severity.value}",
                description="Test",
                severity=severity,
                category="test",
                suggestion="Fix it",
                confidence=1.0
            )
            assert issue.severity == severity


# ===== ReflectionResult Tests =====

class TestReflectionResult:
    """测试 ReflectionResult 数据类"""
    
    def test_reflection_result_creation(self, sample_reflection_result):
        """测试 ReflectionResult 创建"""
        assert len(sample_reflection_result.issues) == 2
        assert len(sample_reflection_result.suggestions) == 2
        assert sample_reflection_result.confidence == 0.77
        
    def test_has_critical_issues_true(self):
        """测试 has_critical_issues 方法返回 True"""
        reflection = ReflectionResult(
            issues=[
                Issue(
                    id="critical_001",
                    description="Critical error",
                    severity=IssueSeverity.CRITICAL,
                    category="execution",
                    suggestion="Fix immediately",
                    confidence=0.95
                )
            ],
            suggestions=["Fix it"],
            confidence=0.9
        )
        assert reflection.has_critical_issues() is True
        
    def test_has_critical_issues_false(self, sample_reflection_result):
        """测试 has_critical_issues 方法返回 False"""
        assert sample_reflection_result.has_critical_issues() is False
        
    def test_get_high_priority_issues(self, sample_reflection_result):
        """测试 get_high_priority_issues 方法"""
        high_priority = sample_reflection_result.get_high_priority_issues()
        assert len(high_priority) == 1
        assert high_priority[0].severity == IssueSeverity.HIGH
        
    def test_get_high_priority_issues_empty(self):
        """测试没有高优先级问题的情况"""
        reflection = ReflectionResult(
            issues=[
                Issue(
                    id="low_001",
                    description="Minor issue",
                    severity=IssueSeverity.LOW,
                    category="style",
                    suggestion="Consider fixing",
                    confidence=0.5
                )
            ],
            suggestions=["Consider fixing"],
            confidence=0.6
        )
        assert len(reflection.get_high_priority_issues()) == 0


# ===== EvaluationScore Tests =====

class TestEvaluationScore:
    """测试 EvaluationScore 数据类"""
    
    def test_evaluation_score_creation(self, sample_evaluation_score):
        """测试 EvaluationScore 创建"""
        assert sample_evaluation_score.accuracy == 0.85
        assert sample_evaluation_score.completeness == 0.80
        
    def test_overall_score_calculation(self, sample_evaluation_score):
        """测试 overall 评分计算"""
        expected = (
            0.85 * 0.3 +  # accuracy
            0.80 * 0.25 +  # completeness
            0.90 * 0.2 +   # consistency
            0.75 * 0.15 +  # efficiency
            0.70 * 0.1     # format
        )
        assert abs(sample_evaluation_score.overall - expected) < 0.001
        
    def test_overall_score_with_zeros(self):
        """测试全零评分的 overall 计算"""
        score = EvaluationScore(0, 0, 0, 0, 0)
        assert score.overall == 0
        
    def test_overall_score_with_ones(self):
        """测试全满评分的 overall 计算"""
        score = EvaluationScore(1, 1, 1, 1, 1)
        assert score.overall == 1.0


# ===== ABTestResult Tests =====

class TestABTestResult:
    """测试 ABTestResult 数据类"""
    
    def test_ab_test_result_creation(self, sample_evaluation_score):
        """测试 ABTestResult 创建"""
        result = ABTestResult(
            prompt_a="Original prompt",
            prompt_b="Optimized prompt",
            score_a=sample_evaluation_score,
            score_b=EvaluationScore(0.90, 0.85, 0.88, 0.80, 0.75),
            iterations=10,
            improvement_pct=15.5,
            std_a=0.05,
            std_b=0.04,
            winner="B",
            is_significant=True
        )
        assert result.winner == "B"
        assert result.improvement_pct == 15.5
        assert result.is_significant is True
        
    def test_to_dict(self, sample_evaluation_score):
        """测试 to_dict 方法"""
        result = ABTestResult(
            prompt_a="Original prompt that is quite long",
            prompt_b="Optimized prompt that is also long",
            score_a=sample_evaluation_score,
            score_b=sample_evaluation_score,
            iterations=5,
            improvement_pct=0.0,
            std_a=0.1,
            std_b=0.1,
            winner="tie",
            is_significant=False
        )
        result_dict = result.to_dict()
        assert "prompt_a_preview" in result_dict
        assert result_dict["winner"] == "tie"
        assert result_dict["is_significant"] is False
        assert "score_a" in result_dict
        assert "score_b" in result_dict


# ===== ReflectionGenerator Tests =====

class TestReflectionGenerator:
    """测试 ReflectionGenerator 类"""
    
    def test_initialization(self):
        """测试初始化"""
        generator = ReflectionGenerator()
        assert generator.issue_counter == 0
        
    def test_analyze_clarity_issues(self, sample_execution_result):
        """测试清晰度问题检测"""
        generator = ReflectionGenerator()
        # 包含模糊词汇的 prompt
        prompt = "Do something with the data somehow"
        result = generator.analyze(prompt, sample_execution_result)
        
        # 应该检测到模糊词汇问题
        clarity_issues = [i for i in result.issues if i.category == "clarity"]
        assert len(clarity_issues) > 0
        
    def test_analyze_structure_issues(self):
        """测试结构问题检测"""
        generator = ReflectionGenerator()
        # 不包含 format/output 关键字的 prompt
        prompt = "Tell me about AI" * 20  # 超过50词但没有示例
        result = ExecutionResult(
            prompt_id="test_struct",
            output="Some output",
            latency_ms=500,
            status="success"
        )
        reflection = generator.analyze(prompt, result)
        
        # 应该检测到结构问题
        structure_issues = [i for i in reflection.issues if i.category == "structure"]
        assert len(structure_issues) > 0
        
    def test_analyze_empty_output(self):
        """测试空输出检测"""
        generator = ReflectionGenerator()
        prompt = "Test prompt"
        result = ExecutionResult(
            prompt_id="test_empty",
            output="",
            latency_ms=100,
            status="failure"
        )
        reflection = generator.analyze(prompt, result)
        
        # 应该检测到执行问题
        execution_issues = [i for i in reflection.issues if i.category == "execution"]
        assert len(execution_issues) > 0
        assert any(i.severity == IssueSeverity.CRITICAL for i in execution_issues)
        
    def test_analyze_error_keywords(self):
        """测试错误关键词检测"""
        generator = ReflectionGenerator()
        prompt = "Test prompt"
        result = ExecutionResult(
            prompt_id="test_error",
            output="Sorry, I cannot process this request due to an error",
            latency_ms=500,
            status="failure"
        )
        reflection = generator.analyze(prompt, result)
        
        execution_issues = [i for i in reflection.issues if i.category == "execution"]
        assert len(execution_issues) > 0
        
    def test_analyze_high_latency(self):
        """测试高延迟检测"""
        generator = ReflectionGenerator()
        prompt = "Test prompt"
        result = ExecutionResult(
            prompt_id="test_slow",
            output="Some output",
            latency_ms=6000,  # 超过 5000ms
            status="success"
        )
        reflection = generator.analyze(prompt, result)
        
        efficiency_issues = [i for i in reflection.issues if i.category == "efficiency"]
        assert len(efficiency_issues) > 0
        
    def test_analyze_no_issues(self):
        """测试无问题的 prompt"""
        generator = ReflectionGenerator()
        # 一个好的 prompt
        prompt = """Please analyze the following data and provide output in this format:
        
[ANALYSIS]
Your analysis here

[OUTPUT]
Final result

Example:
Input: Sample
Output: Result"""
        result = ExecutionResult(
            prompt_id="test_good",
            output="Good structured output",
            latency_ms=500,
            status="success"
        )
        reflection = generator.analyze(prompt, result)
        
        # 应该没有严重问题
        assert not reflection.has_critical_issues()
        
    def test_generate_suggestions_deduplication(self):
        """测试建议去重"""
        generator = ReflectionGenerator()
        issues = [
            Issue(
                id="i1",
                description="Test 1",
                severity=IssueSeverity.LOW,
                category="clarity",
                suggestion="Same suggestion",
                confidence=0.8
            ),
            Issue(
                id="i2",
                description="Test 2",
                severity=IssueSeverity.LOW,
                category="clarity",
                suggestion="Same suggestion",  # 重复建议
                confidence=0.8
            )
        ]
        suggestions = generator._generate_suggestions(issues, "test prompt")
        # 重复建议应该被去重
        assert len(suggestions) == len(set(suggestions))


# ===== PromptOptimizer Tests =====

class TestPromptOptimizer:
    """测试 PromptOptimizer 类"""
    
    def test_initialization(self):
        """测试初始化"""
        optimizer = PromptOptimizer()
        assert len(optimizer.templates) > 0
        
    def test_custom_templates(self):
        """测试自定义模板"""
        custom_templates = {
            "custom": "Custom: {original_prompt}"
        }
        optimizer = PromptOptimizer(custom_templates)
        assert "custom" in optimizer.templates
        
    def test_optimize_no_issues(self, sample_prompt):
        """测试无问题时的优化（应返回原 prompt）"""
        optimizer = PromptOptimizer()
        reflection = ReflectionResult(
            issues=[],
            suggestions=[],
            confidence=1.0
        )
        result = optimizer.optimize(sample_prompt, reflection)
        assert result == sample_prompt
        
    def test_optimize_with_issues(self, sample_prompt):
        """测试有问题时的优化"""
        optimizer = PromptOptimizer()
        reflection = ReflectionResult(
            issues=[
                Issue(
                    id="i1",
                    description="Structure issue",
                    severity=IssueSeverity.HIGH,
                    category="structure",
                    suggestion="Add structure",
                    confidence=0.8
                )
            ],
            suggestions=["Add structure"],
            confidence=0.8
        )
        result = optimizer.optimize(sample_prompt, reflection)
        # 应该应用模板
        assert result != sample_prompt
        assert len(result) > len(sample_prompt)
        
    def test_add_custom_template(self):
        """测试添加自定义模板"""
        optimizer = PromptOptimizer()
        optimizer.add_custom_template("test", "Test: {original_prompt}")
        assert "test" in optimizer.templates
        
    def test_select_strategy_avoids_duplicates(self):
        """测试策略选择避免重复"""
        optimizer = PromptOptimizer()
        issue = Issue(
            id="i1",
            description="Test",
            severity=IssueSeverity.LOW,
            category="clarity",
            suggestion="Clarify",
            confidence=0.8
        )
        # 第一次选择
        strategy = optimizer._select_strategy(issue, set())
        assert strategy is not None
        # 第二次选择（相同策略已在应用集合中）
        strategy2 = optimizer._select_strategy(issue, {strategy})
        # 应该返回 None 以避免重复
        assert strategy2 is None


# ===== EffectivenessEvaluator Tests =====

class TestEffectivenessEvaluator:
    """测试 EffectivenessEvaluator 类"""
    
    def test_initialization(self):
        """测试初始化"""
        evaluator = EffectivenessEvaluator()
        assert evaluator.sample_size == 5
        
    def test_custom_sample_size(self):
        """测试自定义样本大小"""
        evaluator = EffectivenessEvaluator(sample_size=10)
        assert evaluator.sample_size == 10
        
    def test_evaluate_with_mock_executor(self, mock_executor):
        """测试评估功能"""
        evaluator = EffectivenessEvaluator(sample_size=3)
        prompt = "Test prompt with format specification"
        score = evaluator.evaluate(prompt, mock_executor)
        
        assert 0 <= score.accuracy <= 1
        assert 0 <= score.completeness <= 1
        assert 0 <= score.overall <= 1
        
    def test_evaluate_with_failure(self, mock_executor_failure):
        """测试执行失败时的评估"""
        evaluator = EffectivenessEvaluator(sample_size=2)
        prompt = "Test prompt"
        score = evaluator.evaluate(prompt, mock_executor_failure)
        
        # 失败时准确率应该低
        assert score.accuracy == 0  # 所有执行都失败
        
    def test_evaluate_empty_results(self):
        """测试空结果评分"""
        evaluator = EffectivenessEvaluator()
        scores = evaluator._calculate_scores([])
        assert scores.overall == 0
        
    def test_ab_test(self, mock_executor):
        """测试 A/B 测试"""
        evaluator = EffectivenessEvaluator(sample_size=3)
        prompt_a = "Simple prompt"
        prompt_b = "Prompt with format and example specifications"
        
        result = evaluator.ab_test(prompt_a, prompt_b, mock_executor, iterations=5)
        
        assert result.prompt_a == prompt_a
        assert result.prompt_b == prompt_b
        assert result.iterations == 5
        assert result.winner in ["A", "B", "tie"]
        assert hasattr(result, 'is_significant')
        assert hasattr(result, 'improvement_pct')
        
    def test_ab_test_statistical_significance(self, mock_executor):
        """测试 A/B 测试统计显著性"""
        evaluator = EffectivenessEvaluator(sample_size=3)
        prompt_a = "Do something"  # 低质量
        prompt_b = "Please analyze with [ANALYSIS] and [OUTPUT] format. Example: input=1, output=2"
        
        result = evaluator.ab_test(prompt_a, prompt_b, mock_executor, iterations=10)
        
        # 检查统计指标存在
        assert result.std_a >= 0
        assert result.std_b >= 0
        assert isinstance(result.is_significant, bool)
        
    def test_format_score_calculation(self):
        """测试格式分计算"""
        evaluator = EffectivenessEvaluator(sample_size=2)
        
        # 创建带结构化标记的结果
        results = [
            ExecutionResult(
                prompt_id="t1",
                output="```code```\n\n- Item 1\n- Item 2",
                latency_ms=500,
                status="success"
            ),
            ExecutionResult(
                prompt_id="t2",
                output="[SECTION]\nContent\n\n1. Item",
                latency_ms=500,
                status="success"
            )
        ]
        
        score = evaluator._calculate_scores(results)
        # 应该有较高的格式分
        assert score.format_score > 0.5
        
    def test_consistency_calculation(self):
        """测试一致性计算"""
        evaluator = EffectivenessEvaluator(sample_size=3)
        
        # 相似长度的输出应该有一致性高分
        results = [
            ExecutionResult(
                prompt_id="t1",
                output="Output of similar length",
                latency_ms=500,
                status="success"
            ),
            ExecutionResult(
                prompt_id="t2",
                output="Output of similar length too",
                latency_ms=500,
                status="success"
            )
        ]
        
        score = evaluator._calculate_scores(results)
        assert score.consistency > 0


# ===== RalphLoopLite Tests =====

class TestRalphLoopLite:
    """测试 RalphLoopLite 主类"""
    
    def test_initialization(self):
        """测试初始化"""
        ralph = RalphLoopLite()
        assert ralph.config["max_iterations"] == 5
        assert ralph.config["min_improvement"] == 0.05
        assert len(ralph.history) == 0
        
    def test_custom_config(self):
        """测试自定义配置"""
        config = {"max_iterations": 10, "min_improvement": 0.1}
        ralph = RalphLoopLite(config=config)
        assert ralph.config["max_iterations"] == 10
        assert ralph.config["min_improvement"] == 0.1
        # 默认配置应该保留
        assert "enable_ab_test" in ralph.config
        
    def test_optimize_no_issues(self, sample_prompt, mock_executor):
        """测试无问题时的优化"""
        ralph = RalphLoopLite()
        result = mock_executor(sample_prompt)

        # 创建一个无问题的 prompt
        good_prompt = """Please analyze the following and provide output in [ANALYSIS] and [OUTPUT] format.

Example:
Input: test
Output: result"""
        good_result = ExecutionResult(
            prompt_id="good",
            output="Good structured output with enough content to pass the too_short check",
            latency_ms=500,
            status="success"
        )

        opt_result = ralph.optimize(good_prompt, good_result, mock_executor)

        # 即使是无问题，也可能执行了优化迭代
        assert opt_result.status in [OptimizationStatus.NO_IMPROVEMENT, OptimizationStatus.SUCCESS]
        
    def test_optimize_with_improvement(self, sample_prompt_with_issues, mock_executor):
        """测试有改进时的优化"""
        ralph = RalphLoopLite(config={"ab_test_samples": 3})
        result = mock_executor(sample_prompt_with_issues)
        
        opt_result = ralph.optimize(sample_prompt_with_issues, result, mock_executor)
        
        # 应该检测到问题并优化
        assert opt_result.status == OptimizationStatus.SUCCESS
        assert opt_result.iterations >= 1
        assert len(opt_result.reflection.issues) > 0
        assert opt_result.optimized_prompt != sample_prompt_with_issues
        
    def test_optimize_without_ab_test(self, sample_prompt_with_issues, mock_executor):
        """测试禁用 A/B 测试的优化"""
        ralph = RalphLoopLite(config={"enable_ab_test": False})
        result = mock_executor(sample_prompt_with_issues)
        
        opt_result = ralph.optimize(sample_prompt_with_issues, result, mock_executor)
        
        assert opt_result.status == OptimizationStatus.SUCCESS
        assert opt_result.evaluation is None  # 没有 A/B 测试
        
    def test_iterative_optimize(self, mock_executor):
        """测试迭代优化"""
        ralph = RalphLoopLite(config={"max_iterations": 3, "ab_test_samples": 2})
        prompt = "Do something"
        
        result = ralph.iterative_optimize(prompt, mock_executor)
        
        assert result.iterations >= 1
        assert result.status == OptimizationStatus.SUCCESS
        
    def test_get_stats_empty_history(self):
        """测试空历史的统计"""
        ralph = RalphLoopLite()
        stats = ralph.get_stats()
        assert stats["total_optimizations"] == 0
        
    def test_get_stats_with_history(self, sample_prompt_with_issues, mock_executor):
        """测试有历史记录的统计"""
        ralph = RalphLoopLite(config={"ab_test_samples": 2})
        result = mock_executor(sample_prompt_with_issues)
        
        ralph.optimize(sample_prompt_with_issues, result, mock_executor)
        
        stats = ralph.get_stats()
        assert stats["total_optimizations"] == 1
        assert stats["successful"] == 1
        assert stats["success_rate"] == 1.0
        
    def test_history_tracking(self, sample_prompt_with_issues, mock_executor):
        """测试历史记录跟踪"""
        ralph = RalphLoopLite(config={"ab_test_samples": 2})
        result = mock_executor(sample_prompt_with_issues)
        
        ralph.optimize(sample_prompt_with_issues, result, mock_executor)
        ralph.optimize(sample_prompt_with_issues, result, mock_executor)
        
        assert len(ralph.history) == 2
        
    def test_optimization_result_to_dict(self, sample_reflection_result):
        """测试 OptimizationResult 的 to_dict 方法"""
        result = OptimizationResult(
            original_prompt="Original",
            optimized_prompt="Optimized",
            reflection=sample_reflection_result,
            evaluation=None,
            status=OptimizationStatus.SUCCESS,
            iterations=1,
            improvement_score=0.15
        )
        
        result_dict = result.to_dict()
        assert result_dict["original_prompt"] == "Original"
        assert result_dict["status"] == "success"
        assert result_dict["iterations"] == 1
        assert "reflection" in result_dict
        
    def test_mock_execution_func(self):
        """测试模拟执行函数"""
        # 高质量 prompt
        good_prompt = "Provide analysis with format and example"
        result1 = mock_execution_func(good_prompt)
        assert result1.status == "success"
        
        # 低质量 prompt
        bad_prompt = "Do it"
        result2 = mock_execution_func(bad_prompt)
        assert result2.status in ["failure", "partial"]
        
    def test_config_override_preserves_defaults(self):
        """测试配置覆盖保留默认值"""
        ralph = RalphLoopLite(config={"max_iterations": 10})
        # 只覆盖一个，其他默认值应该保留
        assert ralph.config["min_improvement"] == RalphLoopLite.DEFAULT_CONFIG["min_improvement"]
        assert ralph.config["confidence_threshold"] == RalphLoopLite.DEFAULT_CONFIG["confidence_threshold"]
        assert ralph.config["max_iterations"] == 10  # 被覆盖
