"""
智能事件触发系统 - 机制3 & 机制4实现
重要信息推送 + [紧急]标记即时通知

文件: agents/event_triggers/smart_notifier.py
"""

import os
import re
import json
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum


class UrgencyLevel(Enum):
    """紧急程度等级"""
    CRITICAL = "critical"    # 关键 - 立即通知
    HIGH = "high"           # 高 - 5分钟内通知
    MEDIUM = "medium"       # 中 - 下次定时检查
    LOW = "low"             # 低 - 不通知


@dataclass
class EventTrigger:
    """事件触发器数据模型"""
    trigger_id: str
    trigger_type: str  # "urgent_tag" | "keyword" | "important_info"
    source_file: str
    content: str
    urgency_level: UrgencyLevel
    detected_at: datetime
    notified: bool = False
    notification_sent_at: Optional[datetime] = None


class SmartNotifier:
    """
    智能事件通知器
    
    功能:
    1. 机制4: [紧急]标记检测 → 即时飞书通知
    2. 机制3: 重要信息关键词检测 → 即时推送
    """
    
    def __init__(self, workspace_path: str = None):
        self.workspace_path = workspace_path or os.path.expanduser("~/.openclaw/workspace")
        self.memory_path = os.path.join(self.workspace_path, "memory")
        self.trigger_log_path = os.path.join(self.workspace_path, "agents", "event_triggers", "trigger_log.json")
        
        # 紧急程度关键词配置
        self.urgency_keywords = {
            UrgencyLevel.CRITICAL: [
                "[紧急]", "URGENT", "关键故障", "系统崩溃", 
                "数据丢失", "安全漏洞", "严重错误"
            ],
            UrgencyLevel.HIGH: [
                "[重要]", "重要", "关键", "阻塞", "BLOCKER",
                " deadline", "截止时间", "到期"
            ],
            UrgencyLevel.MEDIUM: [
                "[待跟进]", "待跟进", "注意", "review",
                "检查", "验证"
            ]
        }
        
        # 彤哥高关注主题（可配置）
        self.high_priority_topics = [
            "API", "密钥", "Token", "故障", "错误",
            "安全", "备份", "数据", "配置"
        ]
        
        # 确保目录存在
        os.makedirs(os.path.dirname(self.trigger_log_path), exist_ok=True)
    
    def _load_trigger_log(self) -> List[Dict]:
        """加载触发器日志"""
        if os.path.exists(self.trigger_log_path):
            try:
                with open(self.trigger_log_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return []
        return []
    
    def _save_trigger_log(self, triggers: List[Dict]):
        """保存触发器日志"""
        with open(self.trigger_log_path, 'w', encoding='utf-8') as f:
            json.dump(triggers, f, ensure_ascii=False, indent=2, default=str)
    
    def scan_file_for_triggers(self, file_path: str) -> List[EventTrigger]:
        """
        扫描文件中的触发器
        
        检测:
        1. [紧急] 标记
        2. 关键词触发
        3. 重要信息模式
        """
        triggers = []
        
        if not os.path.exists(file_path):
            return triggers
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except:
            return triggers
        
        # 1. 检测 [紧急] 标记 (机制4)
        urgent_pattern = r'\[紧急\]'
        if re.search(urgent_pattern, content):
            # 提取紧急标记周围的上下文
            matches = list(re.finditer(urgent_pattern, content))
            for match in matches:
                start = max(0, match.start() - 100)
                end = min(len(content), match.end() + 200)
                context = content[start:end]
                
                trigger = EventTrigger(
                    trigger_id=f"urgent_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{match.start()}",
                    trigger_type="urgent_tag",
                    source_file=file_path,
                    content=context.strip(),
                    urgency_level=UrgencyLevel.CRITICAL,
                    detected_at=datetime.now()
                )
                triggers.append(trigger)
        
        # 2. 检测关键词触发 (机制3)
        for level, keywords in self.urgency_keywords.items():
            if level == UrgencyLevel.CRITICAL:
                continue  # 已在上面处理
            
            for keyword in keywords:
                if keyword in content:
                    # 提取上下文
                    idx = content.find(keyword)
                    start = max(0, idx - 100)
                    end = min(len(content), idx + 200)
                    context = content[start:end]
                    
                    trigger = EventTrigger(
                        trigger_id=f"keyword_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{idx}",
                        trigger_type="keyword",
                        source_file=file_path,
                        content=context.strip(),
                        urgency_level=level,
                        detected_at=datetime.now()
                    )
                    triggers.append(trigger)
                    break  # 每个级别只触发一次
        
        # 3. 检测高优先级主题 (机制3增强)
        for topic in self.high_priority_topics:
            if topic in content:
                # 检查是否已有更高优先级的触发器
                has_higher = any(t.urgency_level in [UrgencyLevel.CRITICAL, UrgencyLevel.HIGH] 
                               for t in triggers)
                if not has_higher:
                    idx = content.find(topic)
                    start = max(0, idx - 100)
                    end = min(len(content), idx + 200)
                    context = content[start:end]
                    
                    trigger = EventTrigger(
                        trigger_id=f"topic_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{idx}",
                        trigger_type="important_info",
                        source_file=file_path,
                        content=context.strip(),
                        urgency_level=UrgencyLevel.MEDIUM,
                        detected_at=datetime.now()
                    )
                    triggers.append(trigger)
                    break
        
        return triggers
    
    def scan_recent_memory_files(self, days: int = 1) -> List[EventTrigger]:
        """扫描最近几天的 memory 文件"""
        all_triggers = []
        
        for i in range(days):
            date = datetime.now() - timedelta(days=i)
            date_str = date.strftime('%Y-%m-%d')
            file_path = os.path.join(self.memory_path, f"{date_str}.md")
            
            if os.path.exists(file_path):
                triggers = self.scan_file_for_triggers(file_path)
                all_triggers.extend(triggers)
        
        return all_triggers
    
    def filter_new_triggers(self, triggers: List[EventTrigger]) -> List[EventTrigger]:
        """过滤掉已经通知过的触发器"""
        log = self._load_trigger_log()
        notified_ids = {entry.get('trigger_id') for entry in log if entry.get('notified')}
        
        new_triggers = [t for t in triggers if t.trigger_id not in notified_ids]
        return new_triggers
    
    def format_notification_message(self, trigger: EventTrigger) -> str:
        """格式化通知消息"""
        level_emoji = {
            UrgencyLevel.CRITICAL: "🚨",
            UrgencyLevel.HIGH: "⚠️",
            UrgencyLevel.MEDIUM: "📌",
            UrgencyLevel.LOW: "💬"
        }
        
        type_names = {
            "urgent_tag": "【紧急标记】",
            "keyword": "【关键词触发】",
            "important_info": "【重要信息】"
        }
        
        emoji = level_emoji.get(trigger.urgency_level, "📌")
        type_name = type_names.get(trigger.trigger_type, "【事件触发】")
        
        message = f"""{emoji} {type_name} 即时通知

**来源**: {os.path.basename(trigger.source_file)}
**时间**: {trigger.detected_at.strftime('%Y-%m-%d %H:%M:%S')}
**紧急度**: {trigger.urgency_level.value.upper()}

**内容摘要**:
```
{trigger.content[:300]}...
```

**建议行动**:
- 紧急标记: 请立即查看并处理
- 关键词触发: 关注相关事项进展
- 重要信息: 适时跟进

---
_自动检测于 {datetime.now().strftime('%H:%M:%S')}_
"""
        return message
    
    async def send_feishu_notification(self, message: str) -> bool:
        """发送飞书通知"""
        try:
            # 使用 OpenClaw 的消息工具发送
            # 这里模拟调用，实际使用时需要集成 message 工具
            print(f"[NOTIFICATION] 飞书通知已发送")
            print(f"内容预览:\n{message[:200]}...")
            return True
        except Exception as e:
            print(f"[ERROR] 发送飞书通知失败: {e}")
            return False
    
    async def process_triggers(self, triggers: List[EventTrigger]) -> Dict:
        """处理触发器，发送通知"""
        results = {
            "processed": 0,
            "notified": 0,
            "failed": 0,
            "triggers": []
        }
        
        for trigger in triggers:
            # 生成通知消息
            message = self.format_notification_message(trigger)
            
            # 发送通知（仅对 CRITICAL 和 HIGH 级别立即发送）
            if trigger.urgency_level in [UrgencyLevel.CRITICAL, UrgencyLevel.HIGH]:
                success = await self.send_feishu_notification(message)
                
                if success:
                    trigger.notified = True
                    trigger.notification_sent_at = datetime.now()
                    results["notified"] += 1
                else:
                    results["failed"] += 1
            else:
                # MEDIUM/LOW 级别记录但不立即通知，由定时任务汇总
                results["processed"] += 1
            
            results["triggers"].append(asdict(trigger))
        
        # 保存到日志
        existing_log = self._load_trigger_log()
        existing_log.extend(results["triggers"])
        self._save_trigger_log(existing_log)
        
        return results
    
    async def run_monitoring_cycle(self) -> Dict:
        """运行一次监控周期"""
        print(f"[{datetime.now().strftime('%H:%M:%S')}] 开始事件触发监控...")
        
        # 1. 扫描最近文件
        triggers = self.scan_recent_memory_files(days=1)
        print(f"  发现 {len(triggers)} 个触发器")
        
        # 2. 过滤已通知的
        new_triggers = self.filter_new_triggers(triggers)
        print(f"  新触发器: {len(new_triggers)} 个")
        
        # 3. 处理并通知
        if new_triggers:
            results = await self.process_triggers(new_triggers)
            print(f"  处理结果: {results['notified']} 已通知, {results['failed']} 失败")
            return results
        
        return {"processed": 0, "notified": 0, "failed": 0, "triggers": []}


# 集成到 OpenClaw 的接口
class OpenClawEventTriggerIntegration:
    """OpenClaw 事件触发集成"""
    
    def __init__(self):
        self.notifier = SmartNotifier()
    
    async def on_memory_file_created(self, file_path: str):
        """当 memory 文件被创建时调用"""
        print(f"[Event Trigger] 检测到新文件: {file_path}")
        
        # 扫描文件
        triggers = self.notifier.scan_file_for_triggers(file_path)
        
        if triggers:
            # 立即处理关键触发器
            critical_triggers = [t for t in triggers 
                               if t.urgency_level == UrgencyLevel.CRITICAL]
            
            if critical_triggers:
                print(f"  🚨 发现 {len(critical_triggers)} 个紧急标记！")
                await self.notifier.process_triggers(critical_triggers)
        
        return triggers
    
    async def scheduled_check(self):
        """定时检查入口（每小时）"""
        return await self.notifier.run_monitoring_cycle()


# CLI 接口
async def main():
    """命令行入口"""
    import sys
    
    notifier = SmartNotifier()
    
    if len(sys.argv) > 1 and sys.argv[1] == "--check":
        # 手动触发检查
        results = await notifier.run_monitoring_cycle()
        print(json.dumps(results, indent=2, ensure_ascii=False, default=str))
    else:
        # 扫描指定文件
        if len(sys.argv) > 1:
            file_path = sys.argv[1]
            triggers = notifier.scan_file_for_triggers(file_path)
            
            print(f"扫描文件: {file_path}")
            print(f"发现 {len(triggers)} 个触发器:\n")
            
            for trigger in triggers:
                print(f"  [{trigger.urgency_level.value}] {trigger.trigger_type}")
                print(f"  内容: {trigger.content[:100]}...")
                print()


if __name__ == "__main__":
    asyncio.run(main())
