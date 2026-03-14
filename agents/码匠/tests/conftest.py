"""
Pytest Fixtures for Ralph Loop Lite Tests
"""
import pytest
from datetime import datetime
import hashlib

# Add parent path for imports
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'agents', 'prompt'))

from ralph_loop_lite import (
    ExecutionResult, Issue, ReflectionResult, EvaluationScore,
    IssueSeverity, OptimizationStatus
)
from pattern_library import OptimizationPattern, PatternCategory, PatternLibrary


# ===== Ralph Loop Fixtures =====

@pytest.fixture
def sample_prompt():
    """返回一个标准的测试 prompt"""
    return "Explain how neural networks work in simple terms"


@pytest.fixture
def sample_prompt_with_issues():
    """返回一个有问题的 prompt（模糊词汇）"""
    return "Do something with the data and give me results etc."


@pytest.fixture
def mock_executor():
    """返回一个模拟执行函数，产生可预测的结果"""
    def executor(prompt: str) -> ExecutionResult:
        prompt_id = hashlib.md5(prompt.encode()).hexdigest()[:8]
        
        # 根据 prompt 质量返回不同结果
        quality_score = 0.5
        if "format" in prompt.lower():
            quality_score += 0.2
        if "example" in prompt.lower():
            quality_score += 0.15
        if len(prompt.split()) < 20:
            quality_score -= 0.1
            
        if quality_score > 0.7:
            output = "[ANALYSIS]\nGood analysis\n\n[OUTPUT]\nWell formatted result"
            status = "success"
            latency = 800
        elif quality_score > 0.5:
            output = "Adequate response"
            status = "partial"
            latency = 1200
        else:
            output = "Error: Unable to process"
            status = "failure"
            latency = 2000
            
        return ExecutionResult(
            prompt_id=prompt_id,
            output=output,
            latency_ms=latency,
            status=status,
            metadata={"quality_score": quality_score}
        )
    return executor


@pytest.fixture
def mock_executor_failure():
    """返回一个总是失败的模拟执行函数"""
    def executor(prompt: str) -> ExecutionResult:
        return ExecutionResult(
            prompt_id="fail_001",
            output="",
            latency_ms=0,
            status="failure",
            metadata={"error": "Connection timeout"}
        )
    return executor


@pytest.fixture
def mock_executor_empty():
    """返回一个总是返回空输出的模拟执行函数"""
    def executor(prompt: str) -> ExecutionResult:
        return ExecutionResult(
            prompt_id="empty_001",
            output="",
            latency_ms=100,
            status="success",
            metadata={}
        )
    return executor


@pytest.fixture
def mock_executor_high_latency():
    """返回一个高延迟的模拟执行函数"""
    def executor(prompt: str) -> ExecutionResult:
        return ExecutionResult(
            prompt_id="slow_001",
            output="Some output",
            latency_ms=6000,  # 超过 5000ms 阈值
            status="success",
            metadata={}
        )
    return executor


@pytest.fixture
def sample_execution_result():
    """返回一个标准的执行结果"""
    return ExecutionResult(
        prompt_id="test_001",
        output="This is a test output with some content",
        latency_ms=500,
        status="success",
        metadata={"test": True}
    )


@pytest.fixture
def sample_execution_result_failure():
    """返回一个失败的执行结果"""
    return ExecutionResult(
        prompt_id="test_002",
        output="Error: unable to complete request",
        latency_ms=300,
        status="failure",
        metadata={}
    )


@pytest.fixture
def sample_issue():
    """返回一个标准的问题实例"""
    return Issue(
        id="issue_001",
        description="Test issue description",
        severity=IssueSeverity.MEDIUM,
        category="clarity",
        suggestion="Fix this issue",
        confidence=0.8
    )


@pytest.fixture
def sample_reflection_result():
    """返回一个包含多个问题的反思结果"""
    return ReflectionResult(
        issues=[
            Issue(
                id="issue_001",
                description="Vague terms detected",
                severity=IssueSeverity.MEDIUM,
                category="clarity",
                suggestion="Use specific terms",
                confidence=0.8
            ),
            Issue(
                id="issue_002",
                description="Missing format specification",
                severity=IssueSeverity.HIGH,
                category="structure",
                suggestion="Add format requirements",
                confidence=0.75
            )
        ],
        suggestions=["Use specific terms", "Add format requirements"],
        confidence=0.77,
        metadata={"test": True}
    )


@pytest.fixture
def sample_evaluation_score():
    """返回一个标准的评分"""
    return EvaluationScore(
        accuracy=0.85,
        completeness=0.80,
        consistency=0.90,
        efficiency=0.75,
        format_score=0.70
    )


@pytest.fixture
def sample_evaluation_score_low():
    """返回一个低分评分"""
    return EvaluationScore(
        accuracy=0.30,
        completeness=0.20,
        consistency=0.40,
        efficiency=0.50,
        format_score=0.10
    )


# ===== Pattern Library Fixtures =====

@pytest.fixture
def sample_pattern():
    """返回一个标准的优化模式"""
    return OptimizationPattern(
        id="test_pattern_001",
        name="Test Pattern",
        category=PatternCategory.CLARITY,
        description="A test pattern for unit testing",
        trigger_keywords=["test", "example"],
        after_template="Optimized: {original_prompt}",
        tags=["test", "clarity"]
    )


@pytest.fixture
def sample_pattern_with_regex():
    """返回一个带正则触发条件的模式"""
    return OptimizationPattern(
        id="test_pattern_regex",
        name="Regex Test Pattern",
        category=PatternCategory.STRUCTURE,
        description="Pattern with regex triggers",
        trigger_patterns=[r"\bdo\s+something\b", r"\bmake\s+it\b"],
        after_template="Structured: {original_prompt}",
        tags=["regex", "structure"]
    )


@pytest.fixture
def sample_task():
    """返回一个标准的任务描述"""
    return {
        "id": "task_001",
        "name": "Test Task",
        "description": "Write a function to calculate fibonacci numbers",
        "input": "n = 10",
        "expected_output": "55"
    }


@pytest.fixture
def empty_pattern_library(tmp_path):
    """返回一个空的模式库实例"""
    storage_path = tmp_path / "test_patterns.json"
    return PatternLibrary(storage_path=str(storage_path))


@pytest.fixture
def populated_pattern_library(tmp_path):
    """返回一个包含测试模式的模式库"""
    storage_path = tmp_path / "test_patterns.json"
    library = PatternLibrary(storage_path=str(storage_path))
    
    # 添加一些测试模式
    library.add_pattern(OptimizationPattern(
        id="test_pattern_1",
        name="Test Pattern 1",
        category=PatternCategory.CLARITY,
        description="First test pattern",
        trigger_keywords=["test"],
        after_template="Test1: {original_prompt}",
        success_rate=0.8,
        usage_count=10
    ))
    
    library.add_pattern(OptimizationPattern(
        id="test_pattern_2",
        name="Test Pattern 2",
        category=PatternCategory.STRUCTURE,
        description="Second test pattern",
        trigger_keywords=["example"],
        after_template="Test2: {original_prompt}",
        success_rate=0.6,
        usage_count=5
    ))
    
    return library


# ===== EvoMap Fixtures =====

@pytest.fixture
def mock_evomap_config():
    """返回 EvoMap 测试配置"""
    return {
        "auto_sync": False,
        "sync_interval_minutes": 60,
        "min_local_success_rate": 0.7,
        "min_usage_count": 5,
        "min_global_score": 0.6,
        "conflict_resolution": "newest",
        "upload_enabled": True,
        "download_enabled": True
    }
