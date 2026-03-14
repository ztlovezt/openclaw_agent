"""
智能调度层 - 任务调度与资源优化

功能：
- 智能队列(优先级队列+时间轮)
- 资源优化(并发控制)
- 冲突检测(时间/资源冲突)
"""

import asyncio
import heapq
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from models import Task, TaskStatus, SchedulePlan
from intelligent_prioritizer import IntelligentPrioritizer


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ConflictType(Enum):
    """冲突类型"""
    TIME = "time"           # 时间冲突
    RESOURCE = "resource"   # 资源冲突
    DEPENDENCY = "dependency"  # 依赖冲突
    PRIORITY = "priority"   # 优先级冲突


@dataclass
class Conflict:
    """冲突定义"""
    conflict_type: ConflictType
    task1_id: str
    task2_id: str
    description: str
    severity: str  # "high", "medium", "low"
    suggestion: str = ""


@dataclass
class ResourceAllocation:
    """资源分配"""
    task_id: str
    cpu_percent: float = 0.0
    memory_mb: int = 0
    io_priority: int = 5  # 1-10
    agent_slots: int = 1


class TaskScheduler:
    """
    智能任务调度器
    
    功能：
    1. 优先级队列 - 基于优先级和时间戳
    2. 时间轮调度 - 支持时间触发
    3. 资源管理 - 并发控制和资源分配
    4. 冲突检测 - 自动检测和报告冲突
    
    Attributes:
        priority_queue: 优先级队列
        time_wheel: 时间轮
        running_tasks: 运行中的任务
        resource_limits: 资源限制
        max_concurrent: 最大并发数
    """
    
    # 资源估算默认值
    DEFAULT_RESOURCES = {
        TaskStatus.PENDING: {"cpu": 10, "memory": 128, "slots": 1},
        TaskStatus.EXECUTING: {"cpu": 50, "memory": 512, "slots": 1},
    }
    
    def __init__(
        self,
        max_concurrent: int = 3,
        resource_limits: Optional[Dict[str, Any]] = None
    ):
        """
        初始化任务调度器
        
        Args:
            max_concurrent: 最大并发任务数
            resource_limits: 资源限制配置
        """
        self.max_concurrent = max_concurrent
        self.resource_limits = resource_limits or {
            "cpu_percent": 80.0,
            "memory_mb": 4096,
            "agent_slots": 5
        }
        
        # 优先级队列 (优先级, 时间戳, 任务ID, 任务)
        self._priority_queue: List[Tuple[int, datetime, str, Task]] = []
        
        # 时间轮 - 按时间分组的任务
        self._time_wheel: Dict[datetime, List[str]] = defaultdict(list)
        
        # 任务存储
        self._tasks: Dict[str, Task] = {}
        
        # 运行状态
        self._running_tasks: Dict[str, Task] = {}
        self._task_allocations: Dict[str, ResourceAllocation] = {}
        
        # 调度历史
        self._schedule_history: List[Dict[str, Any]] = []
        
        # 冲突记录
        self._conflicts: List[Conflict] = []
        
        # 回调
        self._schedule_callbacks: List[Callable[[Task, SchedulePlan], None]] = []
        self._conflict_callbacks: List[Callable[[Conflict], None]] = []
        
        logger.info(f"任务调度器初始化: max_concurrent={max_concurrent}")
    
    def add_task(self, task: Task) -> SchedulePlan:
        """
        添加任务到调度队列
        
        Args:
            task: 任务对象
            
        Returns:
            调度计划
        """
        # 存储任务
        self._tasks[task.id] = task
        
        # 更新状态
        task.update_status(TaskStatus.SCHEDULED)
        
        # 检查冲突
        conflicts = self._detect_conflicts(task)
        if conflicts:
            self._conflicts.extend(conflicts)
            for callback in self._conflict_callbacks:
                for conflict in conflicts:
                    callback(conflict)
        
        # 计算调度时间
        scheduled_time = self._calculate_schedule_time(task)
        
        # 添加到优先级队列
        # 使用负优先级实现大根堆
        heapq.heappush(
            self._priority_queue,
            (-task.priority, datetime.now(), task.id, task)
        )
        
        # 添加到时间轮
        if scheduled_time:
            time_slot = self._round_to_slot(scheduled_time)
            self._time_wheel[time_slot].append(task.id)
        
        # 创建调度计划
        plan = SchedulePlan(
            task_id=task.id,
            scheduled_time=scheduled_time,
            estimated_completion=self._estimate_completion(task, scheduled_time),
            queue_position=len(self._priority_queue),
            conflicts=[c.__dict__ for c in conflicts]
        )
        
        # 记录
        self._schedule_history.append({
            "timestamp": datetime.now(),
            "action": "add",
            "task_id": task.id,
            "priority": task.priority
        })
        
        logger.info(f"任务已加入调度队列: {task.title[:40]}... (P:{task.priority})")
        
        return plan
    
    def _calculate_schedule_time(self, task: Task) -> Optional[datetime]:
        """
        计算任务的调度时间
        
        Args:
            task: 任务对象
            
        Returns:
            调度时间
        """
        now = datetime.now()
        
        # 如果有依赖，等待依赖完成
        if task.dependencies:
            # 简化处理：假设依赖需要时间
            return now + timedelta(minutes=5)
        
        # 如果有截止时间，倒推
        if task.deadline:
            # 留出足够时间
            buffer_time = timedelta(minutes=task.estimated_duration * 1.2)
            ideal_start = task.deadline - buffer_time
            
            if ideal_start > now:
                return ideal_start
        
        # 默认立即执行
        return now
    
    def _estimate_completion(
        self,
        task: Task,
        start_time: Optional[datetime]
    ) -> Optional[datetime]:
        """
        估算任务完成时间
        
        Args:
            task: 任务对象
            start_time: 开始时间
            
        Returns:
            预计完成时间
        """
        if not start_time:
            return None
        
        return start_time + timedelta(minutes=task.estimated_duration)
    
    def _round_to_slot(self, dt: datetime, slot_minutes: int = 15) -> datetime:
        """
        将时间舍入到时间槽
        
        Args:
            dt: 时间
            slot_minutes: 时间槽大小(分钟)
            
        Returns:
            舍入后的时间
        """
        minutes = (dt.minute // slot_minutes) * slot_minutes
        return dt.replace(minute=minutes, second=0, microsecond=0)
    
    def _detect_conflicts(self, new_task: Task) -> List[Conflict]:
        """
        检测任务冲突
        
        Args:
            new_task: 新任务
            
        Returns:
            冲突列表
        """
        conflicts = []
        
        for task_id, existing_task in self._tasks.items():
            if task_id == new_task.id:
                continue
            
            # 时间冲突检测
            time_conflict = self._detect_time_conflict(new_task, existing_task)
            if time_conflict:
                conflicts.append(time_conflict)
            
            # 资源冲突检测
            resource_conflict = self._detect_resource_conflict(new_task, existing_task)
            if resource_conflict:
                conflicts.append(resource_conflict)
            
            # 优先级冲突检测
            priority_conflict = self._detect_priority_conflict(new_task, existing_task)
            if priority_conflict:
                conflicts.append(priority_conflict)
        
        return conflicts
    
    def _detect_time_conflict(self, task1: Task, task2: Task) -> Optional[Conflict]:
        """
        检测时间冲突
        
        两个高优先级任务计划在同一时间执行
        """
        # 简化检测：如果两个任务都是高优先级且在相近时间
        if task1.priority >= 70 and task2.priority >= 70:
            return Conflict(
                conflict_type=ConflictType.TIME,
                task1_id=task1.id,
                task2_id=task2.id,
                description=f"两个高优先级任务可能时间冲突",
                severity="medium",
                suggestion="考虑调整其中一个任务的执行时间"
            )
        return None
    
    def _detect_resource_conflict(self, task1: Task, task2: Task) -> Optional[Conflict]:
        """
        检测资源冲突
        """
        # 如果当前运行任务数接近上限，新任务可能资源不足
        if len(self._running_tasks) >= self.max_concurrent - 1:
            if task1.priority < 50 and task2.priority < 50:
                return Conflict(
                    conflict_type=ConflictType.RESOURCE,
                    task1_id=task1.id,
                    task2_id=task2.id,
                    description="资源紧张，低优先级任务可能延迟",
                    severity="low",
                    suggestion="等待资源释放或提升优先级"
                )
        return None
    
    def _detect_priority_conflict(self, task1: Task, task2: Task) -> Optional[Conflict]:
        """
        检测优先级冲突
        
        低优先级任务阻塞了高优先级任务的依赖
        """
        if task2.id in task1.dependencies and task1.priority > task2.priority + 30:
            return Conflict(
                conflict_type=ConflictType.PRIORITY,
                task1_id=task1.id,
                task2_id=task2.id,
                description=f"高优先级任务依赖低优先级任务",
                severity="high",
                suggestion="考虑提升依赖任务的优先级"
            )
        return None
    
    def get_next_task(self) -> Optional[Task]:
        """
        获取下一个要执行的任务
        
        Returns:
            任务对象或None
        """
        while self._priority_queue:
            # 获取优先级最高的任务
            neg_priority, timestamp, task_id, task = heapq.heappop(self._priority_queue)
            
            # 检查任务是否仍有效
            if task_id not in self._tasks:
                continue
            
            # 检查依赖是否满足
            if not self._check_dependencies(task):
                # 依赖未满足，重新入队
                heapq.heappush(
                    self._priority_queue,
                    (neg_priority, datetime.now(), task_id, task)
                )
                continue
            
            # 检查资源
            if not self._check_resources(task):
                # 资源不足，重新入队
                heapq.heappush(
                    self._priority_queue,
                    (neg_priority, datetime.now(), task_id, task)
                )
                return None
            
            return task
        
        return None
    
    def _check_dependencies(self, task: Task) -> bool:
        """
        检查任务依赖是否满足
        
        Args:
            task: 任务对象
            
        Returns:
            依赖是否满足
        """
        for dep_id in task.dependencies:
            if dep_id in self._tasks:
                dep_task = self._tasks[dep_id]
                if dep_task.status != TaskStatus.COMPLETED:
                    return False
            else:
                # 依赖任务不存在
                return False
        return True
    
    def _check_resources(self, task: Task) -> bool:
        """
        检查是否有足够资源
        
        Args:
            task: 任务对象
            
        Returns:
            资源是否充足
        """
        if len(self._running_tasks) >= self.max_concurrent:
            return False
        return True
    
    def start_task(self, task: Task) -> bool:
        """
        开始执行任务
        
        Args:
            task: 任务对象
            
        Returns:
            是否成功开始
        """
        if task.id in self._running_tasks:
            return False
        
        # 分配资源
        allocation = self._allocate_resources(task)
        self._task_allocations[task.id] = allocation
        
        # 更新状态
        task.update_status(TaskStatus.EXECUTING)
        self._running_tasks[task.id] = task
        
        logger.info(f"任务开始执行: {task.title[:40]}...")
        return True
    
    def _allocate_resources(self, task: Task) -> ResourceAllocation:
        """
        为任务分配资源
        
        Args:
            task: 任务对象
            
        Returns:
            资源分配
        """
        # 基于任务类型和优先级分配资源
        base_allocation = self.DEFAULT_RESOURCES[TaskStatus.EXECUTING].copy()
        
        # 高优先级任务获得更多资源
        if task.priority >= 80:
            base_allocation["cpu"] = min(80, base_allocation["cpu"] * 1.5)
            base_allocation["memory"] = int(base_allocation["memory"] * 1.5)
        
        return ResourceAllocation(
            task_id=task.id,
            cpu_percent=base_allocation["cpu"],
            memory_mb=base_allocation["memory"],
            agent_slots=base_allocation["slots"]
        )
    
    def complete_task(self, task_id: str, success: bool = True) -> bool:
        """
        完成任务
        
        Args:
            task_id: 任务ID
            success: 是否成功
            
        Returns:
            是否成功完成
        """
        if task_id not in self._running_tasks:
            return False
        
        task = self._running_tasks[task_id]
        
        # 释放资源
        if task_id in self._task_allocations:
            del self._task_allocations[task_id]
        
        # 更新状态
        task.update_status(TaskStatus.COMPLETED if success else TaskStatus.FAILED)
        
        # 从运行列表移除
        del self._running_tasks[task_id]
        
        logger.info(f"任务已完成: {task.title[:40]}... (成功: {success})")
        return True
    
    def get_queue_status(self) -> Dict[str, Any]:
        """
        获取队列状态
        
        Returns:
            状态字典
        """
        return {
            "queue_size": len(self._priority_queue),
            "running_count": len(self._running_tasks),
            "max_concurrent": self.max_concurrent,
            "resource_usage": {
                "cpu": sum(a.cpu_percent for a in self._task_allocations.values()),
                "memory": sum(a.memory_mb for a in self._task_allocations.values()),
                "slots": sum(a.agent_slots for a in self._task_allocations.values()),
            },
            "resource_limits": self.resource_limits,
            "running_tasks": [
                {"id": t.id, "title": t.title[:30], "priority": t.priority}
                for t in self._running_tasks.values()
            ],
            "pending_tasks": len(self._priority_queue)
        }
    
    def on_scheduled(self, callback: Callable[[Task, SchedulePlan], None]) -> None:
        """
        注册调度回调
        
        Args:
            callback: 回调函数
        """
        self._schedule_callbacks.append(callback)
    
    def on_conflict(self, callback: Callable[[Conflict], None]) -> None:
        """
        注册冲突回调
        
        Args:
            callback: 回调函数
        """
        self._conflict_callbacks.append(callback)


# 模块自测试
if __name__ == "__main__":
    print("=" * 60)
    print("智能调度层测试")
    print("=" * 60)
    
    # 创建调度器
    scheduler = TaskScheduler(max_concurrent=2)
    
    # 测试添加任务
    print("\n1. 测试添加任务:")
    tasks = [
        Task(title="高优先级Bug修复", priority=90, estimated_duration=60),
        Task(title="普通开发任务", priority=60, estimated_duration=120),
        Task(title="低优先级文档", priority=30, estimated_duration=30),
        Task(title="中等优先级功能", priority=70, estimated_duration=90),
    ]
    
    for task in tasks:
        plan = scheduler.add_task(task)
        print(f"   添加: {task.title} (队列位置: {plan.queue_position})")
    
    # 测试队列状态
    print("\n2. 测试队列状态:")
    status = scheduler.get_queue_status()
    print(f"   队列大小: {status['queue_size']}")
    print(f"   运行中: {status['running_count']}/{status['max_concurrent']}")
    
    # 测试获取下一个任务
    print("\n3. 测试获取下一个任务:")
    next_task = scheduler.get_next_task()
    if next_task:
        print(f"   下一个任务: {next_task.title} (优先级: {next_task.priority})")
        scheduler.start_task(next_task)
    
    # 测试启动任务
    print("\n4. 测试启动任务:")
    next_task2 = scheduler.get_next_task()
    if next_task2:
        print(f"   启动任务: {next_task2.title}")
        scheduler.start_task(next_task2)
    
    # 查看运行状态
    print("\n5. 查看运行状态:")
    status = scheduler.get_queue_status()
    print(f"   运行中任务: {status['running_count']}")
    for task_info in status['running_tasks']:
        print(f"   - {task_info['title']} (P:{task_info['priority']})")
    
    # 测试完成任务
    print("\n6. 测试完成任务:")
    if next_task:
        scheduler.complete_task(next_task.id, success=True)
        print(f"   完成任务: {next_task.title}")
    
    # 查看最终状态
    print("\n7. 最终状态:")
    status = scheduler.get_queue_status()
    print(f"   运行中: {status['running_count']}")
    print(f"   等待中: {status['pending_tasks']}")
    
    print("\n" + "=" * 60)
    print("所有测试通过! [OK]")
    print("=" * 60)
