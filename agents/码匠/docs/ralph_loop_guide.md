# Ralph Loop Lite 使用指南

> 轻量级 Prompt 自优化引擎 - 快速上手指南
> 版本: 1.0.0 | 更新日期: 2026-03-13

---

## 📖 目录

1. [快速开始](#快速开始)
2. [核心概念](#核心概念)
3. [基础用法](#基础用法)
4. [高级功能](#高级功能)
5. [API 参考](#api-参考)
6. [最佳实践](#最佳实践)
7. [故障排除](#故障排除)

---

## 🚀 快速开始

### 安装

```bash
# 克隆仓库
git clone https://github.com/your-org/ralph-loop-lite.git
cd ralph-loop-lite

# Ralph Loop Lite 是纯 Python 实现，无需额外依赖
# Python 3.10+ 即可运行
```

### 第一个示例

```python
from ralph_loop_lite import RalphLoopLite, ExecutionResult

# 初始化引擎
ralph = RalphLoopLite()

# 你的原始 Prompt
prompt = "Do something with data"

# 模拟执行结果
result = ExecutionResult(
    prompt_id="test_001",
    output="Error: unclear instruction",
    latency_ms=1500,
    status="failure"
)

# 执行优化
opt_result = ralph.optimize(prompt, result)

# 查看结果
print(f"优化后 Prompt:\n{opt_result.optimized_prompt}")
print(f"改善幅度: {opt_result.improvement_score:.1%}")
```

**输出示例**:
```
优化后 Prompt:
Task: Do something with data

Instructions: Break down the above task into clear, actionable steps.

Please provide your response in the following structured format:
...

改善幅度: 42.3%
```

---

## 🧠 核心概念

### Ralph Loop 循环

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Prompt    │────▶│  Execution  │────▶│  Reflection │
│   (输入)     │     │   (执行)     │     │  (反思)      │
└─────────────┘     └─────────────┘     └──────┬──────┘
       ▲                                        │
       │         ┌─────────────┐               │
       └─────────│ Optimization│◀──────────────┘
                 │   (优化)     │
                 └─────────────┘
```

### 核心组件

| 组件 | 职责 | 类名 |
|------|------|------|
| 反思生成器 | 分析执行结果，识别问题 | `ReflectionGenerator` |
| 优化器 | 基于反思优化 Prompt | `PromptOptimizer` |
| 评估器 | A/B 测试和效果评估 | `EffectivenessEvaluator` |
| 模式库 | 存储复用优化模式 | `PatternLibrary` |

---

## 💻 基础用法

### 1. 单次优化

```python
from ralph_loop_lite import RalphLoopLite, ExecutionResult

ralph = RalphLoopLite()

# 准备数据
prompt = "Explain AI"
result = ExecutionResult(
    prompt_id="p001",
    output="AI is artificial intelligence...",
    latency_ms=800,
    status="success"
)

# 优化
result = ralph.optimize(prompt, result)

# 结果属性
print(result.status)            # 优化状态
print(result.optimized_prompt)  # 优化后的 Prompt
print(result.reflection.issues) # 发现的问题
```

### 2. 带 A/B 测试的优化

```python
# 定义执行函数
def execute_prompt(prompt: str) -> ExecutionResult:
    # 这里接入你的实际 LLM 调用
    # 返回 ExecutionResult
    ...

# 优化时传入执行函数
opt_result = ralph.optimize(prompt, result, execute_prompt)

# 查看 A/B 测试结果
if opt_result.evaluation:
    print(f"原始评分: {opt_result.evaluation.score_a.overall:.2f}")
    print(f"优化评分: {opt_result.evaluation.score_b.overall:.2f}")
    print(f"改善: {opt_result.evaluation.improvement_pct:.1f}%")
```

### 3. 迭代优化

```python
# 自动迭代直到收敛
final_result = ralph.iterative_optimize(
    prompt="Your complex prompt here",
    execution_func=execute_prompt
)

print(f"共迭代 {final_result.iterations} 次")
print(f"最终 Prompt:\n{final_result.optimized_prompt}")
```

---

## 🔧 高级功能

### 使用模式库

```python
from pattern_library import PatternLibrary

# 创建模式库
library = PatternLibrary(storage_path="patterns.json")

# 自动应用最佳模式
optimized = library.apply_best_patterns(
    prompt="Your prompt here",
    max_patterns=2
)

# 查看匹配的模式
matches = library.find_patterns(prompt, limit=3)
for pattern, score in matches:
    print(f"{pattern.name}: {score:.2f}")
```

### 自定义优化模板

```python
from ralph_loop_lite import PromptOptimizer

optimizer = PromptOptimizer()

# 添加自定义模板
optimizer.add_custom_template(
    name="add_context",
    template="""Context: You are an expert in this field.

Task: {original_prompt}

Please provide a professional response."""
)

# 现在可以在优化时使用这个新模板
```

### EvoMap 双轨进化

```python
from evomap_integration import EvoMapIntegration
from pattern_library import PatternLibrary

# 初始化
library = PatternLibrary()
integration = EvoMapIntegration(library)

# 同步全局模式
result = integration.sync(direction="bidirectional")
print(f"上传: {result.uploaded_count}, 下载: {result.downloaded_count}")

# 双轨优化
optimized = integration.dual_track_optimize("Your prompt")
```

### 配置选项

```python
config = {
    "max_iterations": 5,           # 最大迭代次数
    "min_improvement": 0.05,       # 最小改善阈值
    "confidence_threshold": 0.6,   # 置信度阈值
    "ab_test_samples": 5,          # A/B 测试样本数
    "enable_ab_test": True         # 启用 A/B 测试
}

ralph = RalphLoopLite(config=config)
```

---

## 📚 API 参考

### RalphLoopLite

| 方法 | 参数 | 返回值 | 说明 |
|------|------|--------|------|
| `optimize()` | prompt, result, execution_func | OptimizationResult | 单次优化 |
| `iterative_optimize()` | prompt, execution_func | OptimizationResult | 迭代优化 |
| `get_stats()` | - | Dict | 获取统计信息 |

### ReflectionResult

| 属性 | 类型 | 说明 |
|------|------|------|
| `issues` | List[Issue] | 发现的问题列表 |
| `suggestions` | List[str] | 改进建议 |
| `confidence` | float | 分析置信度 |

### EvaluationScore

| 属性 | 权重 | 说明 |
|------|------|------|
| `accuracy` | 0.3 | 准确性 |
| `completeness` | 0.25 | 完整性 |
| `consistency` | 0.2 | 一致性 |
| `efficiency` | 0.15 | 效率 |
| `format_score` | 0.1 | 格式规范 |
| `overall` | - | 综合评分 |

---

## ⭐ 最佳实践

### 1. Prompt 优化流程

```python
def optimize_my_prompt(original_prompt: str) -> str:
    """推荐的优化流程"""
    
    # 1. 初始化
    ralph = RalphLoopLite()
    
    # 2. 获取初始执行结果
    result = execute_prompt(original_prompt)
    
    # 3. 检查是否需要优化
    if result.status == "success":
        # 即使成功也可能有优化空间
        opt_result = ralph.optimize(original_prompt, result)
        if opt_result.improvement_score < 0.1:
            return original_prompt  # 改善不大，保持原样
    else:
        # 失败时强制优化
        opt_result = ralph.optimize(original_prompt, result)
    
    # 4. 返回优化结果
    return opt_result.optimized_prompt
```

### 2. 批量处理

```python
def batch_optimize(prompts: List[str]) -> List[str]:
    """批量优化多个 Prompt"""
    ralph = RalphLoopLite()
    results = []
    
    for prompt in prompts:
        # 模拟执行
        result = mock_execute(prompt)
        
        # 优化
        opt = ralph.optimize(prompt, result)
        results.append(opt.optimized_prompt)
    
    return results
```

### 3. 与真实 LLM 集成

```python
import openai
from ralph_loop_lite import ExecutionResult

def create_execution_func(model="gpt-4"):
    """创建真实的执行函数"""
    
    def execute(prompt: str) -> ExecutionResult:
        start = time.time()
        
        try:
            response = openai.ChatCompletion.create(
                model=model,
                messages=[{"role": "user", "content": prompt}]
            )
            
            output = response.choices[0].message.content
            latency = (time.time() - start) * 1000
            
            return ExecutionResult(
                prompt_id=hash(prompt) % 10000,
                output=output,
                latency_ms=latency,
                status="success"
            )
        except Exception as e:
            return ExecutionResult(
                prompt_id=hash(prompt) % 10000,
                output=str(e),
                latency_ms=(time.time() - start) * 1000,
                status="failure"
            )
    
    return execute

# 使用
execute_func = create_execution_func("gpt-4")
result = ralph.optimize(prompt, initial_result, execute_func)
```

---

## 🔍 故障排除

### 常见问题

**Q: 优化后的 Prompt 反而更差了？**
```python
# 检查改善分数
if result.improvement_score < 0:
    # 使用原始 Prompt
    return result.original_prompt
```

**Q: 处理时间太长？**
```python
# 减少迭代次数和样本数
config = {
    "max_iterations": 3,
    "ab_test_samples": 3
}
ralph = RalphLoopLite(config=config)
```

**Q: 如何保存学习到的模式？**
```python
# 使用持久化存储
library = PatternLibrary(storage_path="my_patterns.json")
# 模式会自动保存和加载
```

### 调试技巧

```python
# 启用详细日志
import logging
logging.basicConfig(level=logging.DEBUG)

# 查看发现的问题
result = ralph.optimize(prompt, exec_result)
for issue in result.reflection.issues:
    print(f"[{issue.severity}] {issue.suggestion}")

# 查看应用的模式
matches = library.find_patterns(prompt)
for pattern, score in matches:
    print(f"Applied: {pattern.name} ({score:.2f})")
```

---

## 📄 示例代码

完整示例代码位于:
```
agents/码匠/agents/prompt/
├── ralph_loop_lite.py      # 核心引擎（含示例）
├── pattern_library.py      # 模式库（含示例）
└── evomap_integration.py   # EvoMap 集成（含示例）
```

运行示例:
```bash
python ralph_loop_lite.py
python pattern_library.py
python evomap_integration.py
```

---

## 🤝 贡献指南

1. **添加新优化模式**: 在 `PatternLibrary._load_builtin_patterns()` 中添加
2. **改进评估算法**: 修改 `EffectivenessEvaluator._calculate_scores()`
3. **报告问题**: 提交 Issue 到 GitHub

---

## 📚 相关资源

- [设计文档](../design/ralph_loop_design.md)
- [A/B 测试报告](../reports/ab_test_report.md)
- [EvoMap 文档](https://evomap.ralph.loop/docs)

---

_⚡ 码匠出品 | 让每一行代码都有价值_
