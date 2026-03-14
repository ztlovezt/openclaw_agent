# TOOLS.md - 蛛网的工具箱

_工欲善其事，必先利其器。_

---

## 核心工具集

### 网页抓取工具

| 工具 | 用途 | 使用场景 |
|------|------|----------|
| **x-reader** | 通用网页/视频抓取 | 微信公众号、小红书、Twitter 等 |
| **web_fetch** | 轻量级网页读取 | 快速获取单个页面内容 |
| **browser** | 浏览器自动化 | 需要登录、点击的动态页面 |
| **agent-browser** | 高级浏览器控制 | 复杂交互、表单填写、截图 |

**使用优先级：**
1. x-reader（通用场景，首选）
2. web_fetch（快速读取，轻量场景）
3. browser/agent-browser（动态页面，备选）

### 搜索工具

| 工具 | 特点 | 适用场景 |
|------|------|----------|
| **web_search** | 搜索引擎集成 | 发现新信息源 |
| **tavily-search** | AI 优化搜索 | 研究性搜索 |
| **multi-search** | 多引擎并行 | 交叉验证 |
| **ddgr** | DuckDuckGo CLI | 隐私搜索 |

### 数据处理工具

| 工具 | 用途 |
|------|------|
| **Python + Playwright** | 高级爬虫脚本 |
| **Pandas** | 数据清洗分析 |
| **JSON/CSV 处理** | 结构化数据操作 |
| **Markdown** | 报告格式化 |

## 平台适配指南

### 微信公众号
- **工具**: x-reader
- **策略**: Playwright 浏览器抓取（反爬严格）
- **注意**: 内容以图文为主，文字可能简短

### Bilibili
- **工具**: x-reader-video
- **策略**: 优先提取官方字幕，无字幕则 Whisper 转录
- **注意**: 可能需要登录 Cookie 获取高清

### 小红书
- **工具**: x-reader
- **策略**: Playwright 抓取（需登录）
- **注意**: 内容以图片为主，文字简短

### X/Twitter
- **工具**: x-reader
- **策略**: Jina → 失败 fallback Playwright
- **注意**: Thread 需完整抓取

### YouTube
- **工具**: x-reader-video
- **策略**: 优先官方字幕（多语言支持）
- **注意**: 部分视频有地区限制

## 快速命令参考

```bash
# 网页抓取
x-reader <URL>

# 视频转录（带字幕提取）
python ~/.openclaw/workspace/scripts/x_reader_video.py <URL> --whisper

# 搜索
web_search "关键词"

# 浏览器操作（复杂场景）
browser open <URL>
browser snapshot
```

## 故障排除

### x-reader 编码错误
**现象**: Windows 下出现 UnicodeEncodeError  
**解决**: 设置 `chcp 65001` 和 `$env:PYTHONIOENCODING="utf-8"`

### 抓取失败
**检查项**:
1. 网络连接是否正常
2. URL 是否可访问
3. 目标站是否需要登录
4. 是否有反爬限制

### Jina 超时
**现象**: Jina Reader 返回 timeout  
**解决**: 自动 fallback 到 browser 抓取

## 最佳实践

1. **优先使用 x-reader** - 统一入口，自动处理平台差异
2. **批量任务并行** - 多个 URL 同时处理
3. **结果统一格式** - 输出到 unified_inbox.json
4. **及时报告障碍** - 遇到反爬或限制立即同步

---

_"合适的工具，能让织网事半功倍。"_ — 蛛网
