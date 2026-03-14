# Task Context Package v2.0 设计文档
## 任务上下文包标准 - ⚡ 码匠

### 架构设计

```
┌─────────────────────────────────────────────────────────────┐
│                 Task Context Package v2.0                   │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              TaskContextPackage (核心类)             │   │
│  ├─────────────────────────────────────────────────────┤   │
│  │  • task_id: UUID                                    │   │
│  │  • task_type: TaskType                              │   │
│  │  • priority: PriorityLevel                          │   │
│  │  • source: TaskSource                               │   │
│  │  • content: TaskContent                             │   │
│  │  • context: ContextInfo                             │   │
│  │  • metadata: Metadata                               │   │
│  └─────────────────────────────────────────────────────┘   │
│                            │                                │
│         ┌──────────────────┼──────────────────┐             │
│         ▼                  ▼                  ▼             │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐     │
│  │ 序列化器    │    │ 模板引擎    │    │ 验证器      │     │
│  │ Serializer  │    │ Templates   │    │ Validator   │     │
│  └─────────────┘    └─────────────┘    └─────────────┘     │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 核心组件

| 组件 | 功能 | 输出格式 |
|------|------|---------|
| **TaskContextPackage** | 上下文包主类 | Python对象 |
| **JSON序列化** | 机器可读格式 | .json |
| **YAML序列化** | 配置友好格式 | .yaml |
| **Markdown序列化** | 人类可读格式 | .md |
| **模板系统** | 标准化任务模板 | 10+模板 |

### 标准模板列表

1. `code_review` - 代码审查任务
2. `bug_fix` - Bug修复任务
3. `feature_dev` - 功能开发任务
4. `research` - 调研分析任务
5. `doc_write` - 文档编写任务
6. `test_write` - 测试编写任务
7. `refactor` - 重构任务
8. `integration` - 集成任务
9. `optimization` - 优化任务
10. `emergency` - 紧急任务

### 字段规范

```python
@dataclass
class TaskContextPackage:
    # 基础信息
    task_id: str              # UUID v4
    version: str              # 版本号
    created_at: datetime      # 创建时间
    
    # 任务定义
    task_type: TaskType       # 任务类型枚举
    priority: PriorityLevel   # 优先级枚举
    
    # 内容
    title: str                # 任务标题
    description: str          # 任务描述
    requirements: List[str]   # 具体要求
    acceptance_criteria: List[str]  # 验收标准
    
    # 上下文
    source_agent: str         # 来源Agent
    target_agent: str         # 目标Agent
    related_tasks: List[str]  # 关联任务ID
    
    # 资源
    input_files: List[str]    # 输入文件
    output_files: List[str]   # 预期输出
    references: List[str]     # 参考资料
    
    # 元数据
    estimated_time: int       # 预估时间(分钟)
    tags: List[str]          # 标签
    notes: str               # 备注
```

### 序列化格式示例

**JSON格式 (机器交互):**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "version": "2.0",
  "task_type": "code_review",
  "priority": "P1",
  "title": "代码审查: PR #123",
  "target_agent": "码匠",
  "content": {...}
}
```

**Markdown格式 (人类可读):**
```markdown
# Task: 代码审查: PR #123
**ID**: 550e8400-e29b-41d4-a716-446655440000  
**类型**: code_review  
**优先级**: P1  
**负责人**: 码匠  

## 任务描述
...
```
