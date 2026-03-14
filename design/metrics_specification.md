# 专家健康指标规范

> **文档类型**: 技术规范  
> **版本**: v1.0  
> **日期**: 2026-03-12  
> **负责**: 🕸️ 蛛网

---

## 1. 指标总览

| 专家 | 指标数量 | 关键指标 | 数据来源 |
|------|----------|----------|----------|
| 🕸️ 蛛网 | 4 | 进程存活、任务进度 | 文件系统、进程 |
| ⚡ 码匠 | 5 | Git活动、代码质量 | Git、静态分析 |
| 💡 灵感 | 5 | 文档输出、研究完整度 | 文件系统 |
| **总计** | **14** | - | - |

---

## 2. 🕸️ 蛛网监控指标

### 2.1 process_alive (进程存活)

```yaml
name: process_alive
description: 检查蛛网Agent进程是否存活
type: boolean
source: PID文件 agents/蛛网/.pid
check_command: |
  读取 agents/蛛网/.pid 文件
  检查进程是否存在 (ps/pgrep)
  
scoring:
  true: 1.0
  false: 0.0
  
alert:
  level: CRITICAL
  condition: value == false
  message: "蛛网进程已停止运行"
```

### 2.2 recent_activity (最近活动)

```yaml
name: recent_activity
description: 检查蛛网Agent最近是否有活动
type: timestamp
source: agents/蛛网/memory/ 目录最新文件
unit: 分钟

check_command: |
  扫描 agents/蛛网/memory/ 目录
  获取最新文件的修改时间
  计算距离现在的分钟数
  
scoring:
  <= 30分钟: 1.0
  30-60分钟: 0.7
  60-120分钟: 0.3
  > 120分钟: 0.0
  
alert:
  level: WARNING
  condition: minutes > 30
  message: "蛛网超过30分钟无活动"
```

### 2.3 task_progress (任务进度)

```yaml
name: task_progress
description: 当前任务的完成进度
type: percentage
source: 工作记录文件中的任务状态

check_command: |
  读取最新的工作记录文件
  解析 "进行中" 任务的完成度
  如果没有进行中任务，检查最近完成的任务
  
scoring:
  >= 80%: 1.0
  50-80%: 0.8
  20-50%: 0.5
  < 20%: 0.3
  
alert:
  level: WARNING
  condition: progress < 50
  message: "当前任务进度低于50%"
```

### 2.4 output_freshness (输出新鲜度)

```yaml
name: output_freshness
description: 检查最近是否有新的输出文件
type: timestamp
source: agents/蛛网/outputs/ 目录
unit: 小时

check_command: |
  扫描 agents/蛛网/outputs/ 目录
  获取最新文件的修改时间
  计算距离现在的小时数
  
scoring:
  <= 1小时: 1.0
  1-2小时: 0.8
  2-4小时: 0.5
  4-8小时: 0.2
  > 8小时: 0.0
  
alert:
  level: INFO
  condition: hours > 2
  message: "超过2小时无新输出"
```

---

## 3. ⚡ 码匠监控指标

### 3.1 git_activity (Git活动)

```yaml
name: git_activity
description: 最近Git提交活动时间
type: timestamp
source: Git仓库 .git/
unit: 小时

check_command: |
  cd agents/码匠/
  git log -1 --format=%ct  # 最新提交时间戳
  计算距离现在的小时数
  
scoring:
  <= 1小时: 1.0
  1-2小时: 0.9
  2-4小时: 0.7
  4-8小时: 0.5
  8-24小时: 0.3
  > 24小时: 0.0
  
alert:
  level: WARNING
  condition: hours > 2
  message: "码匠超过2小时无代码提交"
```

### 3.2 code_quality_score (代码质量评分)

```yaml
name: code_quality_score
description: 代码质量综合评分
type: numeric
source: 静态分析工具 (pylint/mypy)
range: 0.0 - 10.0

check_command: |
  运行 pylint agents/码匠/ --output-format=json
  解析评分结果
  或使用 mypy 检查类型错误数量
  
scoring:
  >= 9.0: 1.0
  8.0-9.0: 0.9
  7.0-8.0: 0.8
  6.0-7.0: 0.5
  < 6.0: 0.0
  
alert:
  level: WARNING
  condition: score < 7.0
  message: "代码质量评分低于7.0"
```

### 3.3 test_pass_rate (测试通过率)

```yaml
name: test_pass_rate
description: 单元测试通过率
type: percentage
source: 测试结果文件或pytest

check_command: |
  运行 pytest agents/码匠/tests/ --tb=no -q
  解析通过率
  如果没有测试，返回 null
  
scoring:
  100%: 1.0
  90-100%: 0.9
  80-90%: 0.8
  60-80%: 0.5
  < 60%: 0.0
  
alert:
  level: CRITICAL
  condition: rate < 80
  message: "测试通过率低于80%"
```

### 3.4 pending_reviews (待审查数量)

```yaml
name: pending_reviews
description: 待代码审查的任务数量
type: integer
source: 代码审查队列或标记

check_command: |
  扫描 agents/码匠/memory/ 文件
  查找标记 [待审查] 或 [review] 的任务
  统计待审查数量
  
scoring:
  0: 1.0
  1-3: 0.9
  3-5: 0.7
  5-10: 0.4
  > 10: 0.0
  
alert:
  level: WARNING
  condition: count > 5
  message: "待审查任务超过5个"
```

### 3.5 build_status (构建状态)

```yaml
name: build_status
description: 最近构建/集成状态
type: enum [success, failed, unknown]
source: CI日志或构建脚本输出

check_command: |
  检查 agents/码匠/.build_status 文件
  或检查最近的CI Pipeline状态
  
scoring:
  success: 1.0
  unknown: 0.5
  failed: 0.0
  
alert:
  level: CRITICAL
  condition: status == failed
  message: "构建失败"
```

---

## 4. 💡 灵感监控指标

### 4.1 document_output (文档输出)

```yaml
name: document_output
description: 今日文档输出数量
type: integer
source: agents/灵感/outputs/ 目录
unit: 篇

check_command: |
  扫描 agents/灵感/outputs/
  统计今日创建的文件数量
  
scoring:
  >= 3: 1.0
  2: 0.9
  1: 0.7
  0: 0.0
  
alert:
  level: INFO
  condition: count == 0
  message: "今日尚无文档输出"
```

### 4.2 research_completeness (研究完整度)

```yaml
name: research_completeness
description: 当前研究任务的完成度
type: percentage
source: 研究任务记录

check_command: |
  读取 agents/灵感/memory/ 中的研究任务
  评估完成度（基于检查项完成情况）
  
scoring:
  >= 90%: 1.0
  70-90%: 0.8
  50-70%: 0.6
  30-50%: 0.3
  < 30%: 0.0
  
alert:
  level: WARNING
  condition: completeness < 50
  message: "研究完整度低于50%"
```

### 4.3 idea_generation_rate (创意生成率)

```yaml
name: idea_generation_rate
description: 每周创意/想法生成数量
type: integer
source: 创意记录文件
unit: 个/周

check_command: |
  扫描最近7天的记忆文件
  查找创意/想法相关记录
  统计数量
  
scoring:
  >= 5: 1.0
  3-5: 0.8
  1-3: 0.5
  0: 0.0
  
alert:
  level: INFO
  condition: rate < 3
  message: "本周创意生成较少"
```

### 4.4 knowledge_update_freq (知识更新频率)

```yaml
name: knowledge_update_freq
description: 知识库更新频率
type: timestamp
source: MEMORY.md 修改时间
unit: 天

check_command: |
  检查 MEMORY.md 最后修改时间
  计算距离现在的天数
  
scoring:
  <= 1天: 1.0
  1-3天: 0.9
  3-7天: 0.7
  7-14天: 0.4
  > 14天: 0.0
  
alert:
  level: WARNING
  condition: days > 7
  message: "知识库超过7天未更新"
```

### 4.5 collaboration_score (协作评分)

```yaml
name: collaboration_score
description: 跨Agent协作参与度
type: integer
source: 协作记录
unit: 次/周

check_command: |
  扫描最近7天的记忆文件
  查找与其他Agent的协作记录
  统计协作次数
  
scoring:
  >= 5: 1.0
  3-5: 0.8
  1-3: 0.6
  0: 0.0
  
alert:
  level: INFO
  condition: score < 2
  message: "跨Agent协作较少"
```

---

## 5. 权重配置

### 5.1 蛛网指标权重

| 指标 | 权重 | 说明 |
|------|------|------|
| process_alive | 3.0 | 最重要，进程死了什么都做不了 |
| recent_activity | 2.0 | 重要，反映活跃度 |
| task_progress | 1.5 | 中等，进度可以调整 |
| output_freshness | 1.0 | 次要，输出频率可调整 |

### 5.2 码匠指标权重

| 指标 | 权重 | 说明 |
|------|------|------|
| build_status | 2.5 | 很重要，构建失败影响大 |
| test_pass_rate | 2.0 | 重要，质量底线 |
| git_activity | 1.5 | 中等，提交频率 |
| code_quality_score | 1.5 | 中等，质量评分 |
| pending_reviews | 1.0 | 次要，流程指标 |

### 5.3 灵感指标权重

| 指标 | 权重 | 说明 |
|------|------|------|
| document_output | 2.0 | 重要，核心产出 |
| research_completeness | 1.5 | 中等，研究质量 |
| knowledge_update_freq | 1.5 | 中等，知识沉淀 |
| idea_generation_rate | 1.0 | 次要，创意频率 |
| collaboration_score | 1.0 | 次要，协作参与 |

---

## 6. 配置示例

```python
# agents/monitoring/config.py

EXPERT_METRICS = {
    '蛛网': {
        'metrics': [
            {
                'name': 'process_alive',
                'type': 'boolean',
                'weight': 3.0,
                'source': 'agents/蛛网/.pid',
                'alert_level': 'CRITICAL'
            },
            {
                'name': 'recent_activity',
                'type': 'timestamp',
                'weight': 2.0,
                'source': 'agents/蛛网/memory/',
                'thresholds': {'warning': 30, 'critical': 120},
                'unit': 'minutes',
                'alert_level': 'WARNING'
            },
            {
                'name': 'task_progress',
                'type': 'percentage',
                'weight': 1.5,
                'source': 'memory',
                'alert_level': 'WARNING'
            },
            {
                'name': 'output_freshness',
                'type': 'timestamp',
                'weight': 1.0,
                'source': 'agents/蛛网/outputs/',
                'thresholds': {'info': 2, 'warning': 4},
                'unit': 'hours',
                'alert_level': 'INFO'
            }
        ]
    },
    '码匠': {
        'metrics': [
            {
                'name': 'git_activity',
                'type': 'timestamp',
                'weight': 1.5,
                'source': 'git',
                'thresholds': {'warning': 2, 'critical': 24},
                'unit': 'hours',
                'alert_level': 'WARNING'
            },
            {
                'name': 'code_quality_score',
                'type': 'numeric',
                'weight': 1.5,
                'source': 'pylint',
                'range': [0, 10],
                'thresholds': {'warning': 7.0, 'critical': 6.0},
                'alert_level': 'WARNING'
            },
            {
                'name': 'test_pass_rate',
                'type': 'percentage',
                'weight': 2.0,
                'source': 'pytest',
                'thresholds': {'critical': 0.8},
                'alert_level': 'CRITICAL'
            },
            {
                'name': 'pending_reviews',
                'type': 'integer',
                'weight': 1.0,
                'source': 'memory',
                'thresholds': {'warning': 5, 'critical': 10},
                'alert_level': 'WARNING'
            },
            {
                'name': 'build_status',
                'type': 'enum',
                'weight': 2.5,
                'source': 'ci',
                'values': ['success', 'failed', 'unknown'],
                'alert_level': 'CRITICAL'
            }
        ]
    },
    '灵感': {
        'metrics': [
            {
                'name': 'document_output',
                'type': 'integer',
                'weight': 2.0,
                'source': 'outputs',
                'thresholds': {'info': 0},
                'unit': 'count',
                'alert_level': 'INFO'
            },
            {
                'name': 'research_completeness',
                'type': 'percentage',
                'weight': 1.5,
                'source': 'memory',
                'thresholds': {'warning': 0.5},
                'alert_level': 'WARNING'
            },
            {
                'name': 'idea_generation_rate',
                'type': 'integer',
                'weight': 1.0,
                'source': 'memory',
                'thresholds': {'info': 3},
                'unit': 'count/week',
                'alert_level': 'INFO'
            },
            {
                'name': 'knowledge_update_freq',
                'type': 'timestamp',
                'weight': 1.5,
                'source': 'MEMORY.md',
                'thresholds': {'warning': 7, 'critical': 14},
                'unit': 'days',
                'alert_level': 'WARNING'
            },
            {
                'name': 'collaboration_score',
                'type': 'integer',
                'weight': 1.0,
                'source': 'memory',
                'thresholds': {'info': 2},
                'unit': 'count/week',
                'alert_level': 'INFO'
            }
        ]
    }
}
```

---

## 附录: 快速参考

### 指标评分速查表

| 指标类型 | 优秀(1.0) | 良好(0.8) | 警告(0.5) | 危险(0.0) |
|----------|-----------|-----------|-----------|-----------|
| 时间戳(分钟) | <30 | 30-60 | 60-120 | >120 |
| 时间戳(小时) | <1 | 1-2 | 2-4 | >4 |
| 时间戳(天) | <1 | 1-3 | 3-7 | >7 |
| 百分比 | >80% | 60-80% | 40-60% | <40% |
| 数值(10分制) | >9 | 8-9 | 6-8 | <6 |
| 布尔 | true | - | - | false |

---

**规范完成 ✅**
