# GitHub PR 审查系统与主动式任务发现架构关联分析

**分析时间**: 2026-03-14  
**Agent**: ⚡ 码匠  
**参考文档**: `design/proactive_discovery_design.md`

---

## 一、在主动式任务发现系统架构中的定位

### 1.1 三层架构中的位置

```
┌─────────────────────────────────────────────────────────────────┐
│                        调度层 (Scheduling Layer)                  │
│                    ┌──────────────────┐                           │
│                    │   智能路由 v2.0    │  ← PR审查任务路由到码匠      │
│                    │  IntelligentRouter │                           │
│                    └──────────────────┘                           │
└─────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────┐
│                        分析层 (Analysis Layer)                    │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │  任务分析器    │  │ 智能优先级算法 │  │  上下文关联    │           │
│  │ TaskAnalyzer  │  │Prioritizer   │  │ContextAnalyzer│           │
│  └──────────────┘  └──────────────┘  └──────────────┘           │
│                            ▲                                     │
│                  ┌──────────────────┐                           │
│                  │   AI推理引擎      │  ← PR代码AI分析           │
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
│  └──────────┘ └──────────┘ └────┬─────┘ └──────────┘ └────────┘ │
│                                 │  ▲                             │
│                          GitHub │  │ 本地Git                     │
│                          Webhook│  │ 变更                        │
│                                 ▼  │                             │
│                           ┌──────────┐                           │
│                           │ 统一事件总线 │                          │
│                           │ Event Bus │                           │
│                           └──────────┘                           │
└─────────────────────────────────────────────────────────────────┘
```

### 1.2 事件流向映射

```
GitHub PR事件 → GitDiscoverer → Event Bus → TaskAnalyzer → Prioritizer → Router → 码匠
     │               │              │            │             │          │       │
     │               │              │            │             │          │       └─ 执行代码审查
     │               │              │            │             │          └─ 路由到代码专家
     │               │              │            │             └─ Critical/High优先级
     │               │              │            └─ 识别为"代码审查"任务
     │               │              └─ 归一化为PR事件
     │               └─ 接收Webhook/检测变更
     └─ PR opened/synchronize/review_requested
```

---

## 二、事件数据结构关联

### 2.1 GitHub事件 → 原始事件 → 归一化事件

```python
# 1. GitHub Webhook Payload (原始数据)
{
    "action": "opened",
    "number": 123,
    "pull_request": {
        "title": "feat: Add user auth",
        "body": "...",
        "head": {"ref": "feature/auth"},
        "base": {"ref": "main"},
        "changed_files": 5,
        "additions": 150,
        "deletions": 20
    },
    "sender": {"login": "developer"}
}

# 2. 原始事件 (Raw Event) - 由GitDiscoverer生成
event = Event(
    event_id="uuid",
    source="git",           # ← 对应发现层的Git监听器
    event_type="pr_opened", # ← PR特定事件类型
    timestamp="2026-03-14T16:30:00Z",
    payload={
        "pr_number": 123,
        "pr_title": "feat: Add user auth",
        "author": "developer",
        "branch_from": "feature/auth",
        "branch_to": "main",
        "changed_files": 5,
        "stats": {"additions": 150, "deletions": 20},
        "needs_review": True,      # ← 需要审查标记
        "task_type": "code_review" # ← 任务类型识别
    },
    raw_metadata={"webhook": {...}}
)

# 3. 归一化事件 (Normalized Event) - 由Event Bus处理
event = NormalizedEvent(
    event_id="uuid",
    source="git",
    category="code",              # ← 代码类别
    priority_hint="high",         # ← 基于PR内容判断
    context={
        "project": "repo_name",
        "author": "developer",
        "review_required": True
    },
    tasks=[{
        "type": "code_review",
        "target": "PR #123",
        "estimated_duration": "10-30min"
    }]
)

# 4. 任务对象 (Task) - 由TaskAnalyzer生成
task = Task(
    task_id="uuid",
    title="审查 PR #123: Add user auth",
    type="review",                # ← 审查类型任务
    priority=85,                  # ← 5维算法计算
    status="pending",
    estimated_duration="20min",
    required_skills=["python", "security", "code_review"],
    dependencies=[],
    context={
        "pr_number": 123,
        "pr_url": "https://github.com/...",
        "changed_files": ["src/auth.py", ...],
        "risk_level": "high"      # ← 安全相关
    }
)
```

### 2.2 对事件数据结构的影响

| 数据层级 | 原有字段 | GitHub PR新增字段 | 说明 |
|---------|---------|------------------|------|
| Raw Event | source, event_type | `pr_number`, `branch_from/to`, `changed_files` | PR元数据 |
| Normalized | category, priority_hint | `review_required`, `risk_level` | 审查属性 |
| Task | type, required_skills | `security_check`, `test_coverage` | 审查任务特性 |

---

## 三、对整体架构的影响

### 3.1 发现层扩展

**原有发现器**:
- FileSystemDiscoverer: 监听本地文件变更
- FeishuDiscoverer: 监听飞书事件
- GitDiscoverer: 监听本地Git变更
- ScheduledDiscoverer: 定时任务

**GitHub增强后**:
- GitDiscoverer: **本地Git + GitHub Webhook 双模**
  - 本地模式: `git log` 检测commit
  - **远程模式: 接收GitHub Webhook事件** ⭐新增

**架构影响**:
```
GitDiscoverer
├── LocalGitAdapter      # 原有: 本地仓库监听
└── GitHubAdapter (NEW)  # 新增: GitHub Webhook
    ├── WebhookReceiver  # Flask接收服务
    ├── EventParser      # 解析PR/Issue/Review事件
    └── APIClient        # PyGithub API调用
```

### 3.2 分析层增强

**优先级算法调整**:

原有5维权重:
```
Priority = Emergency×0.30 + Importance×0.25 + Effort×0.20 + Deadline×0.15 + Context×0.10
```

GitHub PR场景:
```
Emergency (紧急度):
- 关键词: "fix", "bug", "hotfix", "security" → +30分
- PR标签: "urgent", "critical" → +25分

Importance (重要度):
- 修改核心文件 (auth.py, config.py) → +20分
- 涉及安全相关代码 → +25分
- 大规模变更 (>500行) → +15分

Effort (工作量):
- changed_files < 5 → 高优先级
- changed_files 5-20 → 中优先级
- changed_files > 20 → 低优先级 (建议拆分)

Deadline (截止期):
- 从PR描述解析截止日期
- 基于里程碑时间计算

Context (上下文):
- 作者历史代码质量
- 当前Agent工作负载
- 相关SubAgent可用性
```

**任务分析器增强**:
```python
class TaskAnalyzer:
    def analyze(self, event: NormalizedEvent) -> Task:
        if event.category == "code" and event.source == "git":
            # GitHub PR特定分析
            return self._analyze_pr_review(event)
    
    def _analyze_pr_review(self, event) -> Task:
        # 识别审查维度
        dimensions = []
        if event.payload.get('security_risk'):
            dimensions.append("security")
        if event.payload.get('changed_files', 0) > 10:
            dimensions.append("architecture")
        
        return Task(
            type="code_review",
            required_skills=["code_review"] + dimensions,
            estimated_duration=self._estimate_review_time(event)
        )
```

### 3.3 调度层适配

**智能路由调整**:
```python
# 原有路由逻辑
if task.type == "coding":
    return "码匠"

# GitHub PR审查增强
if task.type == "code_review":
    # 安全审查 → 需要AI分析能力
    if "security" in task.required_skills:
        return "码匠+AI"  # Phase 2: 码匠+AI协作
    
    # 纯代码规范 → 可自动化
    if task.priority < 50:
        return "自动化脚本"
    
    # 复杂审查 → 人工+AI
    return "码匠"
```

---

## 四、抛开主动式架构看多Agent架构影响

### 4.1 现有子Agent架构

```
奇妙果仁 (主Agent - 项目总监)
    ↓ 任务识别与分发
┌──────────┬──────────┬──────────┐
↓          ↓          ↓
🕸️ 蛛网    ⚡ 码匠    💡 灵感
Web爬虫   代码开发   产品创意
```

### 4.2 GitHub PR审查与多Agent的协作

**任务路由策略**:
```
GitHub PR创建
    ↓
奇妙果仁识别任务类型
    ↓
┌─────────────────────────────────────────┐
│ 任务分析                                │
│ - 变更规模: 5个文件, 150行              │
│ - 安全风险: 涉及auth.py, 硬编码密码风险 │
│ - 测试覆盖: 缺少测试文件                │
└─────────────────────────────────────────┘
    ↓
    ├─→ 代码审查 (核心) ─────→ ⚡ 码匠
    │                          └─ AI分析安全漏洞
    │                          └─ 生成审查报告
    │
    ├─→ 测试补充建议 ────────→ ⚡ 码匠
    │                          └─ 生成测试用例模板
    │
    ├─→ 文档更新检查 ────────→ 💡 灵感
    │                          └─ API变更影响分析
    │
    └─→ 竞品/参考实现 ───────→ 🕸️ 蛛网
                               └─ 搜索类似功能实现
```

**多Agent协作流程**:
```python
# 主Agent (奇妙果仁) 协调流程
def handle_pr_review(pr_event):
    # 1. 分发任务给各Agent
    tasks = []
    
    # 码匠: 代码审查 (核心)
    tasks.append(assign_to("码匠", {
        "type": "code_review",
        "pr": pr_event,
        "focus": ["security", "quality", "performance"]
    }))
    
    # 灵感: 产品影响分析
    if "api" in pr_event.changed_files:
        tasks.append(assign_to("灵感", {
            "type": "api_review",
            "changes": pr_event.api_changes
        }))
    
    # 蛛网: 参考资料搜索
    if "new_feature" in pr_event.labels:
        tasks.append(assign_to("蛛网", {
            "type": "research",
            "query": f"{pr_event.feature_name} best practices"
        }))
    
    # 2. 汇总结果
    results = wait_all(tasks)
    
    # 3. 生成综合报告
    return merge_review_report(results)
```

### 4.3 对Agent工作空间的扩展

**码匠工作空间增强**:
```
agents/码匠/
├── memory/              # 工作记录
├── scripts/             # 脚本工具
│   ├── github_webhook_server.py
│   ├── github_client.py
│   ├── pr_reviewer_basic.py   ← Phase 1
│   └── pr_analyzer_ai.py      ← Phase 2 (待开发)
├── docs/                # 文档
│   └── github_pr_review_plan.md
├── reviews/             # 新增: 审查记录 (NEW)
│   ├── 2026-03-14_pr123.md
│   └── summary_2026-03.md
└── AGENTS.md            # 工作指南
```

**审查知识沉淀**:
```python
# 将审查结果保存到码匠工作空间
review_record = {
    "pr_number": 123,
    "pr_title": "Add user auth",
    "review_date": "2026-03-14",
    "reviewer": "码匠",
    "issues_found": [...],
    "suggestions": [...],
    "follow_up_required": True
}

# 保存到 reviews/ 目录
save_review_record(review_record)

# 更新个人技能库
update_skill_library("security_review", +1)
```

---

## 五、关键洞察

### 5.1 架构层面

| 维度 | 原有架构 | GitHub增强后 | 价值 |
|------|---------|-------------|------|
| **发现能力** | 被动等待 | 主动监听 | 实时响应 |
| **任务来源** | 人工触发 | 自动发现 | 减少遗漏 |
| **协作模式** | 单Agent处理 | 多Agent协作 | 专业化分工 |
| **知识沉淀** | 分散 | 集中记录 | 经验积累 |

### 5.2 技术决策建议

**1. GitDiscoverer融合方案**:
```python
class GitDiscoverer:
    def __init__(self):
        self.local_adapter = LocalGitAdapter()
        self.github_adapter = GitHubAdapter()  # 新增
    
    async def start(self):
        # 本地Git监听
        await self.local_adapter.start()
        
        # GitHub Webhook接收
        await self.github_adapter.start()
```

**2. 事件总线扩展**:
```python
# 支持GitHub特定事件类型
EventType.PR_OPENED = "pr_opened"
EventType.PR_UPDATED = "pr_updated"
EventType.PR_REVIEW_REQUESTED = "pr_review_requested"
```

**3. SubAgent路由增强**:
```python
# 根据PR特征选择SubAgent
def route_pr_task(pr_event) -> str:
    if "security" in pr_event.labels:
        return "码匠"  # 需要安全专家
    elif "documentation" in pr_event.labels:
        return "灵感"  # 产品视角
    elif "research" in pr_event.labels:
        return "蛛网"  # 信息收集
    else:
        return "码匠"  # 默认代码专家
```

---

## 六、总结

### 对主动式任务发现系统的影响

1. **发现层**: Git监听器从本地扩展到远程(GitHub)，增加Webhook接收能力
2. **分析层**: 任务分析器增加PR审查特定逻辑，优先级算法考虑PR属性
3. **调度层**: 智能路由识别代码审查任务，优先分配给码匠
4. **数据流**: 新增PR类型事件，扩展事件数据结构

### 对多Agent架构的影响

1. **协作增强**: PR审查可分解为多个子任务，分发给不同Agent
2. **专业化**: 码匠专注代码审查，灵感关注产品影响，蛛网收集参考
3. **知识沉淀**: 审查记录保存到码匠工作空间，形成可复用经验
4. **主Agent协调**: 奇妙果仁负责任务分解和结果汇总

### 核心关联

```
GitHub PR实践
    ↓ 是主动式任务发现系统的
发现层Git监听器 + 分析层AI审查
    ↓ 在多Agent架构中由
⚡ 码匠 主导执行
    ↓ 成果沉淀到
码匠工作空间 (reviews/)
    ↓ 服务于
整体系统自动化能力升级
```

---

_「架构不是终点，而是持续演进的起点。」—— 码匠_
