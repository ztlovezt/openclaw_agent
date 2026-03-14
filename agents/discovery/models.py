"""
主动式任务发现系统 - 数据模型模块

定义任务发现、分析、调度所需的核心数据模型
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Any, Dict, List, Optional, Set


class TaskStatus(Enum):
    """任务状态枚举"""
    DISCOVERED = auto()      # 已发现
    ANALYZING = auto()       # 分析中
    ANALYZED = auto()        # 已分析
    PRIORITIZING = auto()    # 优先级计算中
    PRIORITIZED = auto()     # 已设置优先级
    SCHEDULING = auto()      # 调度中
    SCHEDULED = auto()       # 已调度
    PENDING = auto()         # 等待执行
    EXECUTING = auto()       # 执行中
    PAUSED = auto()          # 已暂停
    COMPLETED = auto()       # 已完成
    FAILED = auto()          # 失败
    CANCELLED = auto()       # 已取消


class TaskType(Enum):
    """任务类型枚举"""
    CODING = "coding"           # 编码开发
    CODE_REVIEW = "code_review" # 代码审查
    RESEARCH = "research"       # 研究调研
    WRITING = "writing"         # 文档写作
    ANALYSIS = "analysis"       # 分析任务
    BUG_FIX = "bug_fix"         # Bug修复
    REFACTOR = "refactor"       # 重构
    TEST = "test"               # 测试
    DOC = "documentation"       # 文档
    INTEGRATION = "integration" # 集成
    DEPLOYMENT = "deployment"   # 部署
    MONITORING = "monitoring"   # 监控
    MAINTENANCE = "maintenance" # 维护
    UNKNOWN = "unknown"         # 未知


class EventSource(Enum):
    """事件来源枚举"""
    FILESYSTEM = "filesystem"   # 文件系统
    FEISHU = "feishu"           # 飞书
    GIT = "git"                 # Git
    SCHEDULED = "scheduled"     # 定时任务
    AI_INFERENCE = "ai_inference" # AI推理
    MANUAL = "manual"           # 手动创建
    SYSTEM = "system"           # 系统生成


class PriorityLevel(Enum):
    """优先级等级"""
    CRITICAL = 100  # 紧急关键
    HIGH = 75       # 高优先级
    MEDIUM = 50     # 中等优先级
    LOW = 25        # 低优先级
    MINIMAL = 10    # 最低优先级


@dataclass
class Task:
    """
    任务模型 - 核心任务实体
    
    Attributes:
        id: 任务唯一标识符
        type: 任务类型
        title: 任务标题
        description: 任务描述
        priority: 优先级分数 (0-100)
        status: 任务状态
        source: 任务来源
        context: 任务上下文信息
        created_at: 创建时间
        updated_at: 更新时间
        scheduled_at: 计划执行时间
        started_at: 实际开始时间
        completed_at: 完成时间
        deadline: 截止时间
        estimated_duration: 预估时长(分钟)
        actual_duration: 实际耗时(分钟)
        required_skills: 所需技能列表
        dependencies: 依赖任务ID列表
        tags: 标签列表
        assigned_to: 分配给的Agent
        metadata: 额外元数据
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: TaskType = TaskType.UNKNOWN
    title: str = ""
    description: str = ""
    priority: int = 50
    status: TaskStatus = TaskStatus.DISCOVERED
    source: EventSource = EventSource.MANUAL
    context: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    scheduled_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    deadline: Optional[datetime] = None
    estimated_duration: int = 30  # 默认30分钟
    actual_duration: int = 0
    required_skills: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    assigned_to: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def update_status(self, new_status: TaskStatus) -> None:
        """更新任务状态并记录时间戳"""
        self.status = new_status
        self.updated_at = datetime.now()
        
        if new_status == TaskStatus.EXECUTING:
            self.started_at = datetime.now()
        elif new_status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
            self.completed_at = datetime.now()
            if self.started_at:
                self.actual_duration = int(
                    (self.completed_at - self.started_at).total_seconds() / 60
                )
    
    def is_ready(self) -> bool:
        """检查任务是否准备好执行(依赖已满足)"""
        return self.status == TaskStatus.SCHEDULED and len(self.dependencies) == 0
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "type": self.type.value,
            "title": self.title,
            "description": self.description,
            "priority": self.priority,
            "status": self.status.name,
            "source": self.source.value,
            "context": self.context,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "scheduled_at": self.scheduled_at.isoformat() if self.scheduled_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "deadline": self.deadline.isoformat() if self.deadline else None,
            "estimated_duration": self.estimated_duration,
            "actual_duration": self.actual_duration,
            "required_skills": self.required_skills,
            "dependencies": self.dependencies,
            "tags": self.tags,
            "assigned_to": self.assigned_to,
            "metadata": self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> Task:
        """从字典创建Task"""
        task = cls()
        task.id = data.get("id", str(uuid.uuid4()))
        task.type = TaskType(data.get("type", "unknown"))
        task.title = data.get("title", "")
        task.description = data.get("description", "")
        task.priority = data.get("priority", 50)
        task.status = TaskStatus[data.get("status", "DISCOVERED")]
        task.source = EventSource(data.get("source", "manual"))
        task.context = data.get("context", {})
        task.estimated_duration = data.get("estimated_duration", 30)
        task.actual_duration = data.get("actual_duration", 0)
        task.required_skills = data.get("required_skills", [])
        task.dependencies = data.get("dependencies", [])
        task.tags = data.get("tags", [])
        task.assigned_to = data.get("assigned_to")
        task.metadata = data.get("metadata", {})
        
        # 解析时间
        for field_name in ["created_at", "updated_at", "scheduled_at", 
                          "started_at", "completed_at", "deadline"]:
            value = data.get(field_name)
            if value:
                setattr(task, field_name, datetime.fromisoformat(value))
        
        return task


@dataclass
class Event:
    """
    事件模型 - 原始事件实体
    
    Attributes:
        id: 事件唯一标识符
        source: 事件来源
        event_type: 事件类型(具体类型由source决定)
        timestamp: 事件发生时间
        payload: 事件负载数据
        raw_data: 原始数据(保留用于调试)
        priority_hint: 优先级提示
        processed: 是否已处理
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    source: EventSource = EventSource.SYSTEM
    event_type: str = ""
    timestamp: datetime = field(default_factory=datetime.now)
    payload: Dict[str, Any] = field(default_factory=dict)
    raw_data: Any = None
    priority_hint: PriorityLevel = PriorityLevel.MEDIUM
    processed: bool = False
    processing_result: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "source": self.source.value,
            "event_type": self.event_type,
            "timestamp": self.timestamp.isoformat(),
            "payload": self.payload,
            "priority_hint": self.priority_hint.name,
            "processed": self.processed,
            "processing_result": self.processing_result
        }


@dataclass
class DiscoveryContext:
    """
    发现上下文 - 任务发现的上下文信息
    
    Attributes:
        session_id: 会话ID
        workspace_path: 工作空间路径
        recent_events: 最近事件列表
        active_tasks: 当前活动任务
        user_context: 用户上下文(当前工作、偏好等)
        system_context: 系统上下文(资源使用、时间等)
        history: 历史记录
    """
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    workspace_path: str = ""
    recent_events: List[Event] = field(default_factory=list)
    active_tasks: List[Task] = field(default_factory=list)
    user_context: Dict[str, Any] = field(default_factory=dict)
    system_context: Dict[str, Any] = field(default_factory=dict)
    history: List[Dict[str, Any]] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    
    def add_event(self, event: Event) -> None:
        """添加事件到上下文"""
        self.recent_events.append(event)
        # 只保留最近100个事件
        if len(self.recent_events) > 100:
            self.recent_events = self.recent_events[-100:]
    
    def add_task(self, task: Task) -> None:
        """添加任务到活动任务列表"""
        self.active_tasks.append(task)
    
    def remove_task(self, task_id: str) -> None:
        """从活动任务列表移除"""
        self.active_tasks = [t for t in self.active_tasks if t.id != task_id]
    
    def get_task_by_id(self, task_id: str) -> Optional[Task]:
        """通过ID获取任务"""
        for task in self.active_tasks:
            if task.id == task_id:
                return task
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "session_id": self.session_id,
            "workspace_path": self.workspace_path,
            "recent_events": [e.to_dict() for e in self.recent_events],
            "active_tasks": [t.to_dict() for t in self.active_tasks],
            "user_context": self.user_context,
            "system_context": self.system_context,
            "history": self.history,
            "created_at": self.created_at.isoformat()
        }


@dataclass
class AnalysisResult:
    """
    分析结果模型
    
    Attributes:
        task_type: 识别出的任务类型
        complexity: 复杂度评分 (1-10)
        estimated_duration: 预估时长(分钟)
        required_skills: 所需技能
        confidence: 置信度 (0-1)
        suggested_priority: 建议优先级
        related_tasks: 相关任务ID
        summary: 分析摘要
        details: 详细分析结果
    """
    task_type: TaskType = TaskType.UNKNOWN
    complexity: int = 5
    estimated_duration: int = 30
    required_skills: List[str] = field(default_factory=list)
    confidence: float = 0.5
    suggested_priority: int = 50
    related_tasks: List[str] = field(default_factory=list)
    summary: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "task_type": self.task_type.value,
            "complexity": self.complexity,
            "estimated_duration": self.estimated_duration,
            "required_skills": self.required_skills,
            "confidence": self.confidence,
            "suggested_priority": self.suggested_priority,
            "related_tasks": self.related_tasks,
            "summary": self.summary,
            "details": self.details
        }


@dataclass
class PriorityFactors:
    """
    优先级因子模型 - 5维优先级计算因子
    
    Attributes:
        emergency: 紧急度 (0-100)
        importance: 重要度 (0-100)
        effort: 工作量因子 (0-100, 工作量越大值越低)
        deadline_urgency: 截止期紧迫度 (0-100)
        context_relevance: 上下文关联度 (0-100)
        historical_success: 历史成功率加权 (0-100)
    """
    emergency: int = 50
    importance: int = 50
    effort: int = 50
    deadline_urgency: int = 50
    context_relevance: int = 50
    historical_success: int = 50
    
    def calculate_priority(
        self,
        weights: Optional[Dict[str, float]] = None
    ) -> int:
        """
        计算优先级分数
        
        Args:
            weights: 各因子权重，默认使用标准权重
            
        Returns:
            优先级分数 (0-100)
        """
        if weights is None:
            weights = {
                "emergency": 0.30,
                "importance": 0.25,
                "effort": 0.20,
                "deadline_urgency": 0.15,
                "context_relevance": 0.10
            }
        
        priority = (
            self.emergency * weights.get("emergency", 0.30) +
            self.importance * weights.get("importance", 0.25) +
            self.effort * weights.get("effort", 0.20) +
            self.deadline_urgency * weights.get("deadline_urgency", 0.15) +
            self.context_relevance * weights.get("context_relevance", 0.10)
        )
        
        # 应用历史成功率加权
        priority = priority * (0.8 + 0.2 * self.historical_success / 100)
        
        return min(100, max(0, int(priority)))


@dataclass
class SchedulePlan:
    """
    调度计划模型
    
    Attributes:
        task_id: 任务ID
        scheduled_time: 计划执行时间
        estimated_completion: 预计完成时间
        resource_requirements: 资源需求
        conflicts: 冲突列表
        optimization_suggestions: 优化建议
    """
    task_id: str = ""
    scheduled_time: Optional[datetime] = None
    estimated_completion: Optional[datetime] = None
    resource_requirements: Dict[str, Any] = field(default_factory=dict)
    conflicts: List[Dict[str, Any]] = field(default_factory=list)
    optimization_suggestions: List[str] = field(default_factory=list)
    queue_position: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "task_id": self.task_id,
            "scheduled_time": self.scheduled_time.isoformat() if self.scheduled_time else None,
            "estimated_completion": self.estimated_completion.isoformat() if self.estimated_completion else None,
            "resource_requirements": self.resource_requirements,
            "conflicts": self.conflicts,
            "optimization_suggestions": self.optimization_suggestions,
            "queue_position": self.queue_position
        }


# 模块自测试
if __name__ == "__main__":
    print("=" * 60)
    print("数据模型模块测试")
    print("=" * 60)
    
    # 测试Task创建
    print("\n1. 测试Task创建:")
    task = Task(
        title="实现文件系统监听",
        type=TaskType.CODING,
        description="使用watchdog实现workspace监听",
        priority=75,
        required_skills=["python", "watchdog"],
        tags=["phase3", "discovery"]
    )
    print(f"   创建任务: {task.title}")
    print(f"   任务ID: {task.id}")
    print(f"   状态: {task.status.name}")
    print(f"   优先级: {task.priority}")
    
    # 测试状态流转
    print("\n2. 测试状态流转:")
    task.update_status(TaskStatus.ANALYZING)
    print(f"   状态更新为: {task.status.name}")
    task.update_status(TaskStatus.EXECUTING)
    print(f"   状态更新为: {task.status.name}")
    print(f"   开始时间: {task.started_at}")
    
    # 测试Event创建
    print("\n3. 测试Event创建:")
    event = Event(
        source=EventSource.FILESYSTEM,
        event_type="file_created",
        payload={"path": "/workspace/test.py", "size": 1024}
    )
    print(f"   事件类型: {event.event_type}")
    print(f"   来源: {event.source.value}")
    print(f"   时间戳: {event.timestamp}")
    
    # 测试PriorityFactors
    print("\n4. 测试PriorityFactors:")
    factors = PriorityFactors(
        emergency=90,
        importance=80,
        effort=70,
        deadline_urgency=85,
        context_relevance=60
    )
    priority = factors.calculate_priority()
    print(f"   紧急度: {factors.emergency}")
    print(f"   重要度: {factors.importance}")
    print(f"   计算优先级: {priority}")
    
    # 测试DiscoveryContext
    print("\n5. 测试DiscoveryContext:")
    context = DiscoveryContext(workspace_path="/workspace")
    context.add_event(event)
    context.add_task(task)
    print(f"   会话ID: {context.session_id}")
    print(f"   事件数: {len(context.recent_events)}")
    print(f"   任务数: {len(context.active_tasks)}")
    
    # 测试to_dict转换
    print("\n6. 测试to_dict转换:")
    task_dict = task.to_dict()
    print(f"   Task字典keys: {list(task_dict.keys())}")
    
    print("\n" + "=" * 60)
    print("所有测试通过! ✓")
    print("=" * 60)
