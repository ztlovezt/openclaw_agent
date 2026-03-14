# 主动式任务发现系统架构设计 v2.0

## 1. 系统概述

主动式任务发现系统(Intelligent Task Discovery System v2.0)实现从"被动响应"到"主动发现"的进化，通过多源事件监听、AI智能分析和智能调度，实现AI伴侣的主动能力。

## 2. 三层架构设计

```
┌─────────────────────────────────────────────────────────────────┐
│                        调度层 (Scheduling Layer)                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │ 智能任务调度器  │  │  负载均衡器   │  │  冲突检测器   │           │
│  │ TaskScheduler │  │LoadBalancer  │  │ConflictDetector│          │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘           │
│         │                  │                  │                  │
│         └──────────────────┼──────────────────┘                  │
│                            ▼                                     │
│                  ┌──────────────────┐                           │
│                  │   智能路由 v2.0    │                           │
│                  │  IntelligentRouter │                           │
│                  └──────────────────┘                           │
└─────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────┐
│                        分析层 (Analysis Layer)                    │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │  任务分析器    │  │ 智能优先级算法 │  │  上下文关联    │           │
│  │ TaskAnalyzer  │  │Prioritizer   │  │ContextAnalyzer│           │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘           │
│         │                  │                  │                  │
│         └──────────────────┼──────────────────┘                  │
│                            ▼                                     │
│                  ┌──────────────────┐                           │
│                  │   AI推理引擎      │                           │
│                  │ AIInferenceEngine │                           │
│                  └──────────────────┘                           │
└─────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────┐
│                        发现层 (Discovery Layer)                   │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │
│  │文件系统监听 │ │飞书事件监听│ │ Git监听器 │ │定时扫描器 │ │主发现器 │ │
│  │ File     │ │ Feishu   │ │   Git    │ │ Scheduled│ │Main    │ │
│  │Discoverer│ │Discoverer│ │Discoverer│ │Discoverer│ │Discover│ │
│  └────┬─────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘ └───┬────┘ │
│       └─────────────┴─────────────┴─────────────┴──────────┘      │
│                                    │                             │
│                           ┌────────▼────────┐                    │
│                           │  统一事件总线    │                    │
│                           │  Event Bus      │                    │
│                           └─────────────────┘                    │
└─────────────────────────────────────────────────────────────────┘
```

## 3. 组件交互设计

### 3.1 事件流向

```
事件源 → 发现器 → 事件总线 → 分析器 → 调度器 → 执行器
  │         │         │          │         │        │
  │         │         │          │         │        └─ SubAgent
  │         │         │          │         └─ Task Queue
  │         │         │          └─ Priority Score
  │         │         └─ Normalized Event
  │         └─ Raw Event
  └─ File/Git/Feishu/Schedule
```

### 3.2 核心交互流程

1. **发现阶段**：各发现器监听不同数据源，捕获原始事件
2. **归一化阶段**：事件总线将不同源的事件统一格式
3. **分析阶段**：AI引擎分析事件意图，任务分析器识别类型和复杂度
4. **优先级阶段**：5维算法计算任务优先级
5. **调度阶段**：智能调度器根据优先级、资源、依赖进行调度
6. **路由阶段**：智能路由v2.0选择最合适的执行者

## 4. 数据流设计

### 4.1 任务生命周期数据流

```
┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐
│DISCOVERED│ → │ANALYZED │ → │PRIORITIZED│ → │SCHEDULED│ → │EXECUTING│
│  已发现   │    │  已分析  │    │  已优先级  │    │  已调度   │    │  执行中   │
└─────────┘    └─────────┘    └─────────┘    └─────────┘    └─────────┘
     │              │              │              │              │
     ▼              ▼              ▼              ▼              ▼
┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐
│ raw_data│    │task_type│    │priority │    │queue_pos│    │executor │
│ source  │    │complexity│   │score    │    │resources│    │progress │
│timestamp│    │skills    │    │deadline │    │dependencies         │
└─────────┘    └─────────┘    └─────────┘    └─────────┘    └─────────┘
                                                                │
                                                                ▼
                                                         ┌─────────┐
                                                         │COMPLETED│
                                                         │  已完成  │
                                                         └─────────┘
```

### 4.2 事件数据结构

```python
# 原始事件 (Raw Event)
{
    "event_id": "uuid",
    "source": "filesystem|feishu|git|schedule|ai",
    "event_type": "file_created|mention|commit|cron|inference",
    "timestamp": "ISO8601",
    "payload": {...},
    "raw_metadata": {...}
}

# 归一化事件 (Normalized Event)
{
    "event_id": "uuid",
    "source": "...",
    "category": "code|doc|communication|system",
    "priority_hint": "low|medium|high|urgent",
    "context": {...},
    "tasks": [{...}]
}

# 任务对象 (Task)
{
    "task_id": "uuid",
    "title": "...",
    "type": "coding|review|research|writing|analysis",
    "priority": 0-100,
    "status": "...",
    "estimated_duration": "...",
    "required_skills": [...],
    "dependencies": [...],
    "context": {...}
}
```

## 5. 关键技术决策

### 5.1 发现层技术选型

| 组件 | 技术选择 | 理由 |
|------|---------|------|
| 文件系统监听 | watchdog (Python) | 跨平台、稳定、支持递归监听 |
| 飞书事件 | Webhook + 长轮询 | 实时性好，支持多种事件类型 |
| Git监听 | git-python + 文件监听 | 本地Git操作 + 远程Webhook |
| 定时任务 | APScheduler | 支持cron表达式、动态管理 |

### 5.2 分析层算法

**优先级计算公式**：
```
Priority = Emergency×0.30 + Importance×0.25 + Effort×0.20 + Deadline×0.15 + Context×0.10

Where:
- Emergency (紧急度): 基于事件源和关键词 (0-100)
- Importance (重要度): 基于历史数据和任务类型 (0-100)
- Effort (工作量): 反比关系，工作量越大优先级越低 (100-effort)
- Deadline (截止期): 基于时间紧迫程度 (0-100)
- Context (上下文): 基于当前工作流关联度 (0-100)
```

### 5.3 调度策略

- **队列类型**: 优先级队列 + 时间轮
- **并发控制**: 基于SubAgent容量动态调整
- **冲突解决**: 时间冲突检测 + 资源竞争避免
- **负载均衡**: 轮询/权重/最少连接三种策略

## 6. 扩展性设计

### 6.1 新增发现源

通过实现 `BaseDiscoverer` 接口即可添加新的发现源：

```python
class BaseDiscoverer(ABC):
    @abstractmethod
    async def start(self): pass
    
    @abstractmethod
    async def stop(self): pass
    
    @abstractmethod
    def on_event(self, callback): pass
```

### 6.2 插件化分析器

分析器支持插件式扩展，可按任务类型注册：

```python
@analyzer_registry.register("coding")
class CodingAnalyzer(TaskAnalyzer):
    def analyze(self, event) -> AnalysisResult:
        ...
```

## 7. 部署架构

```
┌─────────────────────────────────────────┐
│            OpenClaw Host                │
│  ┌─────────────────────────────────┐   │
│  │      Discovery Service          │   │
│  │  ┌─────────┐    ┌─────────┐    │   │
│  │  │ Watchdog│    │Scheduler│    │   │
│  │  │ Listener│    │  Cron   │    │   │
│  │  └────┬────┘    └────┬────┘    │   │
│  │       └────────┬──────┘        │   │
│  │                ▼               │   │
│  │         ┌──────────┐           │   │
│  │         │Event Bus │           │   │
│  │         └────┬─────┘           │   │
│  │              ▼                 │   │
│  │  ┌─────────────────────────┐   │   │
│  │  │   Analysis Pipeline     │   │   │
│  │  └─────────────────────────┘   │   │
│  └─────────────────────────────────┘   │
│                   │                    │
│                   ▼                    │
│  ┌─────────────────────────────────┐   │
│  │       Router & Scheduler        │   │
│  └─────────────────────────────────┘   │
└─────────────────────────────────────────┘
                   │
    ┌──────────────┼──────────────┐
    ▼              ▼              ▼
┌───────┐    ┌───────┐    ┌───────┐
│  码匠  │    │  蛛网  │    │  灵感  │
│ (代码) │    │ (信息) │    │ (产品) │
└───────┘    └───────┘    └───────┘
```

---

## 8. 实际应用案例：GitHub PR代码审查系统

> **案例背景**：2026-03-14 实施的 GitHub PR/MR 自动化代码审查系统，是主动式任务发现系统在实际场景中的典型应用。

### 8.1 架构映射关系

```
┌─────────────────────────────────────────────────────────────────┐
│                        GitHub PR审查系统映射                      │
├─────────────────────────────────────────────────────────────────┤
│  调度层 (Scheduling Layer)                                       │
│  └─ 智能路由 v2.0 → 代码审查任务路由到 ⚡ 码匠                    │
├─────────────────────────────────────────────────────────────────┤
│  分析层 (Analysis Layer)                                         │
│  ├─ AI推理引擎 → PR代码AI分析 (安全/质量/性能)                    │
│  ├─ 任务分析器 → 识别"code_review"类型任务                        │
│  └─ 优先级算法 → 基于PR关键词/规模计算优先级 (Critical/High)       │
├─────────────────────────────────────────────────────────────────┤
│  发现层 (Discovery Layer)                                        │
│  └─ Git监听器扩展 → 本地Git + GitHub Webhook双模                  │
│      ├─ LocalGitAdapter: 本地commit监听                          │
│      └─ GitHubAdapter: 接收GitHub Webhook (PR opened/sync等)      │
└─────────────────────────────────────────────────────────────────┘
```

### 8.2 事件流向实例

```
GitHub PR opened (开发者提交PR)
    ↓
GitDiscoverer.GitHubAdapter (Webhook接收)
    ↓
原始事件: {source: "git", event_type: "pr_opened", payload: {...}}
    ↓
Event Bus (归一化)
    ↓
归一化事件: {category: "code", priority_hint: "high", tasks: [{type: "code_review"}]}
    ↓
TaskAnalyzer (任务分析)
    ↓
任务对象: {type: "review", priority: 85, required_skills: ["code_review", "security"]}
    ↓
Prioritizer (优先级计算)
    ↓
调度队列 (按优先级排序)
    ↓
IntelligentRouter (智能路由)
    ↓
⚡ 码匠执行代码审查
    ├─ AI分析安全漏洞
    ├─ 代码质量扫描
    └─ 生成审查报告
```

### 8.3 事件数据结构扩展

**GitHub PR特有字段**:
```python
# 原始事件扩展
Raw Event:
  source: "git"
  event_type: "pr_opened" | "pr_synchronize" | "pr_review_requested"
  payload:
    pr_number: int
    pr_title: str
    author: str
    branch_from: str
    branch_to: str
    changed_files: int
    additions: int
    deletions: int
    needs_review: bool
    task_type: "code_review"

# 归一化事件扩展
Normalized Event:
  category: "code"
  priority_hint: "critical" | "high" | "medium" | "low"
  context:
    project: str
    author: str
    review_required: bool
    risk_level: str  # security/performance/compatibility
  tasks:
    - type: "code_review"
      target: "PR #123"
      estimated_duration: "10-30min"

# 任务对象扩展
Task:
  type: "review"
  required_skills: ["code_review", "security", "python"]
  context:
    pr_number: int
    pr_url: str
    changed_files: list
    risk_level: str
```

### 8.4 对发现层的扩展影响

**GitDiscoverer增强**:
```python
class GitDiscoverer:
    def __init__(self):
        self.local_adapter = LocalGitAdapter()      # 原有: 本地Git监听
        self.github_adapter = GitHubAdapter()       # 新增: GitHub Webhook
    
    async def start(self):
        # 本地Git监听
        await self.local_adapter.start()
        # GitHub Webhook接收
        await self.github_adapter.start()

class GitHubAdapter:
    """GitHub Webhook适配器"""
    components:
        - WebhookReceiver: Flask接收服务
        - EventParser: 解析PR/Issue/Review事件
        - APIClient: PyGithub API调用
```

### 8.5 对分析层的增强

**优先级算法调整 (PR场景)**:
```
Priority = Emergency×0.30 + Importance×0.25 + Effort×0.20 + Deadline×0.15 + Context×0.10

PR特定计算:
- Emergency (紧急度):
  - 关键词: "fix", "bug", "hotfix", "security" → +30分
  - PR标签: "urgent", "critical" → +25分

- Importance (重要度):
  - 修改核心文件 (auth.py, config.py) → +20分
  - 涉及安全相关代码 → +25分
  - 大规模变更 (>500行) → +15分

- Effort (工作量):
  - changed_files < 5 → 高优先级
  - changed_files 5-20 → 中优先级
  - changed_files > 20 → 低优先级 (建议拆分)
```

### 8.6 多Agent协作模式

```
奇妙果仁 (主Agent - 项目总监)
    ↓ 任务识别与分解
GitHub PR创建
    ↓
    ├─ 代码审查 (核心) ─────→ ⚡ 码匠
    │                          ├─ AI安全分析
    │                          ├─ 代码质量扫描
    │                          └─ 生成审查报告
    │
    ├─ API影响分析 (如有接口变更) → 💡 灵感
    │                          └─ 产品兼容性评估
    │
    ├─ 参考资料搜索 (如新功能) ─→ 🕸️ 蛛网
    │                          └─ 行业最佳实践
    │
    └─ 任务汇总 ─────────────→ 奇妙果仁
                               └─ 生成综合审查报告
```

### 8.7 核心价值体现

| 维度 | 传统方式 | 主动式系统+多Agent | 提升 |
|------|---------|-------------------|------|
| **发现时效** | 人工检查/邮件通知 | Webhook实时触发 | 分钟→秒级 |
| **任务分配** | 手动分配给开发者 | 智能路由到码匠 | 人工→自动 |
| **审查深度** | 人工代码阅读 | AI+专家协作 | 表面→深度 |
| **知识沉淀** | 口头交流/邮件 | reviews/目录归档 | 分散→集中 |

### 8.8 交付物清单

| 组件 | 文件 | 功能 | 状态 |
|------|------|------|------|
| Webhook服务 | `agents/码匠/scripts/github_webhook_server.py` | 接收GitHub事件 | ✅ Phase 1 |
| GitHub客户端 | `agents/码匠/scripts/github_client.py` | API封装 | ✅ Phase 1 |
| 基础审查器 | `agents/码匠/scripts/pr_reviewer_basic.py` | 规则扫描 | ✅ Phase 1 |
| 配置文件 | `agents/码匠/scripts/config.yaml` | 审查规则 | ✅ Phase 1 |
| AI分析引擎 | `agents/码匠/scripts/pr_analyzer_ai.py` | Claude/GPT-4分析 | ⏳ Phase 2 |
| 自动评论器 | `agents/码匠/scripts/github_commenter.py` | 自动提交评论 | ⏳ Phase 2 |
| 飞书通知 | `agents/码匠/scripts/feishu_notifier_pr.py` | 高优通知 | ⏳ Phase 2 |

---

## 9. 监控与运维

- **健康检查**: 各组件心跳上报
- **性能指标**: 事件处理延迟、队列深度、调度成功率
- **日志追踪**: 全链路事件追踪
- **告警机制**: 异常事件实时通知

---

*文档版本: v2.1*  
*更新时间: 2026-03-14*  
*作者: 码匠 (⚡ Code Expert)*
