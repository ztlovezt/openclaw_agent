# 果仁Agent v2.0 融合架构

> 智能代码审查系统 - 从被动响应到主动发现

## 项目概述

果仁Agent v2.0 是一个融合**主动式任务发现系统**与**多Agent协作架构**的智能代码审查平台。

### 核心价值

- **实时响应**: PR创建/更新自动触发审查
- **质量门禁**: 8维度评分机制，拦截潜在风险
- **智能增强**: AI深度分析 (GLM-5/Claude)
- **多通道输出**: GitHub评论 + 飞书通知
- **知识沉淀**: 审查记录与架构图谱联动

## 系统架构

```
┌─────────────────────────────────────────────────────────┐
│                    调度层 (Scheduling Layer)              │
│              智能路由 v2.0 → 代码审查任务分发            │
└─────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│                    分析层 (Analysis Layer)                │
│  AI推理引擎 → 任务分析器 → 智能优先级算法 → 上下文关联    │
└─────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│                    发现层 (Discovery Layer)               │
│  文件系统监听 │ 飞书事件 │ Git监听器 │ 定时扫描器       │
│                GitHub Webhook / 轮询 (双模)              │
└─────────────────────────────────────────────────────────┘
```

## 多Agent协作

```
奇妙果仁 (主Agent - 项目总监)
    ↓ 任务识别与分发
┌──────────┬──────────┬──────────┐
↓          ↓          ↓
🕸️ 蛛网    ⚡ 码匠    💡 灵感
Web爬虫   代码开发   产品创意
```

## 功能特性

### Phase 1: 基础设施 ✅
- [x] GitHub Webhook 接收服务
- [x] GitHub API 客户端封装
- [x] 基础规则审查引擎
- [x] 配置文件系统
- [x] 测试框架

### Phase 2: 智能增强 ✅
- [x] AI 深度分析 (GLM-5/Claude)
- [x] 自动 GitHub 评论提交
- [x] 行级代码审查
- [x] 飞书实时通知
- [x] 轮询模式 (无需Webhook)

### Phase 3: 自动化 (进行中)
- [ ] EvoMap 架构影响分析
- [ ] 审查历史追踪
- [ ] 团队质量报告
- [ ] AI 模型反馈优化

## 快速开始

### 1. 环境准备

```bash
# 安装依赖
pip install PyGithub openai requests flask pyyaml

# 配置环境变量
export GITHUB_TOKEN="your_github_token"
export OPENAI_API_KEY="your_glm5_key"
export OPENAI_BASE_URL="https://open.bigmodel.cn/api/coding/paas/v4"
export FEISHU_WEBHOOK_PR="your_feishu_webhook"
```

### 2. 使用轮询模式

```python
from github_poll_listener import GitHubPollListener

listener = GitHubPollListener('ztlovezt', 'openclaw_agent', poll_interval=60)
listener.on_event(on_pr_event)
await listener.start()
```

### 3. 使用 Webhook 模式

```python
python github_webhook_server.py --port 5000
```

配置 GitHub Webhook: `http://your-server:5000/github/webhook`

## 目录结构

```
agents/
├── 码匠/
│   ├── scripts/          # 核心脚本
│   │   ├── github_webhook_server.py
│   │   ├── github_poll_listener.py
│   │   ├── pr_reviewer_basic.py
│   │   ├── pr_analyzer_ai.py
│   │   ├── github_commenter.py
│   │   └── feishu_notifier_pr.py
│   └── docs/             # 文档
├── discovery/            # 发现层组件
design/                   # 架构设计文档
```

## 核心组件

### Phase 1 基础设施
| 组件 | 文件 | 功能 |
|------|------|------|
| Webhook服务 | `github_webhook_server.py` | 接收GitHub事件 |
| GitHub客户端 | `github_client.py` | API封装 |
| 基础审查器 | `pr_reviewer_basic.py` | 规则扫描 |
| 配置文件 | `config.yaml` | 审查规则 |

### Phase 2 智能增强
| 组件 | 文件 | 功能 |
|------|------|------|
| AI分析引擎 | `pr_analyzer_ai.py` | GLM-5/Claude分析 |
| 评论提交器 | `github_commenter.py` | 自动PR评论 |
| 飞书通知器 | `feishu_notifier_pr.py` | 实时通知 |
| 轮询监听器 | `github_poll_listener.py` | 无需Webhook |

## 技术栈

- **Python 3.11+**
- **PyGithub**: GitHub API 操作
- **OpenAI**: GLM-5/Claude API
- **Flask**: Webhook 服务
- **WebSocket/轮询**: 事件监听

## 项目统计

- **代码量**: ~100KB
- **核心脚本**: 9个
- **文档**: 4个
- **Phase**: 2/3 完成

## 许可证

MIT License

## 贡献者

- ⚡ 码匠 (Code Expert) - 核心开发
- 🧠 奇妙果仁 (Mystic Kernel) - 架构设计

---

> 自动化代码审查，让质量成为习惯。
