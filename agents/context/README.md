# 任务上下文包标准 v2.0

## 概述

Task Context Package v2.0 是果仁Agent系统标准化的任务传递格式，支持多种序列化格式，确保Agent间任务传递的一致性。

## 核心特性

- ✅ 标准化任务定义
- ✅ 支持 JSON/YAML/Markdown 三种序列化格式
- ✅ 内置 10+ 标准任务模板
- ✅ 完整的上下文信息传递
- ✅ 资源依赖管理

## 快速开始

```python
from agents.context.task_context_package import create_task, TaskTemplateLibrary

# 方式1: 使用便捷函数创建任务
task = create_task(
    task_type="code_review",
    title="审查PR #123",
    description="审查用户认证模块的代码变更",
    priority="P1",
    target_agent="码匠",
    requirements=["检查安全性", "验证逻辑正确性"],
    input_files=["src/auth.py"]
)

# 方式2: 使用模板创建任务
task = TaskTemplateLibrary.create_from_template(
    task_type=TaskType.CODE_REVIEW,
    title_params={"target": "PR #123"},
    priority=PriorityLevel.P1,
    target_agent="码匠"
)

# 序列化为不同格式
json_str = task.to_json()
yaml_str = task.to_yaml()
markdown_str = task.to_markdown()

# 保存到文件
task.save_to_file("tasks/my_task.json")
task.save_to_file("tasks/my_task.md")
```

## 标准模板列表

| 模板 | 用途 | 字段 |
|------|------|------|
| `code_review` | 代码审查 | target |
| `bug_fix` | Bug修复 | issue_title |
| `feature_dev` | 功能开发 | feature_name |
| `research` | 调研分析 | topic |
| `doc_write` | 文档编写 | doc_title |
| `test_write` | 测试编写 | target_module |
| `refactor` | 代码重构 | target |
| `integration` | 系统集成 | components |
| `optimization` | 性能优化 | target |
| `emergency` | 紧急处理 | issue |

## 数据模型

### TaskContextPackage

```python
@dataclass
class TaskContextPackage:
    task_id: str              # UUID
    version: str              # 版本号
    created_at: datetime      # 创建时间
    task_type: TaskType       # 任务类型
    priority: PriorityLevel   # 优先级
    source: TaskSource        # 来源
    status: str               # 状态
    content: TaskContent      # 内容
    context: ContextInfo      # 上下文
    resources: ResourceInfo   # 资源
    metadata: TaskMetadata    # 元数据
```

### 优先级定义

- **P0**: 立即处理 (紧急故障)
- **P1**: 今天处理 (高优先级)
- **P2**: 本周处理 (正常优先级)
- **P3**: 排期处理 (低优先级)
- **P4**: 低优先级 (可延后)

## 文件位置

- 核心类: `agents/context/task_context_package.py`
- 模板库: `agents/context/templates/`
- 使用指南: `docs/task_context_guide.md`
