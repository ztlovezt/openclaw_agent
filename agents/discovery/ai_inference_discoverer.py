"""
AI主动推理引擎 - 智能发现潜在任务

通过模式识别主动发现任务：
- 连续3天无记录 → 主动询问
- 关键词触发: [待跟进] → 自动提醒
- Git提交 → 触发代码审查
- 文件堆积 → 触发整理建议
"""

import logging
import re
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from pathlib import Path

from models import (
    Event, EventSource, PriorityLevel, TaskType, Task,
    DiscoveryContext, AnalysisResult
)


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AIInferenceDiscoverer:
    """
    AI主动推理引擎
    
    不依赖外部事件触发，而是主动分析当前状态和历史数据，
    发现潜在任务并生成事件。
    
    核心功能：
    1. 工作模式识别 - 检测用户工作习惯变化
    2. 堆积检测 - 发现待处理事项堆积
    3. 上下文推断 - 基于当前上下文推断潜在任务
    4. 智能提醒 - 基于时间/状态触发提醒
    
    Attributes:
        context: 发现上下文
        inference_rules: 推理规则列表
        event_callback: 事件回调
        last_inference_time: 上次推理时间
        inference_interval: 推理间隔(分钟)
    """
    
    # 关键词触发规则
    KEYWORD_RULES = {
        # 待办关键词 → 自动提醒
        r"待[办做]|TODO|todo|to do": {
            "task_type": TaskType.MAINTENANCE,
            "priority": 60,
            "description": "检测到待办事项"
        },
        # 跟进关键词 → 高优先级
        r"待跟进|跟进|follow.?up": {
            "task_type": TaskType.MAINTENANCE,
            "priority": 75,
            "description": "检测到待跟进事项"
        },
        # 紧急关键词 → 紧急优先级
        r"紧急|urgent|asap|尽快|马上": {
            "task_type": TaskType.UNKNOWN,
            "priority": 90,
            "description": "检测到紧急事项"
        },
        # Bug/问题关键词
        r"bug|问题|报错|error|fix": {
            "task_type": TaskType.BUG_FIX,
            "priority": 80,
            "description": "检测到潜在Bug需要修复"
        },
        # 重构关键词
        r"重构|refactor|优化|optimize": {
            "task_type": TaskType.REFACTOR,
            "priority": 50,
            "description": "检测到重构需求"
        },
        # 文档关键词
        r"文档|doc|documentation|说明": {
            "task_type": TaskType.DOC,
            "priority": 45,
            "description": "检测到文档需求"
        },
    }
    
    # 工作模式阈值
    PATTERN_THRESHOLDS = {
        "inactive_days": 3,           # 多少天无活动视为不活跃
        "file_accumulation": 10,      # 文件堆积阈值
        "commit_accumulation": 5,     # 提交堆积阈值
        "pending_review_hours": 24,   # 待审查超时(小时)
        "reminder_interval_hours": 24 # 提醒间隔(小时)
    }
    
    def __init__(
        self,
        context: Optional[DiscoveryContext] = None,
        inference_interval: int = 30,
        thresholds: Optional[Dict[str, int]] = None
    ):
        """
        初始化AI推理引擎
        
        Args:
            context: 发现上下文
            inference_interval: 推理间隔(分钟)
            thresholds: 自定义阈值配置
        """
        self.context = context or DiscoveryContext()
        self.inference_interval = inference_interval
        self.thresholds = {**self.PATTERN_THRESHOLDS, **(thresholds or {})}
        
        self.event_callback: Optional[Callable[[Event], None]] = None
        self.last_inference_time: Optional[datetime] = None
        self._inference_history: List[Dict[str, Any]] = []
        
        # 跟踪已触发的事件，避免重复
        self._triggered_events: Set[str] = set()
        
        logger.info("AI主动推理引擎初始化完成")
    
    def on_event(self, callback: Callable[[Event], None]) -> None:
        """
        设置事件回调函数
        
        Args:
            callback: 回调函数
        """
        self.event_callback = callback
    
    def update_context(self, context: DiscoveryContext) -> None:
        """
        更新发现上下文
        
        Args:
            context: 新的上下文
        """
        self.context = context
    
    async def run_inference(self) -> List[Event]:
        """
        执行推理，发现潜在任务
        
        Returns:
            发现的事件列表
        """
        now = datetime.now()
        
        # 检查推理间隔
        if self.last_inference_time:
            elapsed = (now - self.last_inference_time).total_seconds() / 60
            if elapsed < self.inference_interval:
                return []
        
        self.last_inference_time = now
        discovered_events = []
        
        # 执行各种推理
        inference_methods = [
            self._infer_from_inactivity,
            self._infer_from_file_accumulation,
            self._infer_from_keyword_triggers,
            self._infer_from_git_commits,
            self._infer_from_pending_tasks,
            self._infer_from_time_patterns,
        ]
        
        for method in inference_methods:
            try:
                events = method()
                discovered_events.extend(events)
            except Exception as e:
                logger.error(f"推理方法 {method.__name__} 执行失败: {e}")
        
        # 发送事件
        for event in discovered_events:
            if self.event_callback:
                self.event_callback(event)
        
        # 记录推理历史
        self._inference_history.append({
            "timestamp": now,
            "events_count": len(discovered_events),
            "event_types": [e.event_type for e in discovered_events]
        })
        
        logger.info(f"AI推理完成，发现 {len(discovered_events)} 个潜在任务")
        return discovered_events
    
    def _infer_from_inactivity(self) -> List[Event]:
        """
        基于不活跃状态推理
        
        检测连续X天无活动，主动询问
        
        Returns:
            事件列表
        """
        events = []
        
        # 检查最后活动时间
        if not self.context.recent_events:
            return events
        
        last_event_time = max(
            e.timestamp for e in self.context.recent_events
        )
        
        inactive_days = (datetime.now() - last_event_time).days
        
        if inactive_days >= self.thresholds["inactive_days"]:
            # 生成唯一标识避免重复触发
            event_key = f"inactivity_{inactive_days}_{last_event_time.date()}"
            
            if event_key not in self._triggered_events:
                self._triggered_events.add(event_key)
                
                event = Event(
                    source=EventSource.AI_INFERENCE,
                    event_type="inactivity_detected",
                    payload={
                        "inactive_days": inactive_days,
                        "last_activity": last_event_time.isoformat(),
                        "suggestion": "检测到连续多日无活动，是否需要协助？"
                    },
                    priority_hint=PriorityLevel.MEDIUM
                )
                events.append(event)
                logger.info(f"检测到不活跃状态: {inactive_days} 天")
        
        return events
    
    def _infer_from_file_accumulation(self) -> List[Event]:
        """
        基于文件堆积推理
        
        检测workspace中未处理的文件堆积
        
        Returns:
            事件列表
        """
        events = []
        
        workspace = self.context.workspace_path
        if not workspace:
            return events
        
        workspace_path = Path(workspace)
        if not workspace_path.exists():
            return events
        
        # 统计未处理文件
        unprocessed_files = []
        
        # 检查临时文件夹
        temp_dirs = ["tmp", "temp", ".temp", "downloads"]
        for temp_dir in temp_dirs:
            temp_path = workspace_path / temp_dir
            if temp_path.exists():
                files = list(temp_path.glob("*"))
                if len(files) > self.thresholds["file_accumulation"]:
                    unprocessed_files.extend(files)
        
        # 检查未分类下载
        downloads_path = workspace_path / "downloads"
        if downloads_path.exists():
            recent_files = [
                f for f in downloads_path.glob("*")
                if f.is_file() and
                (datetime.now() - datetime.fromtimestamp(f.stat().st_mtime)).days < 7
            ]
            if len(recent_files) > 5:
                unprocessed_files.extend(recent_files)
        
        if len(unprocessed_files) > self.thresholds["file_accumulation"]:
            event_key = f"file_accumulation_{len(unprocessed_files)}_{datetime.now().date()}"
            
            if event_key not in self._triggered_events:
                self._triggered_events.add(event_key)
                
                event = Event(
                    source=EventSource.AI_INFERENCE,
                    event_type="file_accumulation_detected",
                    payload={
                        "accumulated_files": len(unprocessed_files),
                        "suggestion": f"检测到 {len(unprocessed_files)} 个文件待整理",
                        "action": "建议整理临时文件和下载内容"
                    },
                    priority_hint=PriorityLevel.LOW
                )
                events.append(event)
                logger.info(f"检测到文件堆积: {len(unprocessed_files)} 个文件")
        
        return events
    
    def _infer_from_keyword_triggers(self) -> List[Event]:
        """
        基于关键词触发推理
        
        在最近的文本内容中检测触发关键词
        
        Returns:
            事件列表
        """
        events = []
        
        # 收集待扫描的文本
        texts_to_scan = []
        
        # 从最近事件收集文本
        for event in self.context.recent_events[-20:]:  # 最近20个事件
            if "text" in event.payload:
                texts_to_scan.append(event.payload["text"])
            elif "content" in event.payload:
                texts_to_scan.append(str(event.payload["content"]))
        
        # 从活动任务收集
        for task in self.context.active_tasks:
            if task.description:
                texts_to_scan.append(task.description)
            if task.title:
                texts_to_scan.append(task.title)
        
        # 扫描关键词
        matched_rules = []
        for text in texts_to_scan:
            for pattern, rule in self.KEYWORD_RULES.items():
                if re.search(pattern, text, re.IGNORECASE):
                    matched_rules.append((pattern, rule, text))
        
        # 去重并生成事件
        seen_patterns = set()
        for pattern, rule, text in matched_rules:
            if pattern in seen_patterns:
                continue
            seen_patterns.add(pattern)
            
            event_key = f"keyword_{pattern}_{datetime.now().date()}"
            
            if event_key not in self._triggered_events:
                self._triggered_events.add(event_key)
                
                # 映射优先级
                priority = self._int_to_priority(rule.get("priority", 50))
                
                event = Event(
                    source=EventSource.AI_INFERENCE,
                    event_type="keyword_triggered",
                    payload={
                        "matched_pattern": pattern,
                        "matched_text": text[:200] if len(text) > 200 else text,
                        "suggested_task_type": rule.get("task_type").value if rule.get("task_type") else "unknown",
                        "description": rule.get("description", ""),
                        "suggested_priority": rule.get("priority", 50)
                    },
                    priority_hint=priority
                )
                events.append(event)
                logger.info(f"关键词触发: {pattern}")
        
        return events
    
    def _infer_from_git_commits(self) -> List[Event]:
        """
        基于Git提交推理
        
        检测到代码提交后，建议代码审查
        
        Returns:
            事件列表
        """
        events = []
        
        # 从最近事件中查找Git提交
        git_events = [
            e for e in self.context.recent_events
            if e.source == EventSource.GIT
        ]
        
        if not git_events:
            return events
        
        # 检查最近的提交是否需要审查
        recent_commits = git_events[-self.thresholds["commit_accumulation"]:]
        
        if len(recent_commits) >= self.thresholds["commit_accumulation"]:
            # 检查是否已经触发过
            last_commit_time = max(e.timestamp for e in recent_commits)
            event_key = f"git_review_{last_commit_time.date()}"
            
            if event_key not in self._triggered_events:
                self._triggered_events.add(event_key)
                
                # 分析提交内容
                commit_messages = []
                for e in recent_commits:
                    if "message" in e.payload:
                        commit_messages.append(e.payload["message"])
                    elif "commits" in e.payload:
                        commit_messages.extend(e.payload["commits"])
                
                # 检测是否需要特别关注
                needs_attention = any(
                    kw in " ".join(commit_messages).lower()
                    for kw in ["fix", "bug", "hotfix", "critical", "紧急", "修复"]
                )
                
                priority = PriorityLevel.HIGH if needs_attention else PriorityLevel.MEDIUM
                
                event = Event(
                    source=EventSource.AI_INFERENCE,
                    event_type="code_review_suggested",
                    payload={
                        "commit_count": len(recent_commits),
                        "recent_commits": commit_messages[-5:],
                        "needs_attention": needs_attention,
                        "suggestion": "检测到多次代码提交，建议进行代码审查"
                    },
                    priority_hint=priority
                )
                events.append(event)
                logger.info(f"建议代码审查: {len(recent_commits)} 次提交")
        
        return events
    
    def _infer_from_pending_tasks(self) -> List[Event]:
        """
        基于待处理任务推理
        
        检测长期未处理的任务
        
        Returns:
            事件列表
        """
        events = []
        
        now = datetime.now()
        stale_tasks = []
        
        for task in self.context.active_tasks:
            # 检查已调度但未开始的任务
            if task.scheduled_at and not task.started_at:
                hours_pending = (now - task.scheduled_at).total_seconds() / 3600
                
                if hours_pending > self.thresholds["pending_review_hours"]:
                    stale_tasks.append({
                        "task_id": task.id,
                        "task_title": task.title,
                        "hours_pending": hours_pending
                    })
        
        if stale_tasks:
            event_key = f"stale_tasks_{len(stale_tasks)}_{now.date()}"
            
            if event_key not in self._triggered_events:
                self._triggered_events.add(event_key)
                
                event = Event(
                    source=EventSource.AI_INFERENCE,
                    event_type="stale_tasks_detected",
                    payload={
                        "stale_task_count": len(stale_tasks),
                        "stale_tasks": stale_tasks,
                        "suggestion": f"检测到 {len(stale_tasks)} 个任务已超时未完成"
                    },
                    priority_hint=PriorityLevel.MEDIUM
                )
                events.append(event)
                logger.info(f"检测到超时任务: {len(stale_tasks)} 个")
        
        return events
    
    def _infer_from_time_patterns(self) -> List[Event]:
        """
        基于时间模式推理
        
        根据时间规律生成提醒(如每日总结、周报等)
        
        Returns:
            事件列表
        """
        events = []
        now = datetime.now()
        
        # 每日总结提醒 (18:00)
        if now.hour == 18 and now.minute < 30:
            event_key = f"daily_summary_{now.date()}"
            
            if event_key not in self._triggered_events:
                self._triggered_events.add(event_key)
                
                # 统计今日活动
                today_events = [
                    e for e in self.context.recent_events
                    if e.timestamp.date() == now.date()
                ]
                
                event = Event(
                    source=EventSource.AI_INFERENCE,
                    event_type="daily_summary_reminder",
                    payload={
                        "today_events_count": len(today_events),
                        "suggestion": "工作即将结束，是否需要生成今日总结？",
                        "action": "生成工作日报"
                    },
                    priority_hint=PriorityLevel.LOW
                )
                events.append(event)
        
        # 周五周报提醒
        if now.weekday() == 4 and now.hour == 17:  # 周五17点
            event_key = f"weekly_summary_{now.date()}"
            
            if event_key not in self._triggered_events:
                self._triggered_events.add(event_key)
                
                event = Event(
                    source=EventSource.AI_INFERENCE,
                    event_type="weekly_summary_reminder",
                    payload={
                        "suggestion": "本周即将结束，是否需要生成本周工作总结？",
                        "action": "生成周报"
                    },
                    priority_hint=PriorityLevel.LOW
                )
                events.append(event)
        
        return events
    
    def _int_to_priority(self, priority: int) -> PriorityLevel:
        """整数优先级转PriorityLevel"""
        if priority >= 90:
            return PriorityLevel.CRITICAL
        elif priority >= 70:
            return PriorityLevel.HIGH
        elif priority >= 40:
            return PriorityLevel.MEDIUM
        elif priority >= 20:
            return PriorityLevel.LOW
        else:
            return PriorityLevel.MINIMAL
    
    def get_inference_stats(self) -> Dict[str, Any]:
        """
        获取推理统计信息
        
        Returns:
            统计信息字典
        """
        return {
            "total_inferences": len(self._inference_history),
            "last_inference": self.last_inference_time.isoformat() if self.last_inference_time else None,
            "total_events_generated": sum(
                h.get("events_count", 0) for h in self._inference_history
            ),
            "unique_triggered_events": len(self._triggered_events),
            "recent_history": self._inference_history[-10:]
        }


# 模块自测试
if __name__ == "__main__":
    # 修复 Windows 下的编码问题
    import sys
    import io
    if sys.platform == "win32":
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

    print("=" * 60)
    print("AI主动推理引擎测试")
    print("=" * 60)

    # 创建上下文
    context = DiscoveryContext(workspace_path="/workspace")

    # 创建推理引擎
    engine = AIInferenceDiscoverer(context=context, inference_interval=0)

    # 测试关键词检测
    print("\n1. 测试关键词检测:")
    test_texts = [
        "这个功能需要TODO一下",
        "有个问题待跟进",
        "紧急修复生产环境Bug",
        "需要重构这部分代码",
        "写个文档说明使用方法"
    ]

    for text in test_texts:
        for pattern, rule in engine.KEYWORD_RULES.items():
            if re.search(pattern, text, re.IGNORECASE):
                print(f"   [OK] '{text[:20]}...' 匹配: {pattern}")
                break
    
    # 测试不活跃检测
    print("\n2. 测试不活跃检测:")
    # 添加一个4天前的事件
    old_event = Event(
        source=EventSource.FILESYSTEM,
        event_type="test",
        timestamp=datetime.now() - timedelta(days=4)
    )
    context.add_event(old_event)
    
    events = engine._infer_from_inactivity()
    print(f"   检测到 {len(events)} 个不活跃事件")
    
    # 测试Git提交推理
    print("\n3. 测试Git提交推理:")
    for i in range(6):
        git_event = Event(
            source=EventSource.GIT,
            event_type="commit",
            payload={"message": f"fix bug #{i}"},
            timestamp=datetime.now() - timedelta(hours=i)
        )
        context.add_event(git_event)
    
    events = engine._infer_from_git_commits()
    print(f"   检测到 {len(events)} 个代码审查建议")
    
    # 测试时间模式推理
    print("\n4. 测试时间模式推理:")
    events = engine._infer_from_time_patterns()
    print(f"   检测到 {len(events)} 个时间提醒")
    
    # 测试统计信息
    print("\n5. 测试统计信息:")
    stats = engine.get_inference_stats()
    print(f"   推理次数: {stats['total_inferences']}")
    print(f"   触发事件数: {stats['unique_triggered_events']}")
    
    print("\n" + "=" * 60)
    print("所有测试完成! ✓")
    print("=" * 60)
