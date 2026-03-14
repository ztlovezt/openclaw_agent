# Expert Health Monitor 设计文档

> **项目**: 果仁Agent架构对比与融合 v2.0 - Phase 1  
> **任务**: 借鉴点一 - 确定性监控机制  
> **负责Agent**: 🕸️ 蛛网  
> **设计日期**: 2026-03-12  
> **版本**: v1.0

---

## 1. 背景与目标

### 1.1 问题背景

当前果仁Agent系统的监控机制存在以下问题：

1. **被动响应式监控** - 依赖人工询问"蛛网，你那边怎么样了？"
2. **信息不透明** - 无法实时掌握各专家Agent的状态
3. **异常发现滞后** - 问题往往在数小时后才被发现
4. **Token浪费** - 频繁的状态询问消耗大量Token

### 1.2 设计目标

借鉴OpenClaw的确定性监控机制，实现：

| 目标 | 指标 | 现状 | 目标值 |
|------|------|------|--------|
| 监控方式 | 从询问到检查 | 人工询问 | 自动检查 |
| 检查频率 | 实时监控 | 无规律 | 每10分钟 |
| Token消耗 | 减少浪费 | 基准 | **-50%** |
| 异常发现 | 及时性 | 小时级 | 分钟级 |
| 人工介入 | 减少频率 | 高频 | **-60%** |

---

## 2. 系统架构

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────────┐
│                    Expert Health Monitor v1.0                   │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                 Health Check Scheduler                   │   │
│  │                    (调度器 - 10分钟周期)                  │   │
│  └─────────────────────────┬───────────────────────────────┘   │
│                            │                                   │
│         ┌──────────────────┼──────────────────┐                │
│         │                  │                  │                │
│         ▼                  ▼                  ▼                │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │ 蛛网 Checker │  │ 码匠 Checker │  │ 灵感 Checker │         │
│  │              │  │              │  │              │         │
│  │ • 进程存活   │  │ • Git活动    │  │ • 文档输出   │         │
│  │ • 最近活动   │  │ • 代码质量   │  │ • 研究完整度 │         │
│  │ • 任务进度   │  │ • 测试通过   │  │              │         │
│  │ • 输出新鲜度 │  │              │  │              │         │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘         │
│         │                  │                  │                │
│         └──────────────────┼──────────────────┘                │
│                            │                                   │
│                            ▼                                   │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                 Health State Aggregator                  │   │
│  │                    (状态聚合器)                          │   │
│  └─────────────────────────┬───────────────────────────────┘   │
│                            │                                   │
│              ┌─────────────┼─────────────┐                     │
│              │             │             │                     │
│              ▼             ▼             ▼                     │
│       ┌──────────┐  ┌──────────┐  ┌──────────┐                │
│       │  Dashboard│  │ Alert    │  │ Report   │                │
│       │ (可视化)  │  │ (告警)   │  │ (报告)   │                │
│       └──────────┘  └──────────┘  └──────────┘                │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 核心组件

#### 2.2.1 Health Check Scheduler (调度器)

```python
class HealthCheckScheduler:
    """健康检查调度器
    
    功能:
    - 每10分钟触发一次健康检查周期
    - 管理检查任务队列
    - 处理检查超时和重试
    """
    
    CHECK_INTERVAL = 600  # 10分钟(秒)
    
    def __init__(self):
        self.experts = ['蛛网', '码匠', '灵感']
        self.checkers = {
            '蛛网': ZHUWANGChecker(),
            '码匠': MAJIANGChecker(),
            '灵感': LINGGANChecker()
        }
```

#### 2.2.2 Expert Health Checkers (专家健康检查器)

每个专家有独立的检查器，监控领域特定的指标。

#### 2.2.3 Health State Aggregator (状态聚合器)

聚合所有专家的健康状态，计算整体系统健康度。

#### 2.2.4 Dashboard (监控面板)

可视化展示各专家健康状态。

---

## 3. 详细设计

### 3.1 监控指标体系

#### 3.1.1 🕸️ 蛛网监控指标

| 指标名称 | 类型 | 数据来源 | 检查方式 | 告警阈值 |
|----------|------|----------|----------|----------|
| `process_alive` | 布尔 | PID文件 | 检查进程存在 | 进程不存在 |
| `recent_activity` | 时间戳 | memory/目录 | 最新文件修改时间 | >30分钟无活动 |
| `task_progress` | 百分比 | 任务日志 | 计算完成率 | <50%进度 |
| `output_freshness` | 时间戳 | outputs/目录 | 检查输出文件时间 | >2小时无输出 |
| `error_rate` | 百分比 | 错误日志 | 统计错误频率 | >10% |

#### 3.1.2 ⚡ 码匠监控指标

| 指标名称 | 类型 | 数据来源 | 检查方式 | 告警阈值 |
|----------|------|----------|----------|----------|
| `git_activity` | 时间戳 | .git/ | 最新提交时间 | >2小时无提交 |
| `code_quality_score` | 数值 | 静态分析 | pylint/mypy评分 | <7.0 |
| `test_pass_rate` | 百分比 | 测试结果 | 通过/总数 | <80% |
| `pending_reviews` | 计数 | 代码审查队列 | 待审查数量 | >5个 |
| `build_status` | 枚举 | CI/CD | 最新构建状态 | failed |

#### 3.1.3 💡 灵感监控指标

| 指标名称 | 类型 | 数据来源 | 检查方式 | 告警阈值 |
|----------|------|----------|----------|----------|
| `document_output` | 计数 | outputs/目录 | 今日文档数 | <1篇 |
| `research_completeness` | 百分比 | 研究任务 | 完成度评估 | <60% |
| `idea_generation_rate` | 数值 | 创意记录 | 每周创意数 | <3个 |
| `knowledge_update_freq` | 时间戳 | MEMORY.md | 最后更新时间 | >7天 |
| `collaboration_score` | 数值 | 协作记录 | 跨Agent协作次数 | <2次/周 |

### 3.2 健康评分算法

#### 3.2.1 单个指标评分

```python
def calculate_metric_score(metric_value, metric_config) -> float:
    """计算单个指标的健康分数
    
    Args:
        metric_value: 指标当前值
        metric_config: 指标配置（包含阈值）
    
    Returns:
        float: 0.0 ~ 1.0 的健康分数
    """
    if metric_config['type'] == 'boolean':
        return 1.0 if metric_value else 0.0
    
    elif metric_config['type'] == 'timestamp':
        # 计算距离现在的时间差
        elapsed = now - metric_value
        if elapsed < metric_config['warning_threshold']:
            return 1.0
        elif elapsed < metric_config['critical_threshold']:
            return 0.5
        else:
            return 0.0
    
    elif metric_config['type'] == 'percentage':
        return min(1.0, metric_value / metric_config['target'])
    
    elif metric_config['type'] == 'numeric':
        return min(1.0, metric_value / metric_config['target'])
```

#### 3.2.2 专家整体健康度

```python
def calculate_expert_health(expert_name: str, metrics: dict) -> dict:
    """计算专家整体健康度
    
    采用加权平均算法，关键指标权重更高
    """
    weights = EXPERT_WEIGHTS[expert_name]
    
    total_score = 0
    total_weight = 0
    
    for metric_name, score in metrics.items():
        weight = weights.get(metric_name, 1.0)
        total_score += score * weight
        total_weight += weight
    
    health_score = total_score / total_weight if total_weight > 0 else 0
    
    # 确定健康等级
    if health_score >= 0.8:
        status = 'healthy'
    elif health_score >= 0.5:
        status = 'warning'
    else:
        status = 'critical'
    
    return {
        'expert': expert_name,
        'score': health_score,
        'status': status,
        'metrics': metrics,
        'checked_at': datetime.now()
    }
```

#### 3.2.3 系统整体健康度

```python
def calculate_system_health(expert_healths: dict) -> dict:
    """计算系统整体健康度"""
    scores = [h['score'] for h in expert_healths.values()]
    
    system_score = sum(scores) / len(scores)
    
    # 确定整体状态
    critical_count = sum(1 for h in expert_healths.values() if h['status'] == 'critical')
    warning_count = sum(1 for h in expert_healths.values() if h['status'] == 'warning')
    
    if critical_count > 0:
        system_status = 'critical'
    elif warning_count > 0:
        system_status = 'warning'
    else:
        system_status = 'healthy'
    
    return {
        'score': system_score,
        'status': system_status,
        'experts': expert_healths,
        'summary': {
            'healthy': sum(1 for h in expert_healths.values() if h['status'] == 'healthy'),
            'warning': warning_count,
            'critical': critical_count
        }
    }
```

### 3.3 告警策略

#### 3.3.1 告警等级

| 等级 | 触发条件 | 响应时间 | 通知方式 |
|------|----------|----------|----------|
| **CRITICAL** | 专家健康度 < 0.5 或进程死亡 | 立即 | 飞书即时消息 + 日志 |
| **WARNING** | 专家健康度 0.5~0.8 或指标异常 | 5分钟内 | 飞书消息 + Dashboard |
| **INFO** | 系统状态变化或定期报告 | 下次检查 | Dashboard更新 |

#### 3.3.2 告警抑制

```python
class AlertManager:
    """告警管理器 - 防止告警风暴"""
    
    def __init__(self):
        self.alert_cooldown = 300  # 5分钟冷却期
        self.last_alerts = {}  # 记录上次告警时间
    
    def should_alert(self, expert: str, level: str) -> bool:
        """判断是否应该发送告警"""
        key = f"{expert}:{level}"
        last_time = self.last_alerts.get(key)
        
        if last_time is None:
            return True
        
        elapsed = (datetime.now() - last_time).total_seconds()
        return elapsed > self.alert_cooldown
```

---

## 4. 数据模型

### 4.1 健康状态存储

```json
{
  "version": "1.0",
  "last_check": "2026-03-12T19:30:00+08:00",
  "system_health": {
    "score": 0.85,
    "status": "healthy"
  },
  "experts": {
    "蛛网": {
      "score": 0.92,
      "status": "healthy",
      "checked_at": "2026-03-12T19:30:00+08:00",
      "metrics": {
        "process_alive": {
          "value": true,
          "score": 1.0,
          "last_update": "2026-03-12T14:00:00+08:00"
        },
        "recent_activity": {
          "value": "2026-03-12T19:15:00+08:00",
          "score": 1.0,
          "minutes_ago": 15
        },
        "task_progress": {
          "value": 0.75,
          "score": 1.0,
          "current_task": "Phase 1 设计文档"
        },
        "output_freshness": {
          "value": "2026-03-12T19:00:00+08:00",
          "score": 1.0,
          "hours_ago": 0.5
        }
      }
    },
    "码匠": {
      "score": 0.78,
      "status": "warning",
      "checked_at": "2026-03-12T19:30:00+08:00",
      "metrics": {
        "git_activity": {
          "value": "2026-03-12T16:00:00+08:00",
          "score": 0.5,
          "hours_ago": 3.5
        },
        "code_quality_score": {
          "value": 7.2,
          "score": 1.0
        },
        "test_pass_rate": {
          "value": 0.85,
          "score": 1.0
        }
      },
      "warnings": ["git_activity: 超过3小时无提交"]
    },
    "灵感": {
      "score": 0.88,
      "status": "healthy",
      "checked_at": "2026-03-12T19:30:00+08:00",
      "metrics": {
        "document_output": {
          "value": 2,
          "score": 1.0
        },
        "research_completeness": {
          "value": 0.9,
          "score": 1.0
        }
      }
    }
  },
  "alerts": [],
  "history": [
    {
      "timestamp": "2026-03-12T19:20:00+08:00",
      "system_score": 0.83,
      "events": ["码匠 git_activity 告警"]
    }
  ]
}
```

---

## 5. 接口设计

### 5.1 Python API

```python
# 核心接口
class ExpertHealthMonitor:
    """专家健康监控器"""
    
    def check_expert(self, expert_name: str) -> dict:
        """检查单个专家健康状态"""
        pass
    
    def check_all(self) -> dict:
        """检查所有专家健康状态"""
        pass
    
    def get_health_history(self, expert_name: str, hours: int = 24) -> list:
        """获取健康历史记录"""
        pass
    
    def get_dashboard_data(self) -> dict:
        """获取Dashboard展示数据"""
        pass
```

### 5.2 CLI接口

```bash
# 检查所有专家
python -m agents.monitoring check-all

# 检查单个专家
python -m agents.monitoring check --expert 蛛网

# 启动监控服务（后台运行）
python -m agents.monitoring serve --interval 600

# 生成健康报告
python -m agents.monitoring report --format markdown

# 查看Dashboard
python -m agents.monitoring dashboard --serve
```

---

## 6. 集成方案

### 6.1 与HEARTBEAT.md集成

```markdown
# HEARTBEAT.md - 更新

## 🩺 健康检查 (新增)

### 自动检查
- [x] 专家健康状态监控 (每10分钟)
- [x] 系统整体健康度评估
- [x] 异常告警推送

### 检查命令
```bash
python agents/monitoring/dashboard.py --quick-check
```

### 告警响应
- CRITICAL: 立即通知奇妙果仁
- WARNING: 记录到下次定时检查
```

### 6.2 与飞书集成

```python
# 告警通知
async def send_feishu_alert(expert: str, level: str, message: str):
    """发送飞书告警"""
    notification = {
        "title": f"🚨 {level} - {expert} 健康告警",
        "content": message,
        "priority": "high" if level == "CRITICAL" else "normal"
    }
    await feishu_bot.send(notification)
```

---

## 7. 测试计划

### 7.1 单元测试

```python
# test_health_monitor.py
class TestHealthMonitor:
    def test_calculate_metric_score(self):
        # 测试指标评分算法
        pass
    
    def test_expert_health_calculation(self):
        # 测试专家健康度计算
        pass
    
    def test_alert_threshold(self):
        # 测试告警阈值
        pass
```

### 7.2 集成测试

- [ ] 完整检查周期测试
- [ ] 告警触发测试
- [ ] Dashboard数据更新测试
- [ ] 与飞书集成测试

### 7.3 压力测试

- [ ] 连续运行24小时稳定性
- [ ] 大量指标数据处理
- [ ] 并发检查测试

---

## 8. 部署方案

### 8.1 本地开发

```bash
# 安装依赖
pip install -r agents/monitoring/requirements.txt

# 运行检查
python agents/monitoring/expert_health_monitor.py --check

# 启动Dashboard
python agents/monitoring/dashboard.py --serve --port 8080
```

### 8.2 生产部署

```bash
# 使用systemd/cron定时执行
crontab -e
*/10 * * * * cd ~/.openclaw/workspace && python agents/monitoring/expert_health_monitor.py --check --notify
```

---

## 9. 风险评估

| 风险 | 可能性 | 影响 | 缓解措施 |
|------|--------|------|----------|
| 检查过于频繁消耗资源 | 低 | 中 | 可配置检查间隔，默认10分钟 |
| 误报过多 | 中 | 低 | 告警冷却期，阈值调优 |
| 监控自身故障 | 低 | 高 | 自监控机制，看门狗 |
| 数据存储膨胀 | 低 | 中 | 历史数据自动清理 |

---

## 10. 里程碑

| 日期 | 任务 | 状态 |
|------|------|------|
| 03-12 | 需求分析与设计 | ✅ 已完成 |
| 03-13 | 监控指标定义 | ⏳ 待开始 |
| 03-14 | 核心模块开发 | ⏳ 待开始 |
| 03-15 | Dashboard开发 | ⏳ 待开始 |
| 03-16 | 集成测试 | ⏳ 待开始 |
| 03-17 | 文档编写 | ⏳ 待开始 |
| 03-18 | Phase 1交付 | ⏳ 待开始 |

---

## 附录

### A. 参考文档

- 竞品分析: `notes/other-20260311-果仁Agent架构对比与融合建议.md`
- 项目计划: `projects/agent-fusion-v2.0/PROJECT_PLAN.md`

### B. 相关文件

- 核心模块: `agents/monitoring/expert_health_monitor.py`
- Dashboard: `agents/monitoring/dashboard.py`
- 状态存储: `agents/monitoring/health_state.json`

---

_设计文档完成 ✅_  
_🕸️ 蛛网 - 在信息的海洋中，我是那张精准的网。_
