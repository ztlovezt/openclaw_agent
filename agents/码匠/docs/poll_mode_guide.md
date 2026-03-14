# 轮询模式使用指南 - 无需 Webhook

**创建时间**: 2026-03-14  
**Agent**: ⚡ 码匠

---

## 为什么使用轮询模式？

| 对比项 | Webhook 模式 | 轮询模式 |
|--------|-------------|---------|
| **公网地址** | 需要 (ngrok/云服务器) | ❌ 不需要 |
| **配置复杂度** | 高 | ✅ 低 |
| **实时性** | 实时 | ⚠️ 延迟 1-2 分钟 |
| **稳定性** | 依赖网络穿透 | ✅ 稳定 |
| **适用场景** | 生产环境 | ✅ 开发测试 |

---

## 快速开始

### 1. 确保环境变量已配置

```powershell
# 检查配置
echo "GITHUB_TOKEN: $env:GITHUB_TOKEN"
echo "OPENAI_API_KEY: $env:OPENAI_API_KEY"
echo "OPENAI_BASE_URL: $env:OPENAI_BASE_URL"
echo "FEISHU_WEBHOOK_PR: $env:FEISHU_WEBHOOK_PR"
```

### 2. 启动轮询监听器

```powershell
# 进入脚本目录
cd C:\Users\Administrator\.openclaw\workspace\agents\码匠\scripts

# 方式一：命令行测试
python github_poll_listener.py ztlovezt your-repo-name

# 方式二：在代码中使用
python -c "
import asyncio
from github_poll_listener import GitHubPollListener

async def main():
    listener = GitHubPollListener('ztlovezt', 'your-repo-name', poll_interval=60)
    
    def on_event(event):
        print(f'PR #{event[\"payload\"][\"number\"]}: {event[\"event_type\"]}')
    
    listener.on_event(on_event)
    await listener.start()
    
    # 保持运行
    await asyncio.sleep(3600)  # 运行1小时
    await listener.stop()

asyncio.run(main())
"
```

### 3. 完整 PR 审查流程测试

```powershell
# 运行完整审查流程
python -c "
import asyncio
from github_poll_listener import GitHubPollListener
from github_client import GitHubClient
from pr_reviewer_basic import BasicPRReviewer
from pr_analyzer_ai import PRAnalyzerAI
from github_commenter import GitHubCommenter
from feishu_notifier_pr import FeishuNotifierPR

async def main():
    # 初始化组件
    poll_listener = GitHubPollListener('ztlovezt', 'your-repo-name')
    github_client = GitHubClient()
    basic_reviewer = BasicPRReviewer()
    ai_analyzer = PRAnalyzerAI()
    commenter = GitHubCommenter(github_client)
    notifier = FeishuNotifierPR()
    
    async def handle_pr_event(event):
        pr_number = event['payload']['number']
        print(f'Processing PR #{pr_number}...')
        
        # 1. 获取 PR 详情
        pr_info = github_client.get_pr_info('ztlovezt', 'your-repo-name', pr_number)
        files = github_client.get_pr_files('ztlovezt', 'your-repo-name', pr_number)
        diff = github_client.get_pr_diff('ztlovezt', 'your-repo-name', pr_number)
        
        # 2. 基础审查
        basic_result = basic_reviewer.review(
            pr_number=pr_number,
            pr_title=pr_info.title,
            pr_body=pr_info.body,
            files=[{
                'filename': f.filename,
                'status': f.status,
                'additions': f.additions,
                'deletions': f.deletions,
                'patch': f.patch
            } for f in files],
            diff_content=diff
        )
        
        # 3. AI 分析
        ai_result = ai_analyzer.analyze_pr(
            pr_title=pr_info.title,
            pr_body=pr_info.body,
            changed_files=[{'filename': f.filename} for f in files],
            diff_content=diff
        )
        
        # 4. 合并结果
        merged_result = ai_analyzer.merge_with_basic_review(ai_result, basic_result.issues)
        
        # 5. 提交 GitHub 评论
        commenter.submit_review('ztlovezt', 'your-repo-name', pr_number, merged_result)
        
        # 6. 飞书通知 (高优先级)
        pr_info_dict = {
            'title': pr_info.title,
            'author': pr_info.author,
            'url': pr_info.url,
            'branch_from': pr_info.branch_from,
            'branch_to': pr_info.branch_to
        }
        notifier.notify_pr_review(pr_info_dict, merged_result)
        
        print(f'PR #{pr_number} 审查完成!')
    
    poll_listener.on_event(handle_pr_event)
    await poll_listener.start()
    
    print('轮询监听器已启动，按 Ctrl+C 停止...')
    try:
        while True:
            await asyncio.sleep(1)
    except KeyboardInterrupt:
        print('\\n停止中...')
    
    await poll_listener.stop()

asyncio.run(main())
"
```

---

## 配置参数

### 轮询间隔

```python
# 开发测试：30 秒（更快响应）
listener = GitHubPollListener(owner, repo, poll_interval=30)

# 正常使用：60 秒（推荐）
listener = GitHubPollListener(owner, repo, poll_interval=60)

# 节省 API 配额：300 秒（5 分钟）
listener = GitHubPollListener(owner, repo, poll_interval=300)
```

### 多仓库监听

```python
from github_poll_listener import GitHubPollAdapter

async def main():
    adapter = GitHubPollAdapter(poll_interval=60)
    
    # 添加多个仓库
    adapter.add_repository('ztlovezt', 'repo-1')
    adapter.add_repository('ztlovezt', 'repo-2')
    adapter.add_repository('company', 'work-repo')
    
    # 统一事件处理
    adapter.on_event(lambda e: print(f'Event: {e}'))
    
    await adapter.start()
```

---

## 与发现层架构集成

```python
# 在 proactive_discovery_design.md 架构中的位置

发现层 (Discovery Layer)
├── 文件系统监听 (FileSystemDiscoverer)
├── 飞书事件监听 (FeishuDiscoverer)
├── Git 监听器 (GitDiscoverer)
│   ├── 本地 Git 变更监听
│   └── GitHub Webhook 接收
│   └── GitHub 轮询监听 (新增) ⭐
└── 定时扫描器 (ScheduledDiscoverer)
```

**集成代码**:
```python
# 在 intelligent_task_discoverer.py 中添加

from github_poll_listener import GitHubPollAdapter

class IntelligentTaskDiscoverer:
    def __init__(self):
        # ... 其他发现器
        self.github_poll = GitHubPollAdapter(poll_interval=60)
        
    async def start(self):
        # ... 启动其他发现器
        
        # 添加 GitHub 仓库轮询
        self.github_poll.add_repository('ztlovezt', 'my-repo')
        self.github_poll.on_event(self._on_github_event)
        await self.github_poll.start()
    
    def _on_github_event(self, event):
        # 转换为统一事件格式，进入分析层
        normalized_event = self._normalize_github_event(event)
        self.event_bus.emit(normalized_event)
```

---

## 优缺点对比

### ✅ 优点

1. **无需公网地址** - 适合本地开发测试
2. **配置简单** - 不需要 ngrok/云服务器
3. **稳定可靠** - 不受网络穿透影响
4. **灵活控制** - 可调整轮询频率

### ❌ 缺点

1. **实时性稍差** - 延迟 1-2 分钟
2. **API 配额消耗** - 频繁轮询消耗 GitHub API 配额
3. **无即时反馈** - 无法立即响应 PR 创建

---

## 生产环境建议

**开发/测试**: 轮询模式 ✅  
**生产环境**: Webhook 模式 + 云服务器

**过渡方案**:
1. 先用轮询模式开发测试
2. 功能稳定后部署到云服务器
3. 切换到 Webhook 模式获得实时性

---

## 故障排除

### Q1: 提示 "GitHub API rate limit exceeded"?
**A**: 增加轮询间隔或配置 GitHub Token 提高配额
```python
listener = GitHubPollListener(owner, repo, poll_interval=300)  # 5分钟
```

### Q2: 检测不到 PR 更新?
**A**: 检查仓库名称和 Token 权限
```python
# 确保 Token 有 repo 权限
print(f"Current repo: {owner}/{repo}")
```

### Q3: 如何监控轮询状态?
**A**: 获取监听器统计
```python
stats = listener.get_stats()
print(f"Known PRs: {stats['known_prs_count']}")
print(f"Known PRs list: {stats['known_prs']}")
```

---

**下一步**: 运行上方"完整 PR 审查流程测试"代码，验证整个系统工作正常！
