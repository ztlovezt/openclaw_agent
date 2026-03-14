# GitHub PR/MR 代码审查流程方案

**文档类型**: 技术方案  
**创建时间**: 2026-03-14  
**Agent**: ⚡ 码匠  
**状态**: [重要]  
**优先级**: High  

---

## 一、方案概述

基于现有 `git_discoverer.py` 的 Git 集成能力，扩展实现 **GitHub PR/MR 自动化代码审查流程**，实现从事件触发到 AI 审查反馈的完整闭环。

### 核心价值
- **实时响应**: PR 创建/更新自动触发审查
- **质量门禁**: 8维度评分机制，拦截潜在风险
- **知识沉淀**: 审查记录与 EvoMap 架构图谱联动
- **效率提升**: 减少人工重复审查工作 60%+

---

## 二、系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│ 1. 事件触发层 (GitHub Webhook)                                   │
├─────────────────────────────────────────────────────────────────┤
│ PR创建/更新/Review请求 → Webhook Payload → 本地Flask服务接收      │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 2. 事件解析层 (github_webhook_handler.py)                        │
├─────────────────────────────────────────────────────────────────┤
│ • 验证 Webhook Secret                                          │
│ • 解析 PR 元数据 (title/body/commits/changed_files)              │
│ • 判断审查类型 (首次审查/更新审查/冲突解决后审查)                 │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 3. 代码获取层 (github_client.py)                                 │
├─────────────────────────────────────────────────────────────────┤
│ • 获取 PR diff 内容                                            │
│ • 获取每个 commit 详情                                          │
│ • 获取变更文件列表 + 行级改动                                    │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 4. AI 分析层 (pr_analyzer.py)                                    │
├─────────────────────────────────────────────────────────────────┤
│ • 代码质量分析 (复杂度/规范/潜在Bug)                             │
│ • 安全扫描 (敏感信息/漏洞模式)                                   │
│ • 架构影响分析 (与EvoMap集成)                                    │
│ • 生成审查报告                                                  │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 5. 反馈输出层                                                    │
├─────────────────────────────────────────────────────────────────┤
│ ├─ 方式A: GitHub PR 评论 (bot评论)                              │
│ ├─ 方式B: 飞书消息通知 (高优先级PR)                              │
│ └─ 方式C: 创建Agent任务 (需人工深度审查)                         │
└─────────────────────────────────────────────────────────────────┘
```

---

## 三、核心组件设计

### 3.1 事件触发层

**支持事件类型**:
| 事件 | 说明 | 触发动作 |
|------|------|----------|
| `pull_request.opened` | PR 创建 | 完整审查流程 |
| `pull_request.synchronize` | PR 更新 (push) | 增量审查 |
| `pull_request.review_requested` | 请求审查 | 优先处理 |
| `pull_request_review.submitted` | Review 提交 | 更新审查状态 |

**Webhook 配置**:
```yaml
# GitHub Repo Settings → Webhooks
Payload URL: https://your-domain.com/github/webhook
Content type: application/json
Secret: ${GITHUB_WEBHOOK_SECRET}
Events: Pull requests, Pull request reviews
```

### 3.2 审查维度 (8维度评分)

| 维度 | 检查内容 | 权重 | 自动化检测 |
|------|---------|------|-----------|
| **代码规范** | 命名规范、格式、注释 | 15% | ✅ pylint/black |
| **潜在Bug** | 空指针、资源泄漏、并发问题 | 25% | ✅ AI分析 |
| **安全漏洞** | SQL注入、XSS、硬编码密钥 | 20% | ✅ 正则+AI |
| **性能问题** | 重复计算、N+1查询、内存泄漏 | 15% | ✅ 静态分析 |
| **架构影响** | 是否符合EvoMap架构设计 | 10% | ✅ 图谱对比 |
| **测试覆盖** | 新增代码是否有对应测试 | 10% | ✅ 覆盖率检测 |
| **文档更新** | API变更是否有文档同步 | 3% | ⚠️ 辅助判断 |
| **变更规模** | 单PR行数是否超标(<500行) | 2% | ✅ 自动统计 |

### 3.3 优先级判定

```python
PriorityLevel.CRITICAL  # 安全漏洞、硬编码密钥
PriorityLevel.HIGH      # Bug修复、大规模变更(>200行)
PriorityLevel.MEDIUM    # 常规功能开发
PriorityLevel.LOW       # 文档更新、测试补充
```

**触发关键词**:
- 🔴 Critical: `fix`, `bug`, `修复`, `紧急`, `critical`, `hotfix`, `security`, `安全`, `漏洞`
- 🟠 High: `refactor`, `重构`, `redesign`, `performance`, `性能`, `优化`

### 3.4 审查报告模板

```markdown
## 🤖 Agent Code Review Report

### PR 基本信息
- **标题**: [PR标题]
- **作者**: @username
- **分支**: feature/xxx → main
- **变更**: +{additions} -{deletions} ({changed_files} files)

---

### 📊 评分: {score}/100 ({grade})

| 维度 | 评分 | 状态 |
|------|------|------|
| 代码规范 | {score} | {emoji} |
| 潜在Bug | {score} | {emoji} |
| 安全漏洞 | {score} | {emoji} |
| 性能问题 | {score} | {emoji} |
| 架构影响 | {score} | {emoji} |
| 测试覆盖 | {score} | {emoji} |

---

### ⚠️ 发现的问题

#### 🔴 Critical (必须修复)
1. **文件**: `src/auth.py:45`
   - **问题**: 硬编码 API Key
   - **建议**: 使用环境变量或密钥管理服务
   - **代码**:
   ```python
   # 当前
   API_KEY = "sk-1234567890abcdef"
   # 建议
   API_KEY = os.environ.get("API_KEY")
   ```

#### 🟠 High (建议修复)
2. **文件**: `src/db.py:78`
   - **问题**: 未关闭数据库连接
   - **建议**: 使用上下文管理器

#### 🟡 Medium (可选优化)
3. **文件**: `src/utils.py:23`
   - **问题**: 函数过长 (120行)
   - **建议**: 拆分为多个小函数

---

### ✅ 通过项
- 无SQL注入风险
- 错误处理完善
- 日志记录规范

---

### 📋 行动建议
1. 修复 Critical 问题后重新请求审查
2. 建议添加单元测试覆盖 `src/auth.py`
3. 更新 API 文档 (docs/api.md)

---
*由 ⚡ 码匠 Agent 自动生成 | 审查时间: {timestamp}*
```

---

## 四、触发规则配置

```json
{
  "auto_review": {
    "enabled": true,
    "trigger_events": [
      "pull_request.opened",
      "pull_request.synchronize",
      "pull_request.review_requested"
    ],
    "skip_conditions": [
      "PR包含标签: wip",
      "PR标题包含: [WIP]",
      "作者是 bot"
    ]
  },
  "severity_rules": {
    "critical": {
      "keywords": ["password", "secret", "api_key", "token", "密钥"],
      "auto_comment": true,
      "feishu_notify": true
    },
    "high": {
      "patterns": [
        "硬编码.*密码",
        "SQL.*拼接",
        "eval\\(.*\\)",
        "exec\\(.*\\)"
      ],
      "auto_comment": true
    }
  },
  "file_patterns": {
    "security_critical": [
      "**/auth*.py",
      "**/password*.py",
      "**/config*.py",
      "**/.env*"
    ],
    "need_tests": [
      "**/src/**/*.py"
    ]
  }
}
```

---

## 五、与现有系统集成

### 5.1 与 `git_discoverer.py` 衔接

```python
class GitDiscoverer:
    # ... 现有代码 ...
    
    async def handle_pr_event(self, pr_data: dict) -> None:
        """
        处理PR事件 (由GitHub Webhook调用)
        
        Args:
            pr_data: GitHub PR webhook payload
        """
        # 1. 创建PR事件
        event = Event(
            source=EventSource.GITHUB_PR,
            event_type="pr_review_needed",
            payload={
                "pr_number": pr_data["number"],
                "pr_title": pr_data["title"],
                "author": pr_data["user"]["login"],
                "branch_from": pr_data["head"]["ref"],
                "branch_to": pr_data["base"]["ref"],
                "changed_files": pr_data["changed_files"],
                "additions": pr_data["additions"],
                "deletions": pr_data["deletions"],
                "needs_review": self._pr_needs_review(pr_data)
            },
            priority_hint=self._determine_pr_priority(pr_data)
        )
        
        # 2. 触发审查流程
        if self.event_callback:
            self.event_callback(event)
```

### 5.2 与 EvoMap 集成

```python
# 架构影响分析
async def analyze_architecture_impact(pr_data: dict) -> dict:
    """
    分析 PR 对 EvoMap 架构的影响
    """
    # 1. 获取变更文件对应的架构节点
    changed_modules = get_modules_from_files(pr_data["changed_files"])
    
    # 2. 查询 EvoMap 中这些节点的依赖关系
    dependencies = await evomap.query_dependencies(changed_modules)
    
    # 3. 评估变更影响范围
    impact_score = calculate_impact_score(dependencies, pr_data["stats"])
    
    # 4. 检查是否违反架构约束
    violations = check_architecture_constraints(pr_data, dependencies)
    
    return {
        "impact_score": impact_score,
        "affected_modules": changed_modules,
        "dependencies": dependencies,
        "violations": violations
    }
```

---

## 六、实施路线图

### Phase 1: 基础版 (本周 3-4小时)

| 任务 | 文件 | 说明 |
|------|------|------|
| Webhook 接收服务 | `github_webhook_server.py` | Flask/FastAPI 接收 GitHub 事件 |
| 基础 PR 解析 | `github_client.py` | 调用 GitHub API 获取 PR 详情 |
| 简单审查报告 | `pr_reviewer_basic.py` | 仅统计信息 + 关键词扫描 |
| 测试 | - | 创建测试 PR 验证流程 |

**交付物**:
- ✅ PR 创建时自动触发审查
- ✅ 生成基础审查报告 (变更统计 + 关键词扫描)
- ✅ 报告输出到控制台/日志

### Phase 2: 增强版 (下周 6-8小时)

| 任务 | 文件 | 说明 |
|------|------|------|
| AI 分析引擎 | `pr_analyzer.py` | 接入 Claude/GPT-4 进行代码分析 |
| GitHub 评论集成 | `github_commenter.py` | 自动提交审查评论到 PR |
| 飞书通知 | `feishu_notifier_pr.py` | 高优先级 PR 飞书提醒 |
| 8维度评分 | `scoring_engine.py` | 完整评分体系 |

**交付物**:
- ✅ AI 生成详细审查报告
- ✅ 自动评论到 GitHub PR
- ✅ 飞书消息通知 (Critical/High)
- ✅ 8维度评分展示

### Phase 3: 完整版 (下下周 8-10小时)

| 任务 | 文件 | 说明 |
|------|------|------|
| EvoMap 集成 | `evomap_pr_integration.py` | PR 与架构图谱关联分析 |
| 审查历史 | `review_history.py` | 追踪审查记录和修复情况 |
| 质量报告 | `quality_dashboard.py` | 生成团队代码质量报告 |
| 反馈闭环 | `feedback_loop.py` | 根据人工 Review 优化 AI 模型 |

**交付物**:
- ✅ 架构影响分析
- ✅ 团队代码质量趋势报告
- ✅ 审查历史追踪
- ✅ AI 模型持续优化

---

## 七、技术依赖

| 依赖 | 版本 | 用途 |
|------|------|------|
| PyGithub | >=2.0 | GitHub API 调用 |
| Flask/FastAPI | - | Webhook 接收服务 |
| GitPython | >=3.1 | 本地 Git 操作 |
| PyYAML | >=6.0 | 配置文件解析 |
| OpenAI/Claude API | - | AI 代码分析 |

---

## 八、风险评估

| 风险 | 概率 | 影响 | 缓解措施 |
|------|------|------|----------|
| GitHub API 限流 | 中 | 中 | 实现请求缓存和队列 |
| AI 分析耗时过长 | 高 | 中 | 异步处理 + 超时机制 |
| 误报率高 | 中 | 中 | 规则调优 + 人工反馈 |
| 敏感信息泄露 | 低 | 高 | 本地分析 + 脱敏处理 |

---

## 九、成功指标

| 指标 | 当前 | 目标 | 测量方式 |
|------|------|------|----------|
| PR 平均审查时间 | 人工4小时 | 自动<5分钟 | 日志统计 |
| 安全漏洞检出率 | - | >90% | 人工验证 |
| 误报率 | - | <15% | 人工标注 |
| 开发满意度 | - | >4/5 | 问卷调查 |

---

## 十、GitHub 配置与调试指南

### 10.1 Token 配置

#### Token 类型选择
| 类型 | 适用场景 | 推荐度 |
|------|---------|--------|
| Fine-grained PAT (beta) | 精细权限控制 | ⭐⭐⭐⭐⭐ |
| Classic PAT | 简单快速 | ⭐⭐⭐ |

#### Fine-grained PAT 配置步骤

1. 访问 https://github.com/settings/tokens?type=beta
2. 点击 **Generate new token**
3. 配置参数：
   - **Token name**: `PR Review Agent`
   - **Expiration**: 90 days (推荐)
   - **Repository access**: `All repositories` 或选择特定仓库
4. **Repository permissions**:
   - ✅ **Contents**: `Read-only`
   - ✅ **Metadata**: `Read-only` (自动勾选)
   - ✅ **Pull requests**: `Read and write`
   - ☐ 其他权限: `No access`
5. 点击 **Generate token**
6. **立即复制 Token** (只显示一次)

#### Classic PAT 配置步骤

1. 访问 https://github.com/settings/tokens/new
2. 勾选权限：
   - ✅ **repo** - Full control of private repositories
3. 点击 **Generate token**

### 10.2 环境变量设置

```powershell
# 临时设置（当前会话）
$env:GITHUB_TOKEN="github_pat_xxxxx"

# 永久设置（推荐）
[Environment]::SetEnvironmentVariable("GITHUB_TOKEN", "github_pat_xxxxx", "User")
```

### 10.3 连接测试

```powershell
# 运行客户端自测
Set-Location 'C:\Users\Administrator\.openclaw\workspace\agents\码匠\scripts'
python github_client.py
```

**预期输出**:
```
✅ 连接成功
用户: ztlovezt
仓库: xxx (x⭐)
```

### 10.4 Webhook 配置

1. 进入 GitHub Repo → Settings → Webhooks
2. 点击 **Add webhook**
3. 配置参数：
   - **Payload URL**: `https://your-domain.com/github/webhook`
   - **Content type**: `application/json`
   - **Secret**: 生成随机字符串并记录
   - **Events**: 选择 `Pull requests` 和 `Pull request reviews`
4. 点击 **Add webhook**

### 10.5 调试记录

| 时间 | 操作 | 结果 | 备注 |
|------|------|------|------|
| 2026-03-14 16:27 | Token配置 | ✅ 成功 | Fine-grained PAT |
| 2026-03-14 16:30 | PyGithub安装 | ✅ 成功 | pip install |
| 2026-03-14 16:32 | GitHub连接测试 | ✅ 成功 | 用户: ztlovezt |

**已知问题**:
- Windows PowerShell emoji显示异常（编码问题），不影响功能
- 解决方案：使用 `chcp 65001` 或忽略emoji显示

---

## 十一、参考资源

- [GitHub Webhooks 文档](https://docs.github.com/en/webhooks)
- [PyGithub 文档](https://pygithub.readthedocs.io/)
- [GitHub PR Review API](https://docs.github.com/en/rest/pulls/reviews)
- [Fine-grained PAT 文档](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/creating-a-personal-access-token#creating-a-fine-grained-personal-access-token)
- [现有 git_discoverer.py](../agents/discovery/git_discoverer.py)

---

**文档版本**: v1.1  
**最后更新**: 2026-03-14  
**负责人**: ⚡ 码匠 Agent  

---

_「自动化代码审查，让质量成为习惯。」—— 码匠_
