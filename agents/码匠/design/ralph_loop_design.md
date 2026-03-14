# Ralph Loop Lite 设计文档

> 轻量级 Prompt 自优化引擎设计
> 版本: 1.0.0 | 日期: 2026-03-13

---

## 1. 系统概述

### 1.1 设计目标
Ralph Loop Lite 是一个**轻量级、自包含的 Prompt 优化引擎**，不依赖外部 LLM，通过规则驱动和模板匹配实现 Prompt 的持续进化。

### 1.2 核心原则
- **轻量级**: 纯 Python 实现，无外部 LLM 依赖
- **可观测**: 所有优化步骤可追溯、可审计
- **可扩展**: 模块化设计，易于添加新优化策略
- **双轨进化**: 结合本地模式库和 EvoMap 全局知识

---

## 2. 架构设计

### 2.1 核心组件

```
┌─────────────────────────────────────────────────────────────┐
│                    Ralph Loop Lite                          │
├─────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │  Reflection  │──▶│  Optimizer   │──▶│  Evaluator   │      │
│  │  Generator   │  │              │  │              │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
│         │                   │                   │          │
│         ▼                   ▼                   ▼          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │   Pattern    │  │   EvoMap     │  │   A/B Test   │      │
│  │   Library    │◀─▶│ Integration │  │   Engine     │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 数据流

```
输入 Prompt + 执行结果
        │
        ▼
┌───────────────┐
│  1. Reflection │ 分析结果，识别问题
│    Generator   │
└───────┬───────┘
        │ 改进建议
        ▼
┌───────────────┐
│  2. Optimizer  │ 应用优化策略
│               │
└───────┬───────┘
        │ 优化后的 Prompt
        ▼
┌───────────────┐
│  3. Evaluator  │ A/B 对比测试
│               │
└───────┬───────┘
        │ 评分结果
        ▼
┌───────────────┐
│  4. Pattern    │ 存储有效模式
│    Library     │
└───────────────┘
```

---

## 3. 组件详细设计

### 3.1 Reflection Generator

**职责**: 分析 Prompt 执行结果，生成结构化的改进建议

**输入**:
- `prompt`: 原始 Prompt 文本
- `result`: 执行结果（包含输出、耗时、状态等）
- `context`: 可选的上下文信息

**输出**:
```python
{
    "issues": ["issue1", "issue2"],  # 识别的问题
    "suggestions": ["s1", "s2"],     # 改进建议
    "confidence": 0.85,               # 置信度
    "metadata": {...}
}
```

**核心策略**:
1. **关键词匹配**: 识别常见失败模式
2. **规则引擎**: 基于预定义规则检测问题
3. **启发式分析**: 基于经验规则给出建议

### 3.2 Prompt Optimizer

**职责**: 基于反思结果优化 Prompt

**优化策略**:

| 策略 | 描述 | 触发条件 |
|------|------|----------|
| `clarify` | 增加清晰度 | 输出模糊/不明确 |
| `add_examples` | 添加示例 | Few-shot 不足 |
| `structure` | 结构化格式 | 输出格式混乱 |
| `constraint` | 增加约束 | 输出不符合要求 |
| `simplify` | 简化指令 | 指令过于复杂 |

**模板系统**:
- 每种策略对应一组优化模板
- 支持模板变量替换
- 可扩展自定义模板

### 3.3 Effectiveness Evaluator

**职责**: 评估优化效果，A/B 对比测试

**评分维度**:

| 维度 | 权重 | 说明 |
|------|------|------|
| 准确性 | 0.3 | 输出正确性 |
| 完整性 | 0.25 | 信息完整度 |
| 一致性 | 0.2 | 多次执行稳定性 |
| 效率 | 0.15 | 响应时间 |
| 格式 | 0.1 | 格式规范性 |

**A/B 测试**:
- 同时运行原始和优化版本
- 统计显著性检验
- 记录置信区间

### 3.4 Pattern Library

**职责**: 存储和复用成功的优化模式

**模式结构**:
```python
{
    "id": "uuid",
    "name": "模式名称",
    "category": "optimization|structure|constraint",
    "trigger": {"keywords": [...], "patterns": [...]},
    "transformation": {"before": "...", "after": "..."},
    "success_rate": 0.92,
    "usage_count": 150,
    "created_at": "timestamp"
}
```

**检索机制**:
- 基于关键词匹配
- 基于相似度计算
- 基于成功率排序

### 3.5 EvoMap Integration

**职责**: 对接 EvoMap 全局进化网络

**功能**:
1. **上传本地模式**: 将验证成功的模式同步到全局
2. **下载全局模式**: 获取其他实例的最佳实践
3. **冲突解决**: 处理本地与全局模式的冲突
4. **版本管理**: 跟踪模式版本

---

## 4. 数据模型

### 4.1 PromptRecord
```python
@dataclass
class PromptRecord:
    id: str
    content: str
    version: int
    created_at: datetime
    metadata: Dict[str, Any]
```

### 4.2 ExecutionResult
```python
@dataclass
class ExecutionResult:
    prompt_id: str
    output: str
    latency_ms: float
    status: str  # success|partial|failure
    metadata: Dict[str, Any]
```

### 4.3 OptimizationCycle
```python
@dataclass
class OptimizationCycle:
    id: str
    prompt_id: str
    iteration: int
    reflection: ReflectionResult
    optimized_prompt: str
    evaluation: EvaluationResult
    timestamp: datetime
```

---

## 5. API 设计

### 5.1 核心接口

```python
class RalphLoopLite:
    def __init__(self, config: Optional[Dict] = None)
    def optimize(self, prompt: str, result: ExecutionResult) -> OptimizationResult
    def evaluate(self, prompt_a: str, prompt_b: str, test_cases: List[TestCase]) -> ABTestResult
    def get_patterns(self, category: Optional[str] = None) -> List[Pattern]
    def sync_with_evomap(self, direction: str = "bidirectional") -> SyncResult
```

### 5.2 配置选项

```python
DEFAULT_CONFIG = {
    "max_iterations": 5,
    "min_improvement": 0.1,
    "confidence_threshold": 0.7,
    "ab_test_samples": 10,
    "pattern_match_threshold": 0.8,
    "evomap_enabled": True,
    "evomap_endpoint": "https://evomap.ralph.loop/api/v1"
}
```

---

## 6. 优化策略详解

### 6.1 规则库

**清晰度规则**:
```python
CLARITY_RULES = [
    {
        "id": "vague_instruction",
        "pattern": r"\b( something | somehow | etc\. )\b",
        "severity": "medium",
        "suggestion": "Replace vague terms with specific descriptions"
    },
    ...
]
```

**结构化规则**:
```python
STRUCTURE_RULES = [
    {
        "id": "missing_format",
        "check": lambda p: "format" not in p.lower(),
        "severity": "high",
        "suggestion": "Add explicit output format requirements"
    },
    ...
]
```

### 6.2 优化模板

```python
TEMPLATES = {
    "add_examples": """
Here are some examples of expected output:

Example 1:
Input: {example_input_1}
Output: {example_output_1}

Example 2:
Input: {example_input_2}
Output: {example_output_2}

Now process the following:
{original_prompt}
""",
    "structure_output": """
Please provide your response in the following format:

```
{format_template}
```

{original_prompt}
"""
}
```

---

## 7. 双轨进化机制

### 7.1 本地进化
- 基于 A/B 测试结果迭代
- 模式库持续积累
- 针对特定场景优化

### 7.2 全局进化
- 通过 EvoMap 共享模式
- 跨实例学习最佳实践
- 社区驱动的模式验证

### 7.3 融合策略
```
新 Prompt ──▶ 本地模式匹配 ──▶ 本地优化 ──▶ 验证 ──▶ 成功?
                │                                      │
                ▼                                      │
         EvoMap 查询 ◀─────────────────────────────────┘
                │
                ▼
         全局模式应用 ──▶ 融合优化 ──▶ 验证 ──▶ 上传 EvoMap
```

---

## 8. 实现路线图

### Phase 1: 核心引擎 (✓ 已完成)
- [x] Reflection Generator
- [x] Prompt Optimizer
- [x] Effectiveness Evaluator

### Phase 2: 模式系统 (当前)
- [ ] Pattern Library 完整实现
- [ ] EvoMap Integration
- [ ] A/B 测试报告

### Phase 3: 增强功能
- [ ] 更多优化策略
- [ ] 可视化界面
- [ ] 性能监控

---

## 9. 测试策略

### 9.1 单元测试
- 每个组件独立测试
- Mock 外部依赖
- 边界条件覆盖

### 9.2 集成测试
- 完整优化流程测试
- A/B 测试验证
- EvoMap 同步测试

### 9.3 基准测试
- 优化前后对比
- 性能开销测量
- 收敛速度统计

---

## 10. 附录

### 10.1 术语表
- **Ralph Loop**: Prompt 自优化循环
- **EvoMap**: 全局进化地图
- **Pattern**: 可复用的优化模式
- **Cycle**: 一次完整的优化迭代

### 10.2 参考资源
- Prompt Engineering Guide
- A/B Testing Best Practices
- Evolutionary Algorithms

---

_设计文档 v1.0 | ⚡ 码匠出品_
