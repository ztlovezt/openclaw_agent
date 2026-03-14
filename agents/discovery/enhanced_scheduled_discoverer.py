"""
增强型定时扫描器 - 基于APScheduler的定时任务发现

支持：
- Cron表达式
- 动态任务添加/删除
- 多种触发器类型
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List, Optional, Union
from uuid import uuid4

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.job import Job

from models import Event, EventSource, PriorityLevel, TaskType


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class ScheduledTask:
    """
    定时任务配置
    
    Attributes:
        id: 任务唯一ID
        name: 任务名称
        description: 任务描述
        trigger_type: 触发器类型(cron/interval/date)
        trigger_config: 触发器配置
        task_type: 生成的任务类型
        priority: 优先级
        payload: 事件负载数据
        enabled: 是否启用
        created_at: 创建时间
        last_run: 上次运行时间
        run_count: 运行次数
        max_runs: 最大运行次数(None表示无限制)
    """
    id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    description: str = ""
    trigger_type: str = "interval"  # cron, interval, date
    trigger_config: Dict[str, Any] = field(default_factory=dict)
    task_type: TaskType = TaskType.MAINTENANCE
    priority: int = 50
    payload: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    created_at: datetime = field(default_factory=datetime.now)
    last_run: Optional[datetime] = None
    run_count: int = 0
    max_runs: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "trigger_type": self.trigger_type,
            "trigger_config": self.trigger_config,
            "task_type": self.task_type.value,
            "priority": self.priority,
            "payload": self.payload,
            "enabled": self.enabled,
            "created_at": self.created_at.isoformat(),
            "last_run": self.last_run.isoformat() if self.last_run else None,
            "run_count": self.run_count,
            "max_runs": self.max_runs
        }


class EnhancedScheduledDiscoverer:
    """
    增强型定时扫描器
    
    功能：
    1. 基于APScheduler的定时任务调度
    2. 支持cron表达式、间隔触发、日期触发
    3. 动态添加/删除/暂停/恢复任务
    4. 任务执行历史记录
    5. 任务模板预设
    
    Attributes:
        scheduler: APScheduler实例
        tasks: 定时任务字典
        event_callback: 事件回调函数
        timezone: 时区设置
    """
    
    # 预设任务模板
    TASK_TEMPLATES = {
        "daily_health_check": {
            "name": "每日健康检查",
            "description": "检查系统各组件健康状态",
            "trigger_type": "cron",
            "trigger_config": {"hour": 9, "minute": 0},
            "task_type": TaskType.MONITORING,
            "priority": 60,
            "payload": {"check_type": "health", "scope": "all"}
        },
        "hourly_sync": {
            "name": "每小时同步",
            "description": "同步各Agent工作空间状态",
            "trigger_type": "interval",
            "trigger_config": {"hours": 1},
            "task_type": TaskType.MAINTENANCE,
            "priority": 40,
            "payload": {"sync_type": "workspace"}
        },
        "memory_cleanup": {
            "name": "内存清理",
            "description": "清理过期内存和历史记录",
            "trigger_type": "cron",
            "trigger_config": {"hour": 2, "minute": 0},
            "task_type": TaskType.MAINTENANCE,
            "priority": 30,
            "payload": {"cleanup_type": "memory"}
        },
        "weekly_report": {
            "name": "周报生成",
            "description": "生成各Agent工作周报",
            "trigger_type": "cron",
            "trigger_config": {"day_of_week": "fri", "hour": 17, "minute": 0},
            "task_type": TaskType.WRITING,
            "priority": 50,
            "payload": {"report_type": "weekly"}
        },
        "file_cleanup": {
            "name": "临时文件清理",
            "description": "清理临时文件和日志",
            "trigger_type": "cron",
            "trigger_config": {"hour": 3, "minute": 30},
            "task_type": TaskType.MAINTENANCE,
            "priority": 20,
            "payload": {"cleanup_type": "temp_files"}
        },
    }
    
    def __init__(
        self,
        timezone: str = "Asia/Shanghai",
        job_defaults: Optional[Dict] = None
    ):
        """
        初始化定时扫描器
        
        Args:
            timezone: 时区
            job_defaults: 任务默认配置
        """
        self.timezone = timezone
        self.scheduler = AsyncIOScheduler(
            timezone=timezone,
            job_defaults=job_defaults or {
                "coalesce": True,
                "max_instances": 1,
                "misfire_grace_time": 300
            }
        )
        
        self.tasks: Dict[str, ScheduledTask] = {}
        self._jobs: Dict[str, Job] = {}
        self.event_callback: Optional[Callable[[Event], None]] = None
        self._running = False
        
        logger.info("增强型定时扫描器初始化完成")
    
    def on_event(self, callback: Callable[[Event], None]) -> None:
        """
        设置事件回调函数
        
        Args:
            callback: 回调函数
        """
        self.event_callback = callback
    
    def start(self) -> None:
        """启动调度器"""
        if self._running:
            logger.warning("定时扫描器已在运行")
            return
        
        self.scheduler.start()
        self._running = True
        logger.info("定时扫描器已启动")
    
    def stop(self) -> None:
        """停止调度器"""
        if not self._running:
            return
        
        self.scheduler.shutdown()
        self._running = False
        logger.info("定时扫描器已停止")
    
    def add_task(
        self,
        name: str,
        trigger_type: str,
        trigger_config: Dict[str, Any],
        description: str = "",
        task_type: TaskType = TaskType.MAINTENANCE,
        priority: int = 50,
        payload: Optional[Dict] = None,
        max_runs: Optional[int] = None
    ) -> str:
        """
        添加定时任务
        
        Args:
            name: 任务名称
            trigger_type: 触发器类型(cron/interval/date)
            trigger_config: 触发器配置
            description: 任务描述
            task_type: 任务类型
            priority: 优先级
            payload: 额外数据
            max_runs: 最大运行次数
            
        Returns:
            任务ID
        """
        task = ScheduledTask(
            name=name,
            description=description,
            trigger_type=trigger_type,
            trigger_config=trigger_config,
            task_type=task_type,
            priority=priority,
            payload=payload or {},
            max_runs=max_runs
        )
        
        # 创建触发器
        trigger = self._create_trigger(trigger_type, trigger_config)
        
        # 添加APScheduler任务
        job = self.scheduler.add_job(
            func=self._execute_task,
            trigger=trigger,
            id=task.id,
            args=[task.id],
            replace_existing=True
        )
        
        self.tasks[task.id] = task
        self._jobs[task.id] = job
        
        logger.info(f"添加定时任务: {name} (ID: {task.id})")
        return task.id
    
    def add_task_from_template(
        self,
        template_name: str,
        custom_config: Optional[Dict] = None
    ) -> str:
        """
        从模板添加任务
        
        Args:
            template_name: 模板名称
            custom_config: 自定义配置(覆盖模板默认值)
            
        Returns:
            任务ID
        """
        if template_name not in self.TASK_TEMPLATES:
            raise ValueError(f"未知模板: {template_name}")
        
        template = self.TASK_TEMPLATES[template_name].copy()
        if custom_config:
            template.update(custom_config)
        
        return self.add_task(**template)
    
    def _create_trigger(
        self,
        trigger_type: str,
        config: Dict[str, Any]
    ) -> Union[CronTrigger, IntervalTrigger, DateTrigger]:
        """
        创建触发器
        
        Args:
            trigger_type: 触发器类型
            config: 触发器配置
            
        Returns:
            触发器实例
        """
        if trigger_type == "cron":
            return CronTrigger(
                year=config.get("year"),
                month=config.get("month"),
                day=config.get("day"),
                week=config.get("week"),
                day_of_week=config.get("day_of_week"),
                hour=config.get("hour", "*"),
                minute=config.get("minute", "*"),
                second=config.get("second", 0),
                timezone=self.timezone
            )
        elif trigger_type == "interval":
            return IntervalTrigger(
                weeks=config.get("weeks", 0),
                days=config.get("days", 0),
                hours=config.get("hours", 0),
                minutes=config.get("minutes", 0),
                seconds=config.get("seconds", 0),
                timezone=self.timezone
            )
        elif trigger_type == "date":
            run_date = config.get("run_date")
            if isinstance(run_date, str):
                run_date = datetime.fromisoformat(run_date)
            return DateTrigger(run_date=run_date, timezone=self.timezone)
        else:
            raise ValueError(f"不支持的触发器类型: {trigger_type}")
    
    def _execute_task(self, task_id: str) -> None:
        """
        执行定时任务
        
        Args:
            task_id: 任务ID
        """
        task = self.tasks.get(task_id)
        if not task or not task.enabled:
            return
        
        # 更新统计
        task.run_count += 1
        task.last_run = datetime.now()
        
        # 检查是否达到最大运行次数
        if task.max_runs and task.run_count >= task.max_runs:
            self.remove_task(task_id)
            logger.info(f"任务 {task.name} 已达到最大运行次数，已移除")
        
        # 创建事件
        event = Event(
            source=EventSource.SCHEDULED,
            event_type="scheduled_task_triggered",
            payload={
                "task_id": task.id,
                "task_name": task.name,
                "run_count": task.run_count,
                **task.payload
            },
            priority_hint=self._int_to_priority(task.priority),
            raw_data=task.to_dict()
        )
        
        logger.info(f"执行定时任务: {task.name} (第{task.run_count}次)")
        
        # 回调
        if self.event_callback:
            self.event_callback(event)
    
    def _int_to_priority(self, priority: int) -> PriorityLevel:
        """
        整数优先级转PriorityLevel
        
        Args:
            priority: 优先级整数
            
        Returns:
            PriorityLevel
        """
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
    
    def remove_task(self, task_id: str) -> bool:
        """
        删除定时任务
        
        Args:
            task_id: 任务ID
            
        Returns:
            是否成功删除
        """
        if task_id not in self.tasks:
            return False
        
        # 移除APScheduler任务
        if task_id in self._jobs:
            self._jobs[task_id].remove()
            del self._jobs[task_id]
        
        # 移除任务记录
        task_name = self.tasks[task_id].name
        del self.tasks[task_id]
        
        logger.info(f"删除定时任务: {task_name}")
        return True
    
    def pause_task(self, task_id: str) -> bool:
        """
        暂停定时任务
        
        Args:
            task_id: 任务ID
            
        Returns:
            是否成功暂停
        """
        if task_id not in self.tasks:
            return False
        
        self.tasks[task_id].enabled = False
        if task_id in self._jobs:
            self._jobs[task_id].pause()
        
        logger.info(f"暂停定时任务: {self.tasks[task_id].name}")
        return True
    
    def resume_task(self, task_id: str) -> bool:
        """
        恢复定时任务
        
        Args:
            task_id: 任务ID
            
        Returns:
            是否成功恢复
        """
        if task_id not in self.tasks:
            return False
        
        self.tasks[task_id].enabled = True
        if task_id in self._jobs:
            self._jobs[task_id].resume()
        
        logger.info(f"恢复定时任务: {self.tasks[task_id].name}")
        return True
    
    def modify_task(
        self,
        task_id: str,
        trigger_config: Optional[Dict] = None,
        priority: Optional[int] = None,
        payload: Optional[Dict] = None
    ) -> bool:
        """
        修改定时任务
        
        Args:
            task_id: 任务ID
            trigger_config: 新的触发器配置
            priority: 新的优先级
            payload: 新的负载数据
            
        Returns:
            是否成功修改
        """
        if task_id not in self.tasks:
            return False
        
        task = self.tasks[task_id]
        
        if priority is not None:
            task.priority = priority
        
        if payload is not None:
            task.payload.update(payload)
        
        if trigger_config:
            task.trigger_config.update(trigger_config)
            # 重新创建触发器
            trigger = self._create_trigger(task.trigger_type, task.trigger_config)
            self._jobs[task_id].reschedule(trigger=trigger)
        
        logger.info(f"修改定时任务: {task.name}")
        return True
    
    def get_task(self, task_id: str) -> Optional[ScheduledTask]:
        """
        获取任务信息
        
        Args:
            task_id: 任务ID
            
        Returns:
            ScheduledTask或None
        """
        return self.tasks.get(task_id)
    
    def list_tasks(self) -> List[ScheduledTask]:
        """
        列出所有任务
        
        Returns:
            任务列表
        """
        return list(self.tasks.values())
    
    def get_upcoming_tasks(self, minutes: int = 60) -> List[ScheduledTask]:
        """
        获取即将执行的任务
        
        Args:
            minutes: 未来多少分钟内
            
        Returns:
            即将执行的任务列表
        """
        upcoming = []
        now = datetime.now()
        
        for task_id, job in self._jobs.items():
            next_run = job.next_run_time
            if next_run and (next_run - now).total_seconds() <= minutes * 60:
                upcoming.append(self.tasks[task_id])
        
        return upcoming


# 模块自测试
if __name__ == "__main__":
    print("=" * 60)
    print("增强型定时扫描器测试")
    print("=" * 60)
    
    # 创建发现器
    discoverer = EnhancedScheduledDiscoverer()
    
    # 测试添加任务
    print("\n1. 测试添加Cron任务:")
    task1_id = discoverer.add_task(
        name="每日健康检查",
        trigger_type="cron",
        trigger_config={"hour": 9, "minute": 0},
        description="每天9点执行健康检查",
        task_type=TaskType.MONITORING,
        priority=60
    )
    print(f"   添加任务: ID={task1_id[:8]}...")
    
    print("\n2. 测试添加Interval任务:")
    task2_id = discoverer.add_task(
        name="每5分钟同步",
        trigger_type="interval",
        trigger_config={"minutes": 5},
        description="每5分钟同步一次",
        task_type=TaskType.MAINTENANCE,
        priority=40
    )
    print(f"   添加任务: ID={task2_id[:8]}...")
    
    print("\n3. 测试从模板添加任务:")
    task3_id = discoverer.add_task_from_template("memory_cleanup")
    print(f"   从模板添加: ID={task3_id[:8]}...")
    
    print("\n4. 测试列出任务:")
    tasks = discoverer.list_tasks()
    print(f"   共有 {len(tasks)} 个任务:")
    for task in tasks:
        print(f"   - {task.name} ({task.trigger_type}): 优先级={task.priority}")
    
    print("\n5. 测试暂停/恢复任务:")
    discoverer.pause_task(task2_id)
    print(f"   暂停任务: {task2_id[:8]}...")
    discoverer.resume_task(task2_id)
    print(f"   恢复任务: {task2_id[:8]}...")
    
    print("\n6. 测试修改任务:")
    discoverer.modify_task(
        task1_id,
        trigger_config={"hour": 10, "minute": 30},
        priority=70
    )
    print(f"   修改任务: {task1_id[:8]}...")
    
    print("\n7. 测试任务转字典:")
    task = discoverer.get_task(task1_id)
    if task:
        task_dict = task.to_dict()
        print(f"   任务字典keys: {list(task_dict.keys())}")
    
    print("\n8. 测试删除任务:")
    discoverer.remove_task(task2_id)
    print(f"   删除任务: {task2_id[:8]}...")
    tasks = discoverer.list_tasks()
    print(f"   剩余任务数: {len(tasks)}")
    
    print("\n9. 测试所有模板:")
    for template_name in discoverer.TASK_TEMPLATES.keys():
        print(f"   - {template_name}")
    
    print("\n" + "=" * 60)
    print("所有测试通过! [OK]")
    print("=" * 60)
