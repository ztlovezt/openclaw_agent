# AI热点监控机器人 - 飞书表格版完整实施方案

**方案来源**: 基于《OpenClaw + 钉钉实战》改造  
**适配目标**: 飞书表格（Bitable）替代钉钉表格  
**设计Agent**: 🕸️ 蛛网 (Web爬虫专家)  
**设计时间**: 2026-03-12

---

## 📋 方案概述

将原钉钉方案迁移到飞书生态，利用飞书多维表格（Bitable）作为数据存储，实现：
- 自动抓取指定公众号最新文章
- 提取标题、摘要、链接、发布时间等关键信息
- 去重后写入飞书表格
- 每天早上推送更新摘要

---

## 🎯 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                     数据源层 (30+ AI公众号)                    │
│  OpenAI / 智谱 / 月之暗面 / 百度 / 阿里 / 腾讯 / 海外AI媒体...  │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│                      抓取层 (定时触发)                        │
│  • 定时任务 (每天 8:00 触发)                                  │
│  • RSS订阅 / 网页爬虫 Skill                                   │
│  • 内容提取 + AI摘要生成                                      │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│                      处理层 (数据清洗)                        │
│  • 去重检查 (基于链接/标题哈希)                               │
│  • 内容摘要 (GLM/Claude生成100字摘要)                         │
│  • 标签分类 (AI/产品/技术/商业)                               │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│                      存储层 (飞书Bitable)                     │
│  • AI热点追踪表                                               │
│  • 支持筛选/排序/统计/可视化                                  │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│                      推送层 (消息通知)                        │
│  • 飞书群消息推送当日更新摘要                                  │
│  • 可选：重要文章高亮提醒                                      │
└─────────────────────────────────────────────────────────────┘
```

---

## 🛠️ 详细实施步骤

### 阶段一：飞书表格准备（15分钟）

#### 步骤1.1 创建飞书多维表格
1. 打开飞书 → 工作台 → 多维表格
2. 点击「新建多维表格」
3. 命名为：**AI热点追踪表**
4. 设置表格位置（建议放在专门的知识库文件夹）

#### 步骤1.2 配置字段结构

| 字段名 | 字段类型 | 说明 | 示例值 |
|--------|----------|------|--------|
| **文章标题** | 文本 | 文章标题 | "OpenAI发布GPT-5预告" |
| **来源公众号** | 单选 | 文章来源 | "机器之心" / "量子位" / "新智元" |
| **原文链接** | 超链接 | 微信文章URL | https://mp.weixin.qq.com/s/xxx |
| **发布时间** | 日期时间 | 文章发布时间 | 2026-03-12 08:30 |
| **入库时间** | 日期时间 | 写入表格时间 | 2026-03-12 08:35 |
| **AI摘要** | 文本 | 100字核心摘要 | GPT-5将支持多模态... |
| **标签** | 多选 | 内容分类 | AI/产品/技术/商业/投资 |
| **重要性** | 单选 | 优先级标记 | ⭐⭐⭐高 / ⭐⭐中 / ⭐低 |
| **阅读量** | 数字 | 文章阅读数 | 10000 |
| **是否已读** | 复选框 | 个人标记 | ✅ / ⬜ |
| **备注** | 文本 | 个人笔记 | 值得关注，涉及技术细节... |

**字段配置详情：**

```
📌 单选字段选项：
   - 来源公众号: 机器之心, 量子位, 新智元, AI科技评论, 极客公园, 
                 甲子光年, 投资界, 36氪AI, 晚点LatePost, 其他
   
   - 标签: AI技术, 产品发布, 商业动态, 投资融资, 行业分析, 
          教程指南, 观点评论, 招聘信息
   
   - 重要性: 🔥🔥🔥 高关注, 🔥🔥 中关注, 🔥 低关注
```

#### 步骤1.3 创建视图（可选但推荐）

创建以下视图方便使用：

1. **今日更新视图** 
   - 筛选条件：入库时间 = 今天
   - 排序：重要性降序 → 发布时间降序

2. **未读文章视图**
   - 筛选条件：是否已读 = 否
   - 排序：发布时间降序

3. **高关注文章视图**
   - 筛选条件：重要性 = 🔥🔥🔥 高关注
   - 排序：发布时间降序

4. **按来源分组视图**
   - 分组：来源公众号
   - 排序：发布时间降序

#### 步骤1.4 获取Bitable连接信息

1. 打开刚创建的「AI热点追踪表」
2. 复制浏览器URL，格式如：
   ```
   https://xxx.feishu.cn/base/XXXXXXXXXX?table=YYYYYYYYYY
   ```
3. 提取：`app_token` (XXXXXXXXXX) 和 `table_id` (YYYYYYYYYY)
4. 备用命令获取：
   ```bash
   # 如果已配置feishu工具
   feishu_bitable_get_meta "https://xxx.feishu.cn/base/XXXXXXXXXX"
   ```

---

### 阶段二：Skill开发/配置（30-60分钟）

#### 步骤2.1 方案选择

**方案A：使用现有 Skill + 脚本（推荐，快速上线）**
- 使用 `feishu_bitable_create_record` 工具直接写入
- 配合自定义Python脚本抓取

**方案B：开发专用 Skill（长期维护）**
- 使用 Skill-creator 开发「AI热点监控器」Skill
- 封装抓取→摘要→写入完整流程

以下按**方案A**详细说明：

#### 步骤2.2 创建抓取脚本

**文件**: `~/.openclaw/workspace/scripts/ai_news_monitor.py`

```python
#!/usr/bin/env python3
"""
AI热点监控机器人 - 飞书表格版
自动抓取指定公众号文章，写入飞书Bitable
"""

import asyncio
import json
import hashlib
from datetime import datetime
from typing import List, Dict
import sys
sys.path.insert(0, 'C:/Users/Administrator/.openclaw/tools/x-reader')

from x_reader.fetchers.wechat import fetch_wechat

# ============ 配置区域 ============
# 要监控的公众号文章列表（示例，需要补充实际URL）
MONITOR_URLS = [
    # 机器之心
    "https://mp.weixin.qq.com/s/xxxxx",
    # 量子位  
    "https://mp.weixin.qq.com/s/yyyyy",
    # 新智元
    "https://mp.weixin.qq.com/s/zzzzz",
    # ... 补充30+公众号最新文章URL
]

# 飞书表格配置
FEISHU_APP_TOKEN = "YOUR_APP_TOKEN"  # 步骤1.4获取
FEISHU_TABLE_ID = "YOUR_TABLE_ID"    # 步骤1.4获取

# 摘要生成配置（使用智谱/GLM）
GLM_API_KEY = "YOUR_GLM_API_KEY"

# ============ 核心功能 ============

async def fetch_article(url: str) -> Dict:
    """抓取单篇文章"""
    try:
        result = await fetch_wechat(url)
        return {
            "title": result.get("title", ""),
            "content": result.get("content", ""),
            "url": url,
            "source": extract_source(result.get("title", "")),
            "fetch_time": datetime.now().isoformat()
        }
    except Exception as e:
        print(f"抓取失败 {url}: {e}")
        return None

async def generate_summary(content: str) -> str:
    """使用GLM生成100字摘要"""
    # 调用GLM API生成摘要
    # 简化版：取前200字作为摘要
    return content[:200].replace('\n', ' ') + "..."

def extract_source(title: str) -> str:
    """从标题提取来源"""
    # 实际实现需要更复杂的逻辑
    sources = ["机器之心", "量子位", "新智元", "AI科技评论"]
    for s in sources:
        if s in title:
            return s
    return "其他"

def calculate_importance(title: str, content: str) -> str:
    """计算重要性"""
    keywords_high = ["OpenAI", "GPT", "Claude", "融资", "发布", "重磅"]
    keywords_medium = ["AI", "大模型", "产品", "技术"]
    
    text = title + content
    high_count = sum(1 for k in keywords_high if k in text)
    
    if high_count >= 2:
        return "🔥🔥🔥 高关注"
    elif high_count >= 1:
        return "🔥🔥 中关注"
    else:
        return "🔥 低关注"

def get_article_hash(url: str) -> str:
    """生成文章唯一标识（去重用）"""
    return hashlib.md5(url.encode()).hexdigest()

async def write_to_bitable(record: Dict):
    """写入飞书表格"""
    import subprocess
    
    fields = {
        "文章标题": record["title"],
        "来源公众号": record["source"],
        "原文链接": {"text": "阅读原文", "link": record["url"]},
        "发布时间": int(datetime.now().timestamp() * 1000),
        "入库时间": int(datetime.now().timestamp() * 1000),
        "AI摘要": record["summary"],
        "标签": ["AI技术"],  # 可扩展自动分类
        "重要性": record["importance"],
        "是否已读": False
    }
    
    # 使用feishu_bitable_create_record工具
    cmd = [
        "python", "-c",
        f"""
import json
from feishu_bitable_create_record import feishu_bitable_create_record
result = feishu_bitable_create_record(
    app_token='{FEISHU_APP_TOKEN}',
    table_id='{FEISHU_TABLE_ID}',
    fields={json.dumps(fields, ensure_ascii=False)}
)
print(json.dumps(result, ensure_ascii=False))
"""
    ]
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    return result.stdout

async def main():
    """主流程"""
    print(f"[{datetime.now()}] AI热点监控启动...")
    
    # 1. 抓取所有文章
    articles = []
    for url in MONITOR_URLS:
        article = await fetch_article(url)
        if article:
            articles.append(article)
    
    print(f"抓取完成: {len(articles)} 篇文章")
    
    # 2. 处理每篇文章
    for article in articles:
        # 生成摘要
        article["summary"] = await generate_summary(article["content"])
        
        # 计算重要性
        article["importance"] = calculate_importance(
            article["title"], article["content"]
        )
        
        # 写入表格
        result = await write_to_bitable(article)
        print(f"已写入: {article['title'][:30]}...")
    
    print(f"[{datetime.now()}] 处理完成")

if __name__ == "__main__":
    asyncio.run(main())
```

#### 步骤2.3 配置定时任务

**创建Cron任务**：每天早上8:00自动执行

```bash
# 编辑 crontab（Linux/Mac）
crontab -e

# 添加定时任务（每天8:00执行）
0 8 * * * cd /root/.openclaw/workspace && python scripts/ai_news_monitor.py >> logs/ai_news.log 2>&1
```

**Windows版（使用任务计划程序）**：
1. 打开「任务计划程序」
2. 创建基本任务 → 名称：AI热点监控
3. 触发器：每天 8:00
4. 操作：启动程序
5. 程序路径：`C:<Python路径>￥python.exe`
6. 参数：`C:<路径>￥ai_news_monitor.py`

或使用 OpenClaw 的 feishu-cron-reminder Skill：
```
创建一个定时任务，每天早上8点执行脚本：
python ~/.openclaw/workspace/scripts/ai_news_monitor.py
推送到飞书群：oc_56863bc85611b749e32cda49860879e4
```

---

### 阶段三：数据源配置（持续优化）

#### 步骤3.1 公众号文章获取方式

**方式1: RSS订阅（推荐）**
- 使用 wechat-feeds 等RSS服务
- 订阅公众号RSS源
- 脚本定时拉取RSS更新

**方式2: 自建监控列表**
- 维护 `MONITOR_URLS` 列表
- 每天手动/半自动更新要监控的文章链接

**方式3: 智能发现（进阶）**
- 接入微信搜索API
- 关键词搜索："AI" "大模型" "OpenAI"
- 自动发现新文章

#### 步骤3.2 当前简化方案

**起步阶段**（推荐）：
1. 每天晚上手动收集明天要监控的文章链接
2. 更新 `MONITOR_URLS` 列表
3. 第二天早上8点自动抓取

**进阶阶段**：
- 开发自动发现 Skill
- 接入第三方RSS聚合服务

---

### 阶段四：消息推送配置（10分钟）

#### 步骤4.1 创建推送脚本

**文件**: `~/.openclaw/workspace/scripts/push_daily_digest.py`

```python
#!/usr/bin/env python3
"""
每日AI热点推送
从飞书表格读取今日更新，推送到飞书群
"""

from datetime import datetime
import json

def get_today_articles():
    """从Bitable获取今日文章"""
    # 使用 feishu_bitable_list_records 筛选今日数据
    # 伪代码：
    # records = feishu_bitable_list_records(
    #     app_token=FEISHU_APP_TOKEN,
    #     table_id=FEISHU_TABLE_ID,
    #     filter="入库时间 = TODAY"
    # )
    pass

def format_digest(articles):
    """格式化推送消息"""
    header = f"📰 AI热点日报 | {datetime.now().strftime('%Y-%m-%d')}\n"
    header += "=" * 40 + "\n\n"
    
    content = ""
    for i, article in enumerate(articles[:10], 1):  # 最多10条
        importance = article.get("重要性", "🔥")
        title = article.get("文章标题", "无标题")
        summary = article.get("AI摘要", "")[:80]
        source = article.get("来源公众号", "")
        
        content += f"{i}. {importance} **{title}**\n"
        content += f"   📄 {summary}...\n"
        content += f"   📰 {source}\n\n"
    
    footer = f"\n📊 共 {len(articles)} 篇更新\n"
    footer += "💡 查看详情：打开飞书「AI热点追踪表」"
    
    return header + content + footer

def push_to_feishu(message: str):
    """推送到飞书群"""
    # 使用 message 工具发送
    import subprocess
    cmd = [
        "openclaw", "message", "send",
        "--channel", "feishu",
        "--target", "oc_56863bc85611b749e32cda49860879e4",
        "--content", message
    ]
    subprocess.run(cmd)

# 主流程
if __name__ == "__main__":
    articles = get_today_articles()
    if articles:
        digest = format_digest(articles)
        push_to_feishu(digest)
        print(f"已推送 {len(articles)} 篇文章")
    else:
        print("今日无更新")
```

#### 步骤4.2 配置推送定时任务

```bash
# 每天早上8:30推送摘要（抓取后30分钟）
30 8 * * * python scripts/push_daily_digest.py
```

---

## 📱 日常使用流程

### 场景1: 每天早上查看更新
```
08:00 - 系统自动抓取文章
08:30 - 飞书群收到推送摘要
09:00 - 打开飞书「AI热点追踪表」查看详情
```

### 场景2: 发现重要文章
```
1. 在表格中将文章标记为 "🔥🔥🔥 高关注"
2. 添加个人备注
3. 转发到工作群讨论
```

### 场景3: 周末批量阅读
```
1. 打开「未读文章视图」
2. 按重要性排序阅读
3. 读完后勾选「是否已读」
```

---

## 🔧 优化建议

### 短期优化（1周内）
- [ ] 补充完整30+公众号URL列表
- [ ] 接入GLM API实现真实摘要生成
- [ ] 添加去重逻辑（基于URL哈希）

### 中期优化（1月内）
- [ ] 开发自动发现新文章Skill
- [ ] 实现智能标签分类
- [ ] 添加阅读量/点赞数抓取

### 长期优化（3月内）
- [ ] 开发完整「AI热点监控器」Skill
- [ ] 接入更多数据源（Twitter/Reddit/知乎）
- [ ] 添加趋势分析和可视化报表

---

## 📊 与原钉钉方案对比

| 维度 | 钉钉方案 | 飞书方案 |
|------|----------|----------|
| **表格功能** | AI表格，自然语言操作 | 多维表格，视图丰富 |
| **集成难度** | 官方Skill支持 | 需自定义脚本 |
| **定时任务** | 钉钉内置 | OpenClaw Cron |
| **消息推送** | 钉钉群 | 飞书群 |
| **数据可视化** | 基础 | 强大（多种视图） |
| **协作体验** | 钉钉生态 | 飞书生态 |

---

## ✅ 检查清单

### 部署前检查
- [ ] 飞书多维表格已创建
- [ ] 字段结构已配置
- [ ] app_token 和 table_id 已获取
- [ ] GLM API Key 已申请
- [ ] 监控URL列表已准备

### 部署后检查
- [ ] 手动测试抓取1篇文章
- [ ] 验证数据写入表格
- [ ] 测试定时任务执行
- [ ] 验证飞书群推送

---

*方案设计: 🕸️ 蛛网 Agent | 2026-03-12*
