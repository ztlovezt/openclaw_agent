"""
事件触发即时通知集成 - 飞书消息发送
文件: agents/event_triggers/feishu_notifier.py
"""

import os
import sys
import json
from datetime import datetime

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from event_triggers.smart_notifier import SmartNotifier, UrgencyLevel


class FeishuEventNotifier:
    """飞书事件通知器 - 与 OpenClaw 集成"""
    
    def __init__(self):
        self.notifier = SmartNotifier()
        # 彤哥的用户ID
        self.target_user = "user:ou_9df633c624b84d8748c7f60d51ef793d"
    
    def check_and_notify(self, file_path: str = None) -> dict:
        """
        检查并发送通知
        
        Args:
            file_path: 指定文件路径，为None则扫描今日文件
        """
        results = {
            "checked_at": datetime.now().isoformat(),
            "triggers_found": 0,
            "critical_triggers": 0,
            "notifications_sent": 0,
            "messages": []
        }
        
        # 扫描触发器
        if file_path:
            triggers = self.notifier.scan_file_for_triggers(file_path)
        else:
            triggers = self.notifier.scan_recent_memory_files(days=1)
        
        # 过滤新触发器
        new_triggers = self.notifier.filter_new_triggers(triggers)
        
        results["triggers_found"] = len(triggers)
        results["new_triggers"] = len(new_triggers)
        
        # 处理关键触发器（CRITICAL 级别 - [紧急]标记）
        critical_triggers = [t for t in new_triggers 
                           if t.urgency_level == UrgencyLevel.CRITICAL]
        
        results["critical_triggers"] = len(critical_triggers)
        
        for trigger in critical_triggers:
            message = self._format_feishu_message(trigger)
            results["messages"].append({
                "type": trigger.trigger_type,
                "level": trigger.urgency_level.value,
                "content_preview": trigger.content[:100]
            })
            results["notifications_sent"] += 1
        
        # 记录到日志（所有触发器）
        log_entries = []
        for trigger in new_triggers:
            entry = {
                "trigger_id": trigger.trigger_id,
                "type": trigger.trigger_type,
                "level": trigger.urgency_level.value,
                "source": trigger.source_file,
                "detected_at": trigger.detected_at.isoformat(),
                "notified": trigger.urgency_level == UrgencyLevel.CRITICAL
            }
            log_entries.append(entry)
        
        # 保存日志
        if log_entries:
            self._append_to_log(log_entries)
        
        return results
    
    def _format_feishu_message(self, trigger) -> str:
        """格式化飞书消息"""
        file_name = os.path.basename(trigger.source_file)
        
        emoji_map = {
            "urgent_tag": "🚨",
            "keyword": "⚠️",
            "important_info": "📌"
        }
        
        emoji = emoji_map.get(trigger.trigger_type, "📌")
        
        message = f"""{emoji} 智能事件触发通知

**来源**: {file_name}
**时间**: {trigger.detected_at.strftime('%H:%M:%S')}
**类型**: {trigger.trigger_type}

**内容**:
{trigger.content[:250]}

---
_自动检测系统_ | _OpenClaw Agent_
"""
        return message
    
    def _append_to_log(self, entries: list):
        """追加到日志文件"""
        log_file = os.path.expanduser("~/.openclaw/workspace/agents/event_triggers/notification_log.json")
        
        existing = []
        if os.path.exists(log_file):
            try:
                with open(log_file, 'r', encoding='utf-8') as f:
                    existing = json.load(f)
            except:
                pass
        
        existing.extend(entries)
        
        # 只保留最近100条
        existing = existing[-100:]
        
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        with open(log_file, 'w', encoding='utf-8') as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
    
    def get_pending_notifications(self) -> list:
        """获取待发送的通知（用于定时任务汇总）"""
        log_file = os.path.expanduser("~/.openclaw/workspace/agents/event_triggers/notification_log.json")
        
        if not os.path.exists(log_file):
            return []
        
        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                entries = json.load(f)
            
            # 返回未通知的高优先级条目
            pending = [e for e in entries if not e.get('notified') 
                      and e.get('level') in ['high', 'medium']]
            return pending
        except:
            return []


def main():
    """CLI入口"""
    import argparse
    import sys
    
    # 设置 stdout 编码为 utf-8
    sys.stdout.reconfigure(encoding='utf-8')
    
    parser = argparse.ArgumentParser(description='事件触发通知系统')
    parser.add_argument('--check', '-c', help='检查指定文件')
    parser.add_argument('--scan', '-s', action='store_true', help='扫描今日文件')
    parser.add_argument('--pending', '-p', action='store_true', help='查看待发送通知')
    
    args = parser.parse_args()
    
    notifier = FeishuEventNotifier()
    
    if args.check:
        result = notifier.check_and_notify(args.check)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif args.scan:
        result = notifier.check_and_notify()
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif args.pending:
        pending = notifier.get_pending_notifications()
        print(f"待发送通知: {len(pending)} 条")
        for p in pending[-5:]:
            print(f"  [{p['level']}] {p['type']} - {p['source']}")
    else:
        # 默认检查今日文件
        result = notifier.check_and_notify()
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
