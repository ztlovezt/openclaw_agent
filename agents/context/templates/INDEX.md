# 模板索引

## 标准模板列表

| 模板文件 | 任务类型 | 优先级 | 预估时间 |
|---------|---------|--------|---------|
| `code_review.json` | 代码审查 | P2 | 30分钟 |
| `bug_fix.json` | Bug修复 | P1 | 60分钟 |
| `feature_dev.json` | 功能开发 | P2 | 240分钟 |
| `research.json` | 调研分析 | P2 | 120分钟 |
| `doc_write.json` | 文档编写 | P3 | 90分钟 |
| `test_write.json` | 测试编写 | P2 | 120分钟 |
| `refactor.json` | 代码重构 | P2 | 180分钟 |
| `integration.json` | 系统集成 | P1 | 180分钟 |
| `optimization.json` | 性能优化 | P2 | 150分钟 |
| `emergency.json` | 紧急处理 | P0 | 60分钟 |

## 使用示例

```python
from agents.context.task_context_package import TaskTemplateLibrary

# 列出所有模板
templates = TaskTemplateLibrary.list_templates()

# 获取特定模板
template = TaskTemplateLibrary.get_template(TaskType.CODE_REVIEW)

# 从模板创建任务
task = TaskTemplateLibrary.create_from_template(
    task_type=TaskType.CODE_REVIEW,
    title_params={"target": "PR #123"}
)
```
