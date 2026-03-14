"""
Ralph Loop Lite - 轻量级 Prompt 自优化引擎
核心引擎实现

作者: ⚡ 码匠
日期: 2026-03-13
版本: 1.0.0
"""

import re
import json
import hashlib
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable, Tuple
from enum import Enum
import random


class OptimizationStatus(Enum):
    """优化状态枚举"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    FAILED = "failed"
    NO_IMPROVEMENT = "no_improvement"


class IssueSeverity(Enum):
    """问题严重程度"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class ExecutionResult:
    """Prompt 执行结果"""
    prompt_id: str
    output: str
    latency_ms: float
    status: str  # success | partial | failure
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "prompt_id": self.prompt_id,
            "output": self.output,
            "latency_ms": self.latency_ms,
            "status": self.status,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat()
        }


@dataclass
class Issue:
    """识别到的问题"""
    id: str
    description: str
    severity: IssueSeverity
    category: str
    suggestion: str
    confidence: float


@dataclass
class ReflectionResult:
    """反思结果"""
    issues: List[Issue]
    suggestions: List[str]
    confidence: float
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def has_critical_issues(self) -> bool:
        return any(i.severity == IssueSeverity.CRITICAL for i in self.issues)
    
    def get_high_priority_issues(self) -> List[Issue]:
        return [i for i in self.issues if i.severity in (IssueSeverity.HIGH, IssueSeverity.CRITICAL)]


@dataclass
class EvaluationScore:
    """评分结果"""
    accuracy: float      # 准确性 (0-1)
    completeness: float  # 完整性 (0-1)
    consistency: float   # 一致性 (0-1)
    efficiency: float    # 效率 (0-1)
    format_score: float  # 格式分 (0-1)
    
    @property
    def overall(self) -> float:
        """综合评分，加权平均"""
        weights = {"accuracy": 0.3, "completeness": 0.25, "consistency": 0.2, 
                   "efficiency": 0.15, "format_score": 0.1}
        return (
            self.accuracy * weights["accuracy"] +
            self.completeness * weights["completeness"] +
            self.consistency * weights["consistency"] +
            self.efficiency * weights["efficiency"] +
            self.format_score * weights["format_score"]
        )


@dataclass
class OptimizationResult:
    """优化结果"""
    original_prompt: str
    optimized_prompt: str
    reflection: ReflectionResult
    evaluation: Optional['ABTestResult']
    status: OptimizationStatus
    iterations: int
    improvement_score: float
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "original_prompt": self.original_prompt,
            "optimized_prompt": self.optimized_prompt,
            "reflection": {
                "issues_count": len(self.reflection.issues),
                "suggestions_count": len(self.reflection.suggestions),
                "confidence": self.reflection.confidence
            },
            "evaluation": self.evaluation.to_dict() if self.evaluation else None,
            "status": self.status.value,
            "iterations": self.iterations,
            "improvement_score": self.improvement_score,
            "timestamp": self.timestamp.isoformat()
        }


class ReflectionGenerator:
    """
    反思生成器 - 分析执行结果，识别问题并生成改进建议
    
    使用规则驱动的启发式分析，无需外部 LLM
    """
    
    # 预定义的问题检测规则
    CLARITY_RULES = [
        {
            "id": "vague_terms",
            "pattern": r"\b(something|somehow|etc\.?|and so on|and more)\b",
            "severity": IssueSeverity.MEDIUM,
            "category": "clarity",
            "suggestion": "使用具体明确的描述替代模糊词汇"
        },
        {
            "id": "ambiguous_pronouns",
            "pattern": r"\b(it|this|that|they)\b.*?(?![a-zA-Z])",
            "severity": IssueSeverity.LOW,
            "category": "clarity",
            "suggestion": "明确指代对象，避免歧义"
        }
    ]
    
    STRUCTURE_RULES = [
        {
            "id": "missing_format",
            "check": lambda p: not any(kw in p.lower() for kw in ["format", "output", "return", "provide"]),
            "severity": IssueSeverity.HIGH,
            "category": "structure",
            "suggestion": "添加明确的输出格式要求"
        },
        {
            "id": "no_examples",
            "check": lambda p: "example" not in p.lower() and len(p.split()) > 50,
            "severity": IssueSeverity.MEDIUM,
            "category": "structure",
            "suggestion": "考虑添加示例说明期望输出"
        }
    ]
    
    RESULT_BASED_RULES = [
        {
            "id": "empty_output",
            "check": lambda r: len(r.output.strip()) == 0,
            "severity": IssueSeverity.CRITICAL,
            "category": "execution",
            "suggestion": "Prompt 可能过于复杂或模糊，需要简化"
        },
        {
            "id": "error_keywords",
            "check": lambda r: any(kw in r.output.lower() for kw in ["error", "fail", "cannot", "unable", "sorry"]),
            "severity": IssueSeverity.HIGH,
            "category": "execution",
            "suggestion": "检测到错误关键词，检查指令清晰度"
        },
        {
            "id": "too_short",
            "check": lambda r: len(r.output.split()) < 5 and r.status == "success",
            "severity": IssueSeverity.MEDIUM,
            "category": "completeness",
            "suggestion": "输出过于简短，可能需要更详细的指令"
        },
        {
            "id": "high_latency",
            "check": lambda r: r.latency_ms > 5000,
            "severity": IssueSeverity.LOW,
            "category": "efficiency",
            "suggestion": "响应时间较长，考虑简化 prompt"
        }
    ]
    
    def __init__(self):
        self.issue_counter = 0
    
    def _generate_issue_id(self) -> str:
        """生成唯一问题 ID"""
        self.issue_counter += 1
        return f"issue_{self.issue_counter}_{datetime.now().strftime('%H%M%S')}"
    
    def analyze(self, prompt: str, result: ExecutionResult) -> ReflectionResult:
        """
        分析 prompt 和执行结果，生成反思报告
        
        Args:
            prompt: 原始 prompt 文本
            result: 执行结果
            
        Returns:
            ReflectionResult: 反思结果
        """
        issues = []
        suggestions = []
        
        # 1. 基于规则的问题检测
        issues.extend(self._check_clarity_issues(prompt))
        issues.extend(self._check_structure_issues(prompt))
        issues.extend(self._check_execution_issues(result))
        
        # 2. 生成改进建议
        suggestions = self._generate_suggestions(issues, prompt)
        
        # 3. 计算置信度
        confidence = self._calculate_confidence(issues, result)
        
        return ReflectionResult(
            issues=issues,
            suggestions=suggestions,
            confidence=confidence,
            metadata={
                "prompt_length": len(prompt),
                "output_length": len(result.output),
                "analysis_timestamp": datetime.now().isoformat()
            }
        )
    
    def _check_clarity_issues(self, prompt: str) -> List[Issue]:
        """检查清晰度问题"""
        issues = []
        for rule in self.CLARITY_RULES:
            if re.search(rule["pattern"], prompt, re.IGNORECASE):
                issues.append(Issue(
                    id=self._generate_issue_id(),
                    description=f"检测到 {rule['id']}: {rule['pattern']}",
                    severity=rule["severity"],
                    category=rule["category"],
                    suggestion=rule["suggestion"],
                    confidence=0.8
                ))
        return issues
    
    def _check_structure_issues(self, prompt: str) -> List[Issue]:
        """检查结构问题"""
        issues = []
        for rule in self.STRUCTURE_RULES:
            if rule["check"](prompt):
                issues.append(Issue(
                    id=self._generate_issue_id(),
                    description=f"结构问题: {rule['id']}",
                    severity=rule["severity"],
                    category=rule["category"],
                    suggestion=rule["suggestion"],
                    confidence=0.75
                ))
        return issues
    
    def _check_execution_issues(self, result: ExecutionResult) -> List[Issue]:
        """检查执行结果问题"""
        issues = []
        for rule in self.RESULT_BASED_RULES:
            if rule["check"](result):
                issues.append(Issue(
                    id=self._generate_issue_id(),
                    description=f"执行问题: {rule['id']}",
                    severity=rule["severity"],
                    category=rule["category"],
                    suggestion=rule["suggestion"],
                    confidence=0.9
                ))
        return issues
    
    def _generate_suggestions(self, issues: List[Issue], prompt: str) -> List[str]:
        """基于问题生成改进建议"""
        suggestions = []
        
        # 去重建议
        seen_suggestions = set()
        for issue in issues:
            if issue.suggestion not in seen_suggestions:
                suggestions.append(issue.suggestion)
                seen_suggestions.add(issue.suggestion)
        
        # 根据问题类别添加通用建议
        categories = set(i.category for i in issues)
        if "clarity" in categories:
            suggestions.append("使用更具体的动词和名词")
        if "structure" in categories:
            suggestions.append("添加明确的输出格式示例")
        if "execution" in categories:
            suggestions.append("将复杂任务拆分为多个步骤")
        
        return suggestions
    
    def _calculate_confidence(self, issues: List[Issue], result: ExecutionResult) -> float:
        """计算分析置信度"""
        base_confidence = 0.7
        
        # 根据问题数量调整
        if len(issues) == 0:
            base_confidence += 0.1
        elif len(issues) > 3:
            base_confidence -= 0.1
        
        # 根据执行状态调整
        if result.status == "failure":
            base_confidence += 0.1
        
        return min(max(base_confidence, 0.0), 1.0)


class PromptOptimizer:
    """
    Prompt 优化器 - 基于反思结果应用优化策略
    
    使用模板驱动的优化方法，支持多种优化策略
    """
    
    # 优化策略模板
    TEMPLATES = {
        "add_structure": """Please provide your response in the following structured format:

[ANALYSIS]
Your analysis here

[OUTPUT]
Your final output here

Original request:
{original_prompt}""",
        
        "add_examples": """Here are examples of the expected format:

Example 1:
Input: Sample input 1
Output: Expected output 1

Example 2:
Input: Sample input 2
Output: Expected output 2

Now, please process the following:
{original_prompt}""",
        
        "add_constraints": """{original_prompt}

Requirements:
- Be concise and specific
- Provide only the requested information
- Use the specified format""",
        
        "simplify": """Task: {original_prompt}

Instructions: Break down the above task into clear, actionable steps.""",
        
        "clarify": """Context and Task:
{original_prompt}

Please ensure your response:
1. Addresses all parts of the request
2. Uses clear, unambiguous language
3. Provides specific details where applicable"""
    }
    
    def __init__(self, templates: Optional[Dict[str, str]] = None):
        self.templates = templates or self.TEMPLATES.copy()
    
    def optimize(self, prompt: str, reflection: ReflectionResult) -> str:
        """
        优化 prompt
        
        Args:
            prompt: 原始 prompt
            reflection: 反思结果
            
        Returns:
            str: 优化后的 prompt
        """
        if not reflection.issues:
            return prompt
        
        # 根据问题类别选择优化策略
        optimized = prompt
        
        # 按严重程度排序问题
        severity_order = {
            IssueSeverity.CRITICAL: 0,
            IssueSeverity.HIGH: 1,
            IssueSeverity.MEDIUM: 2,
            IssueSeverity.LOW: 3
        }
        sorted_issues = sorted(reflection.issues, key=lambda x: severity_order[x.severity])
        
        # 应用优化策略
        applied_strategies = set()
        for issue in sorted_issues:
            strategy = self._select_strategy(issue, applied_strategies)
            if strategy:
                optimized = self._apply_strategy(optimized, strategy)
                applied_strategies.add(strategy)
        
        return optimized
    
    def _select_strategy(self, issue: Issue, applied: set) -> Optional[str]:
        """根据问题选择优化策略"""
        strategy_map = {
            "clarity": "clarify",
            "structure": "add_structure",
            "execution": "add_examples",
            "completeness": "add_constraints",
            "efficiency": "simplify"
        }
        
        strategy = strategy_map.get(issue.category, "clarify")
        
        # 避免重复应用相同策略
        if strategy in applied and len(applied) > 0:
            return None
        
        return strategy
    
    def _apply_strategy(self, prompt: str, strategy: str) -> str:
        """应用优化策略"""
        template = self.templates.get(strategy)
        if not template:
            return prompt
        
        return template.format(original_prompt=prompt)
    
    def add_custom_template(self, name: str, template: str):
        """添加自定义优化模板"""
        self.templates[name] = template


class EffectivenessEvaluator:
    """
    效果评估器 - 评估优化效果，支持 A/B 测试
    
    基于启发式规则和统计方法评估 prompt 效果
    """
    
    def __init__(self, sample_size: int = 5):
        self.sample_size = sample_size
    
    def evaluate(self, prompt: str, execution_func: Callable[[str], ExecutionResult]) -> EvaluationScore:
        """
        评估 prompt 效果
        
        Args:
            prompt: 要评估的 prompt
            execution_func: 执行函数，接收 prompt 返回 ExecutionResult
            
        Returns:
            EvaluationScore: 评分结果
        """
        results = []
        
        # 多次执行获取统计样本
        for _ in range(self.sample_size):
            try:
                result = execution_func(prompt)
                results.append(result)
            except Exception as e:
                # 执行失败记为失败结果
                results.append(ExecutionResult(
                    prompt_id=hashlib.md5(prompt.encode()).hexdigest()[:8],
                    output="",
                    latency_ms=0,
                    status="failure",
                    metadata={"error": str(e)}
                ))
        
        return self._calculate_scores(results)
    
    def _calculate_scores(self, results: List[ExecutionResult]) -> EvaluationScore:
        """计算综合评分"""
        if not results:
            return EvaluationScore(0, 0, 0, 0, 0)
        
        # 准确性: 成功结果比例
        success_count = sum(1 for r in results if r.status == "success")
        accuracy = success_count / len(results)
        
        # 完整性: 输出平均长度归一化
        avg_length = sum(len(r.output.split()) for r in results) / len(results)
        completeness = min(avg_length / 100, 1.0)  # 假设100词为完整
        
        # 一致性: 输出相似度 (使用简单方差)
        lengths = [len(r.output) for r in results]
        if lengths:
            mean_len = sum(lengths) / len(lengths)
            variance = sum((l - mean_len) ** 2 for l in lengths) / len(lengths)
            consistency = max(0, 1 - variance / 10000)  # 归一化
        else:
            consistency = 0
        
        # 效率: 基于延迟
        avg_latency = sum(r.latency_ms for r in results) / len(results)
        efficiency = max(0, 1 - avg_latency / 5000)  # 假设5秒为基准
        
        # 格式分: 检查输出结构
        format_scores = []
        for r in results:
            score = 0
            if r.output:
                # 有结构化标记加分
                if any(marker in r.output for marker in ["```", "===", "---", "[", "]"]):
                    score += 0.5
                # 有列表标记加分
                if any(marker in r.output for marker in ["- ", "1. ", "* "]):
                    score += 0.3
                # 有段落结构加分
                if "\n\n" in r.output:
                    score += 0.2
            format_scores.append(min(score, 1.0))
        format_score = sum(format_scores) / len(format_scores) if format_scores else 0
        
        return EvaluationScore(
            accuracy=accuracy,
            completeness=completeness,
            consistency=consistency,
            efficiency=efficiency,
            format_score=format_score
        )
    
    def ab_test(self, prompt_a: str, prompt_b: str, 
                execution_func: Callable[[str], ExecutionResult],
                iterations: int = 10) -> 'ABTestResult':
        """
        A/B 测试两个 prompt
        
        Args:
            prompt_a: 原始 prompt (A版)
            prompt_b: 优化后的 prompt (B版)
            execution_func: 执行函数
            iterations: 测试次数
            
        Returns:
            ABTestResult: A/B 测试结果
        """
        score_a = self.evaluate(prompt_a, execution_func)
        score_b = self.evaluate(prompt_b, execution_func)
        
        # 额外运行多轮测试统计显著性
        scores_a = []
        scores_b = []
        
        for _ in range(iterations):
            scores_a.append(self.evaluate(prompt_a, execution_func).overall)
            scores_b.append(self.evaluate(prompt_b, execution_func).overall)
        
        # 计算统计指标
        mean_a = sum(scores_a) / len(scores_a)
        mean_b = sum(scores_b) / len(scores_b)
        
        # 简单标准差计算
        std_a = (sum((s - mean_a) ** 2 for s in scores_a) / len(scores_a)) ** 0.5
        std_b = (sum((s - mean_b) ** 2 for s in scores_b) / len(scores_b)) ** 0.5
        
        improvement = ((mean_b - mean_a) / mean_a * 100) if mean_a > 0 else 0
        
        return ABTestResult(
            prompt_a=prompt_a,
            prompt_b=prompt_b,
            score_a=score_a,
            score_b=score_b,
            iterations=iterations,
            improvement_pct=improvement,
            std_a=std_a,
            std_b=std_b,
            winner="B" if mean_b > mean_a else "A" if mean_a > mean_b else "tie",
            is_significant=abs(improvement) > 5 and std_b < std_a * 1.5
        )


@dataclass
class ABTestResult:
    """A/B 测试结果"""
    prompt_a: str
    prompt_b: str
    score_a: EvaluationScore
    score_b: EvaluationScore
    iterations: int
    improvement_pct: float
    std_a: float
    std_b: float
    winner: str
    is_significant: bool
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "prompt_a_preview": self.prompt_a[:100] + "...",
            "prompt_b_preview": self.prompt_b[:100] + "...",
            "score_a": {
                "overall": round(self.score_a.overall, 3),
                "accuracy": round(self.score_a.accuracy, 3),
                "completeness": round(self.score_a.completeness, 3),
                "consistency": round(self.score_a.consistency, 3),
                "efficiency": round(self.score_a.efficiency, 3),
                "format": round(self.score_a.format_score, 3)
            },
            "score_b": {
                "overall": round(self.score_b.overall, 3),
                "accuracy": round(self.score_b.accuracy, 3),
                "completeness": round(self.score_b.completeness, 3),
                "consistency": round(self.score_b.consistency, 3),
                "efficiency": round(self.score_b.efficiency, 3),
                "format": round(self.score_b.format_score, 3)
            },
            "iterations": self.iterations,
            "improvement_pct": round(self.improvement_pct, 2),
            "std_a": round(self.std_a, 3),
            "std_b": round(self.std_b, 3),
            "winner": self.winner,
            "is_significant": self.is_significant
        }


class RalphLoopLite:
    """
    Ralph Loop Lite 主类
    
    轻量级 Prompt 自优化引擎，整合所有组件
    """
    
    DEFAULT_CONFIG = {
        "max_iterations": 5,
        "min_improvement": 0.05,
        "confidence_threshold": 0.6,
        "ab_test_samples": 5,
        "enable_ab_test": True
    }
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化 Ralph Loop Lite
        
        Args:
            config: 配置字典，可覆盖默认配置
        """
        self.config = {**self.DEFAULT_CONFIG, **(config or {})}
        self.reflection_generator = ReflectionGenerator()
        self.optimizer = PromptOptimizer()
        self.evaluator = EffectivenessEvaluator(
            sample_size=self.config["ab_test_samples"]
        )
        self.history: List[OptimizationResult] = []
    
    def optimize(self, prompt: str, result: ExecutionResult,
                 execution_func: Optional[Callable[[str], ExecutionResult]] = None) -> OptimizationResult:
        """
        优化 Prompt
        
        Args:
            prompt: 原始 prompt
            result: 执行结果
            execution_func: 可选的执行函数，用于 A/B 测试
            
        Returns:
            OptimizationResult: 优化结果
        """
        # 1. 生成反思
        reflection = self.reflection_generator.analyze(prompt, result)
        
        # 如果没有发现问题，直接返回
        if not reflection.issues:
            return OptimizationResult(
                original_prompt=prompt,
                optimized_prompt=prompt,
                reflection=reflection,
                evaluation=None,
                status=OptimizationStatus.NO_IMPROVEMENT,
                iterations=0,
                improvement_score=0.0
            )
        
        # 2. 应用优化
        optimized_prompt = self.optimizer.optimize(prompt, reflection)
        
        # 3. A/B 测试（如果提供了执行函数）
        evaluation = None
        if execution_func and self.config["enable_ab_test"]:
            evaluation = self.evaluator.ab_test(
                prompt, optimized_prompt, execution_func,
                iterations=self.config["ab_test_samples"]
            )
            improvement = evaluation.improvement_pct / 100
        else:
            improvement = 0.1  # 假设有改善
        
        # 4. 确定状态
        if evaluation and evaluation.improvement_pct < self.config["min_improvement"] * 100:
            status = OptimizationStatus.NO_IMPROVEMENT
        else:
            status = OptimizationStatus.SUCCESS
        
        result_obj = OptimizationResult(
            original_prompt=prompt,
            optimized_prompt=optimized_prompt,
            reflection=reflection,
            evaluation=evaluation,
            status=status,
            iterations=1,
            improvement_score=improvement
        )
        
        self.history.append(result_obj)
        return result_obj
    
    def iterative_optimize(self, prompt: str, 
                          execution_func: Callable[[str], ExecutionResult]) -> OptimizationResult:
        """
        迭代优化 Prompt，直到收敛或达到最大迭代次数
        
        Args:
            prompt: 初始 prompt
            execution_func: 执行函数
            
        Returns:
            OptimizationResult: 最终优化结果
        """
        current_prompt = prompt
        best_prompt = prompt
        best_score = 0.0
        
        for iteration in range(self.config["max_iterations"]):
            # 执行获取结果
            result = execution_func(current_prompt)
            
            # 优化
            opt_result = self.optimize(current_prompt, result, execution_func)
            
            # 更新最佳结果
            if opt_result.evaluation and opt_result.evaluation.score_b.overall > best_score:
                best_score = opt_result.evaluation.score_b.overall
                best_prompt = opt_result.optimized_prompt
            
            # 检查是否收敛
            if opt_result.status == OptimizationStatus.NO_IMPROVEMENT:
                break
            
            # 准备下一次迭代
            current_prompt = opt_result.optimized_prompt
        
        # 返回最终优化结果
        final_result = execution_func(best_prompt)
        return OptimizationResult(
            original_prompt=prompt,
            optimized_prompt=best_prompt,
            reflection=ReflectionResult([], [], 1.0),
            evaluation=self.evaluator.evaluate(best_prompt, execution_func),
            status=OptimizationStatus.SUCCESS,
            iterations=len(self.history),
            improvement_score=best_score
        )
    
    def get_stats(self) -> Dict[str, Any]:
        """获取优化统计信息"""
        if not self.history:
            return {"total_optimizations": 0}
        
        successful = sum(1 for r in self.history if r.status == OptimizationStatus.SUCCESS)
        
        return {
            "total_optimizations": len(self.history),
            "successful": successful,
            "success_rate": successful / len(self.history),
            "avg_improvement": sum(r.improvement_score for r in self.history) / len(self.history),
            "avg_iterations": sum(r.iterations for r in self.history) / len(self.history)
        }


# ===== 示例和测试 =====

def mock_execution_func(prompt: str) -> ExecutionResult:
    """
    模拟执行函数，用于演示和测试
    根据 prompt 质量返回不同结果
    """
    prompt_id = hashlib.md5(prompt.encode()).hexdigest()[:8]
    
    # 模拟质量评分
    quality_score = 0.5
    
    # 检查优化特征
    if "format" in prompt.lower():
        quality_score += 0.2
    if "example" in prompt.lower():
        quality_score += 0.15
    if "structure" in prompt.lower() or "```" in prompt:
        quality_score += 0.1
    if len(prompt.split()) < 20:
        quality_score -= 0.1  # 太简短
    
    # 模拟延迟（更好的 prompt 执行更快）
    latency = max(100, 2000 - int(quality_score * 1500) + random.randint(-200, 200))
    
    # 模拟输出质量
    if quality_score > 0.7:
        output = """[ANALYSIS]
This is a well-structured analysis based on the prompt.

[OUTPUT]
Final result with proper formatting and completeness."""
        status = "success"
    elif quality_score > 0.5:
        output = "Adequate response but could be more structured."
        status = "partial"
    else:
        output = "Error: Unable to process request clearly."
        status = "failure"
    
    return ExecutionResult(
        prompt_id=prompt_id,
        output=output,
        latency_ms=latency,
        status=status,
        metadata={"quality_score": quality_score}
    )


def demo():
    """演示 Ralph Loop Lite 的使用"""
    print("=" * 60)
    print("Ralph Loop Lite - 轻量级 Prompt 自优化引擎")
    print("=" * 60)
    
    # 创建一个质量较差的 prompt
    bad_prompt = "Do something with data and give me results."
    
    print(f"\n📋 原始 Prompt:")
    print(f"   {bad_prompt}")
    
    # 初始化引擎
    ralph = RalphLoopLite(config={"ab_test_samples": 3})
    
    # 执行获取初始结果
    initial_result = mock_execution_func(bad_prompt)
    print(f"\n🔍 初始执行结果:")
    print(f"   状态: {initial_result.status}")
    print(f"   输出: {initial_result.output[:60]}...")
    print(f"   延迟: {initial_result.latency_ms}ms")
    
    # 执行优化
    print(f"\n⚙️  开始优化...")
    opt_result = ralph.optimize(bad_prompt, initial_result, mock_execution_func)
    
    print(f"\n📊 优化结果:")
    print(f"   状态: {opt_result.status.value}")
    print(f"   迭代次数: {opt_result.iterations}")
    print(f"   改善分数: {opt_result.improvement_score:.2%}")
    
    print(f"\n🔍 发现的问题 ({len(opt_result.reflection.issues)} 个):")
    for issue in opt_result.reflection.issues[:3]:
        print(f"   • [{issue.severity.value}] {issue.suggestion}")
    
    print(f"\n📝 优化后的 Prompt:")
    print(f"   {opt_result.optimized_prompt[:150]}...")
    
    if opt_result.evaluation:
        print(f"\n📈 A/B 测试结果:")
        print(f"   原始评分: {opt_result.evaluation.score_a.overall:.3f}")
        print(f"   优化评分: {opt_result.evaluation.score_b.overall:.3f}")
        print(f"   改善幅度: {opt_result.evaluation.improvement_pct:.1f}%")
        print(f"   获胜方: {opt_result.evaluation.winner}")
        print(f"   统计显著: {'是' if opt_result.evaluation.is_significant else '否'}")
    
    # 测试迭代优化
    print("\n" + "=" * 60)
    print("迭代优化演示")
    print("=" * 60)
    
    simple_prompt = "Explain AI"
    print(f"\n📋 简单 Prompt: {simple_prompt}")
    
    ralph2 = RalphLoopLite(config={"max_iterations": 3, "ab_test_samples": 2})
    final_result = ralph2.iterative_optimize(simple_prompt, mock_execution_func)
    
    print(f"\n✨ 最终优化结果:")
    print(f"   总迭代次数: {final_result.iterations}")
    print(f"   最终评分: {final_result.improvement_score:.3f}")
    print(f"   最终 Prompt 预览: {final_result.optimized_prompt[:100]}...")
    
    # 统计信息
    print(f"\n📊 统计信息:")
    stats = ralph2.get_stats()
    for key, value in stats.items():
        print(f"   {key}: {value}")
    
    print("\n" + "=" * 60)
    print("演示完成！")
    print("=" * 60)


if __name__ == "__main__":
    demo()
