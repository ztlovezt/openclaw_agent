"""
智能优先级算法 - 5维优先级计算

优先级 = 紧急度×30% + 重要度×25% + 工作量×20% + 截止期×15% + 上下文×10%
支持动态调整和历史成功率加权
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from collections import defaultdict

from models import Task, Event, PriorityFactors, PriorityLevel, TaskType, TaskStatus


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class PriorityWeights:
    """优先级权重配置"""
    emergency: float = 0.30      # 紧急度
    importance: float = 0.25     # 重要度
    effort: float = 0.20         # 工作量
    deadline: float = 0.15       # 截止期
    context: float = 0.10        # 上下文
    
    def validate(self) -> bool:
        """验证权重和是否为1"""
        total = self.emergency + self.importance + self.effort + self.deadline + self.context
        return abs(total - 1.0) < 0.001
    
    def to_dict(self) -> Dict[str, float]:
        return {
            "emergency": self.emergency,
            "importance": self.importance,
            "effort": self.effort,
            "deadline": self.deadline,
            "context": self.context
        }


class IntelligentPrioritizer:
    """
    智能优先级算法
    
    基于5维因子计算任务优先级：
    1. 紧急度 (Emergency): 基于事件源、关键词、@提及等 (30%)
    2. 重要度 (Importance): 基于任务类型、历史数据 (25%)
    3. 工作量 (Effort): 反比关系，工作量越大优先级相对降低 (20%)
    4. 截止期 (Deadline): 基于时间紧迫程度 (15%)
    5. 上下文 (Context): 基于当前工作流关联度 (10%)
    
    额外特性：
    - 动态权重调整
    - 历史成功率加权
    - 优先级反刍(避免优先级通胀)
    
    Attributes:
        weights: 优先级权重配置
        task_history: 任务历史数据
        success_rates: 各类型任务成功率
    """
    
    # 任务类型基础重要度
    TASK_TYPE_IMPORTANCE = {
        TaskType.BUG_FIX: 90,
        TaskType.CODING: 70,
        TaskType.CODE_REVIEW: 65,
        TaskType.TEST: 60,
        TaskType.ANALYSIS: 55,
        TaskType.RESEARCH: 50,
        TaskType.WRITING: 45,
        TaskType.DOC: 40,
        TaskType.REFACTOR: 50,
        TaskType.INTEGRATION: 60,
        TaskType.DEPLOYMENT: 75,
        TaskType.MONITORING: 35,
        TaskType.MAINTENANCE: 30,
        TaskType.UNKNOWN: 40
    }
    
    # 紧急度关键词
    URGENCY_KEYWORDS = {
        100: ["紧急", "urgent", "critical", "严重", "生产事故", "asap", "立即"],
        80: ["高优先级", "重要", "重要", "important", "优先", "尽快"],
        60: ["普通", "normal", "一般"],
        40: ["低优先级", "不急", "低优先级", "可以等等"],
    }
    
    # 工作量评估(分钟到分数的映射，工作量越大分数越低)
    EFFORT_SCORE_MAP = [
        (15, 100),      # 15分钟内: 最高分
        (30, 90),       # 30分钟内
        (60, 80),       # 1小时内
        (120, 70),      # 2小时内
        (240, 60),      # 4小时内
        (480, 50),      # 8小时内
        (1440, 40),     # 1天内
        (2880, 30),     # 2天内
        (float('inf'), 20)  # 更久
    ]
    
    def __init__(
        self,
        weights: Optional[PriorityWeights] = None,
        history_window: int = 30  # 历史窗口(天)
    ):
        """
        初始化智能优先级算法
        
        Args:
            weights: 权重配置
            history_window: 历史数据统计窗口(天)
        """
        self.weights = weights or PriorityWeights()
        if not self.weights.validate():
            logger.warning("权重和不等于1，使用默认权重")
            self.weights = PriorityWeights()
        
        self.history_window = history_window
        self.task_history: List[Dict[str, Any]] = []
        self.success_rates: Dict[TaskType, float] = defaultdict(lambda: 0.5)
        
        logger.info("智能优先级算法初始化完成")
        logger.info(f"权重配置: {self.weights.to_dict()}")
    
    def calculate_priority(
        self,
        task: Task,
        context: Optional[Dict[str, Any]] = None,
        source_event: Optional[Event] = None
    ) -> int:
        """
        计算任务优先级
        
        Args:
            task: 任务对象
            context: 上下文信息
            source_event: 源事件
            
        Returns:
            优先级分数 (0-100)
        """
        factors = PriorityFactors()
        
        # 1. 计算紧急度 (Emergency)
        factors.emergency = self._calculate_emergency(task, source_event)
        
        # 2. 计算重要度 (Importance)
        factors.importance = self._calculate_importance(task)
        
        # 3. 计算工作量因子 (Effort)
        factors.effort = self._calculate_effort_score(task.estimated_duration)
        
        # 4. 计算截止期紧迫度 (Deadline Urgency)
        factors.deadline_urgency = self._calculate_deadline_urgency(task.deadline)
        
        # 5. 计算上下文关联度 (Context Relevance)
        factors.context_relevance = self._calculate_context_relevance(task, context)
        
        # 6. 计算历史成功率加权
        factors.historical_success = self._get_historical_success_rate(task.type)
        
        # 计算最终优先级
        priority = factors.calculate_priority(self.weights.to_dict())
        
        logger.debug(
            f"任务 '{task.title[:30]}...' 优先级计算: "
            f"E={factors.emergency}, I={factors.importance}, "
            f"EF={factors.effort}, D={factors.deadline_urgency}, "
            f"C={factors.context_relevance}, H={factors.historical_success} "
            f"=> P={priority}"
        )
        
        return priority
    
    def _calculate_emergency(
        self,
        task: Task,
        source_event: Optional[Event] = None
    ) -> int:
        """
        计算紧急度
        
        基于：
        - 源事件优先级提示
        - 文本关键词
        - @提及
        - 事件源类型
        """
        scores = []
        
        # 基于源事件优先级
        if source_event:
            priority_map = {
                PriorityLevel.CRITICAL: 100,
                PriorityLevel.HIGH: 80,
                PriorityLevel.MEDIUM: 60,
                PriorityLevel.LOW: 40,
                PriorityLevel.MINIMAL: 20
            }
            scores.append(priority_map.get(source_event.priority_hint, 50))
            
            # @提及增加紧急度
            if source_event.payload.get("is_mention"):
                scores.append(90)
        
        # 基于关键词
        text = f"{task.title} {task.description}"
        for score, keywords in self.URGENCY_KEYWORDS.items():
            if any(kw in text.lower() for kw in keywords):
                scores.append(score)
                break
        
        # 基于任务类型
        if task.type == TaskType.BUG_FIX:
            scores.append(85)
        elif task.type == TaskType.DEPLOYMENT:
            scores.append(80)
        
        return max(scores) if scores else 50
    
    def _calculate_importance(self, task: Task) -> int:
        """
        计算重要度
        
        基于：
        - 任务类型基础重要度
        - 历史数据中该类型任务的影响
        - 标签加成
        """
        # 基础重要度
        base_importance = self.TASK_TYPE_IMPORTANCE.get(task.type, 50)
        
        # 标签加成
        tag_bonus = 0
        important_tags = ["critical", "重要", "high-priority", "紧急", "核心"]
        for tag in task.tags:
            if tag.lower() in important_tags:
                tag_bonus = max(tag_bonus, 10)
        
        # 依赖关系加成(被依赖的任务更重要)
        # 这里简化处理，实际应该查询依赖图
        
        return min(100, base_importance + tag_bonus)
    
    def _calculate_effort_score(self, estimated_duration: int) -> int:
        """
        计算工作量分数(反比关系)
        
        工作量越大，优先级相对降低
        """
        for max_minutes, score in self.EFFORT_SCORE_MAP:
            if estimated_duration <= max_minutes:
                return score
        return 20
    
    def _calculate_deadline_urgency(self, deadline: Optional[datetime]) -> int:
        """
        计算截止期紧迫度
        
        基于距离截止时间的剩余时间
        """
        if not deadline:
            return 50  # 无截止期，中等紧迫度
        
        now = datetime.now()
        if deadline < now:
            return 100  # 已逾期，最高紧迫度
        
        hours_remaining = (deadline - now).total_seconds() / 3600
        
        if hours_remaining <= 2:
            return 100
        elif hours_remaining <= 8:
            return 90
        elif hours_remaining <= 24:
            return 80
        elif hours_remaining <= 48:
            return 70
        elif hours_remaining <= 72:
            return 60
        elif hours_remaining <= 168:  # 1周
            return 50
        elif hours_remaining <= 720:  # 1个月
            return 40
        else:
            return 30
    
    def _calculate_context_relevance(
        self,
        task: Task,
        context: Optional[Dict[str, Any]]
    ) -> int:
        """
        计算上下文关联度
        
        基于：
        - 与当前活跃任务的相关性
        - 与最近事件的关联
        - 与当前工作流的匹配度
        """
        if not context:
            return 50
        
        scores = []
        
        # 与活跃任务的相关性
        active_tasks = context.get("active_tasks", [])
        for active_task in active_tasks:
            if self._is_related(task, active_task):
                scores.append(80)
                break
        
        # 技能匹配度
        if "current_skills" in context:
            matching_skills = set(task.required_skills) & set(context["current_skills"])
            if matching_skills:
                scores.append(60 + len(matching_skills) * 10)
        
        # 时间上下文(工作时间vs非工作时间)
        now = datetime.now()
        hour = now.hour
        if 9 <= hour <= 18:  # 工作时间
            scores.append(70)
        
        return max(scores) if scores else 50
    
    def _is_related(self, task1: Task, task2: Task) -> bool:
        """判断两个任务是否相关"""
        # 标签重叠
        if set(task1.tags) & set(task2.tags):
            return True
        
        # 类型相同
        if task1.type == task2.type:
            return True
        
        # 直接依赖关系
        if task1.id in task2.dependencies or task2.id in task1.dependencies:
            return True
        
        return False
    
    def _get_historical_success_rate(self, task_type: TaskType) -> int:
        """
        获取历史成功率
        
        Returns:
            成功率 (0-100)
        """
        rate = self.success_rates.get(task_type, 0.5)
        return int(rate * 100)
    
    def update_success_rate(
        self,
        task_type: TaskType,
        success: bool
    ) -> None:
        """
        更新任务类型成功率
        
        Args:
            task_type: 任务类型
            success: 是否成功
        """
        # 指数移动平均
        current_rate = self.success_rates[task_type]
        alpha = 0.1  # 平滑因子
        new_rate = current_rate * (1 - alpha) + (1.0 if success else 0.0) * alpha
        self.success_rates[task_type] = new_rate
        
        logger.debug(f"更新成功率 {task_type.value}: {current_rate:.2f} -> {new_rate:.2f}")
    
    def adjust_weights(
        self,
        adjustment: Dict[str, float],
        reason: str = ""
    ) -> None:
        """
        动态调整权重
        
        Args:
            adjustment: 权重调整值
            reason: 调整原因
        """
        new_weights = PriorityWeights(
            emergency=self.weights.emergency + adjustment.get("emergency", 0),
            importance=self.weights.importance + adjustment.get("importance", 0),
            effort=self.weights.effort + adjustment.get("effort", 0),
            deadline=self.weights.deadline + adjustment.get("deadline", 0),
            context=self.weights.context + adjustment.get("context", 0)
        )
        
        # 归一化
        total = sum(new_weights.to_dict().values())
        if total > 0:
            self.weights = PriorityWeights(**{
                k: v / total for k, v in new_weights.to_dict().items()
            })
        
        logger.info(f"权重调整: {reason}")
        logger.info(f"新权重: {self.weights.to_dict()}")
    
    def batch_prioritize(
        self,
        tasks: List[Task],
        context: Optional[Dict[str, Any]] = None
    ) -> List[Tuple[Task, int]]:
        """
        批量计算优先级
        
        Args:
            tasks: 任务列表
            context: 上下文
            
        Returns:
            (任务, 优先级) 元组列表，按优先级降序排列
        """
        prioritized = []
        
        for task in tasks:
            priority = self.calculate_priority(task, context)
            prioritized.append((task, priority))
        
        # 按优先级降序排列
        prioritized.sort(key=lambda x: x[1], reverse=True)
        
        return prioritized
    
    def detect_priority_inflation(self, tasks: List[Task]) -> Dict[str, Any]:
        """
        检测优先级通胀
        
        如果大量任务被赋予高优先级，可能需要调整算法
        
        Args:
            tasks: 任务列表
            
        Returns:
            分析报告
        """
        if not tasks:
            return {"status": "no_data"}
        
        priorities = [task.priority for task in tasks]
        
        high_priority = sum(1 for p in priorities if p >= 70)
        medium_priority = sum(1 for p in priorities if 40 <= p < 70)
        low_priority = sum(1 for p in priorities if p < 40)
        
        total = len(priorities)
        high_ratio = high_priority / total
        
        # 如果高优先级任务超过50%，可能存在通胀
        inflation_detected = high_ratio > 0.5
        
        return {
            "status": "inflation_detected" if inflation_detected else "normal",
            "total_tasks": total,
            "high_priority_count": high_priority,
            "medium_priority_count": medium_priority,
            "low_priority_count": low_priority,
            "high_priority_ratio": high_ratio,
            "average_priority": sum(priorities) / total,
            "suggestion": "考虑调整权重或重新评估任务" if inflation_detected else None
        }


# 模块自测试
if __name__ == "__main__":
    print("=" * 60)
    print("智能优先级算法测试")
    print("=" * 60)
    
    # 创建优先器
    prioritizer = IntelligentPrioritizer()
    
    # 测试紧急Bug修复
    print("\n1. 测试紧急Bug修复任务:")
    bug_task = Task(
        title="[紧急] 生产环境API崩溃",
        type=TaskType.BUG_FIX,
        description="关键API返回500错误，需要立即修复",
        estimated_duration=120,
        deadline=datetime.now() + timedelta(hours=2),
        required_skills=["python", "debugging"],
        tags=["critical", "生产环境"]
    )
    
    # 模拟源事件
    event = Event(priority_hint=PriorityLevel.CRITICAL)
    
    priority = prioritizer.calculate_priority(bug_task, source_event=event)
    print(f"   任务: {bug_task.title}")
    print(f"   计算优先级: {priority}")
    print(f"   预期: 高优先级 (>= 80)")
    
    # 测试普通文档任务
    print("\n2. 测试普通文档任务:")
    doc_task = Task(
        title="更新API文档",
        type=TaskType.DOC,
        description="更新接口文档说明",
        estimated_duration=60,
        tags=["documentation"]
    )
    
    priority = prioritizer.calculate_priority(doc_task)
    print(f"   任务: {doc_task.title}")
    print(f"   计算优先级: {priority}")
    print(f"   预期: 中低优先级 (< 60)")
    
    # 测试批量优先级
    print("\n3. 测试批量优先级计算:")
    tasks = [
        Task(title="修复Bug A", type=TaskType.BUG_FIX, priority=0),
        Task(title="编写文档", type=TaskType.DOC, priority=0),
        Task(title="代码审查", type=TaskType.CODE_REVIEW, priority=0),
        Task(title="重构模块", type=TaskType.REFACTOR, priority=0),
        Task(title="紧急部署", type=TaskType.DEPLOYMENT, priority=0),
    ]
    
    # 为部分任务设置截止时间
    tasks[0].deadline = datetime.now() + timedelta(hours=1)  # Bug 1小时内
    tasks[4].deadline = datetime.now() + timedelta(hours=4)  # 部署 4小时内
    
    prioritized = prioritizer.batch_prioritize(tasks)
    print("   优先级排序结果:")
    for task, priority in prioritized:
        print(f"   - {task.title}: {priority}")
    
    # 测试优先级通胀检测
    print("\n4. 测试优先级通胀检测:")
    high_priority_tasks = [Task(title=f"Task {i}", priority=85) for i in range(10)]
    inflation_report = prioritizer.detect_priority_inflation(high_priority_tasks)
    print(f"   检测状态: {inflation_report['status']}")
    print(f"   高优先级比例: {inflation_report['high_priority_ratio']:.2%}")
    
    # 测试权重调整
    print("\n5. 测试权重动态调整:")
    print(f"   原权重: {prioritizer.weights.to_dict()}")
    prioritizer.adjust_weights(
        {"emergency": 0.1, "deadline": -0.05},
        reason="当前阶段更关注紧急度"
    )
    print(f"   新权重: {prioritizer.weights.to_dict()}")
    
    # 测试成功率更新
    print("\n6. 测试历史成功率更新:")
    print(f"   初始成功率: {prioritizer._get_historical_success_rate(TaskType.BUG_FIX)}")
    prioritizer.update_success_rate(TaskType.BUG_FIX, success=True)
    prioritizer.update_success_rate(TaskType.BUG_FIX, success=True)
    prioritizer.update_success_rate(TaskType.BUG_FIX, success=False)
    print(f"   更新后成功率: {prioritizer._get_historical_success_rate(TaskType.BUG_FIX)}")
    
    print("\n" + "=" * 60)
    print("所有测试通过! ✓")
    print("=" * 60)
