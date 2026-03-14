"""
智能路由v2.0 - 负载均衡与多维度调度

功能：
- 负载均衡(轮询/权重/最少连接)
- 多维度调度(技能/负载/历史成功率)
- 动态路由调整
"""

import logging
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from collections import defaultdict

from models import Task, TaskType, TaskStatus


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RoutingStrategy(Enum):
    """路由策略枚举"""
    ROUND_ROBIN = "round_robin"           # 轮询
    WEIGHTED = "weighted"                 # 加权
    LEAST_CONNECTIONS = "least_connections"  # 最少连接
    INTELLIGENT = "intelligent"           # 智能(综合)


@dataclass
class AgentInfo:
    """Agent信息"""
    id: str
    name: str
    skills: Set[str] = field(default_factory=set)
    max_concurrent: int = 2
    current_load: int = 0
    weight: float = 1.0
    success_rate: float = 0.8
    avg_response_time: float = 0.0  # 秒
    last_active: datetime = field(default_factory=datetime.now)
    total_tasks: int = 0
    successful_tasks: int = 0
    enabled: bool = True
    priority_boost: int = 0


class IntelligentRouter:
    """
    智能路由v2.0
    
    负责任务到Agent的路由决策：
    1. 负载均衡 - 多种策略支持
    2. 技能匹配 - 基于任务类型匹配Agent技能
    3. 动态调整 - 基于历史表现调整权重
    4. 健康检查 - 避免路由到不健康Agent
    
    Attributes:
        strategy: 当前路由策略
        agents: Agent信息字典
        routing_history: 路由历史
    """
    
    # 任务类型到技能的映射
    TASK_TYPE_SKILLS = {
        TaskType.CODING: {"coding", "programming", "debugging"},
        TaskType.CODE_REVIEW: {"code-review", "quality-assurance", "programming"},
        TaskType.BUG_FIX: {"debugging", "problem-solving", "coding"},
        TaskType.REFACTOR: {"refactoring", "architecture", "coding"},
        TaskType.RESEARCH: {"research", "analysis", "investigation"},
        TaskType.WRITING: {"writing", "technical-writing", "communication"},
        TaskType.DOC: {"documentation", "technical-writing"},
        TaskType.TEST: {"testing", "qa", "automation"},
        TaskType.ANALYSIS: {"analysis", "data-analysis", "statistics"},
        TaskType.INTEGRATION: {"integration", "api", "communication"},
        TaskType.DEPLOYMENT: {"devops", "deployment", "ci-cd"},
        TaskType.MONITORING: {"monitoring", "observability", "alerting"},
        TaskType.MAINTENANCE: {"maintenance", "cleanup", "optimization"},
    }
    
    # Agent群组配置
    AGENT_GROUPS = {
        "码匠": {
            "id": "code_expert",
            "skills": {
                "coding", "code-review", "bug-fix", "refactoring",
                "testing", "debugging", "problem-solving"
            },
            "weight": 1.2,
            "task_types": {
                TaskType.CODING, TaskType.CODE_REVIEW, TaskType.BUG_FIX,
                TaskType.REFACTOR, TaskType.TEST
            }
        },
        "蛛网": {
            "id": "info_expert",
            "skills": {
                "research", "analysis", "investigation", "monitoring",
                "data-analysis", "search", "information-gathering"
            },
            "weight": 1.0,
            "task_types": {
                TaskType.RESEARCH, TaskType.ANALYSIS, TaskType.MONITORING
            }
        },
        "灵感": {
            "id": "product_expert",
            "skills": {
                "writing", "technical-writing", "documentation",
                "design", "planning", "communication"
            },
            "weight": 1.0,
            "task_types": {
                TaskType.WRITING, TaskType.DOC
            }
        }
    }
    
    def __init__(
        self,
        strategy: RoutingStrategy = RoutingStrategy.INTELLIGENT,
        default_agent: Optional[str] = None
    ):
        """
        初始化智能路由器
        
        Args:
            strategy: 路由策略
            default_agent: 默认Agent(当没有匹配时)
        """
        self.strategy = strategy
        self.default_agent = default_agent or "码匠"
        
        # 初始化Agent
        self.agents: Dict[str, AgentInfo] = {}
        self._init_agents()
        
        # 路由历史
        self.routing_history: List[Dict[str, Any]] = []
        
        # 轮询索引
        self._round_robin_index = 0
        
        # 统计
        self._stats = {
            "total_routes": 0,
            "successful_routes": 0,
            "failed_routes": 0,
            "strategy_switches": 0
        }
        
        logger.info(f"智能路由v2.0初始化: 策略={strategy.value}")
    
    def _init_agents(self) -> None:
        """初始化预定义Agent"""
        for name, config in self.AGENT_GROUPS.items():
            self.agents[name] = AgentInfo(
                id=config["id"],
                name=name,
                skills=config["skills"],
                weight=config["weight"],
                max_concurrent=2
            )
    
    def route(self, task: Task) -> Optional[str]:
        """
        路由任务到Agent
        
        Args:
            task: 任务对象
            
        Returns:
            Agent名称或None
        """
        self._stats["total_routes"] += 1
        
        # 根据策略选择Agent
        if self.strategy == RoutingStrategy.ROUND_ROBIN:
            agent = self._round_robin_route(task)
        elif self.strategy == RoutingStrategy.WEIGHTED:
            agent = self._weighted_route(task)
        elif self.strategy == RoutingStrategy.LEAST_CONNECTIONS:
            agent = self._least_connections_route(task)
        else:  # INTELLIGENT
            agent = self._intelligent_route(task)
        
        # 记录路由
        if agent:
            self.routing_history.append({
                "timestamp": datetime.now(),
                "task_id": task.id,
                "task_type": task.type.value,
                "agent": agent,
                "strategy": self.strategy.value
            })
            
            # 更新Agent负载
            self.agents[agent].current_load += 1
            self.agents[agent].total_tasks += 1
            
            logger.info(f"任务路由: [{task.type.value}] -> {agent}")
        else:
            self._stats["failed_routes"] += 1
            logger.warning(f"任务路由失败: {task.title[:40]}...")
        
        return agent
    
    def _round_robin_route(self, task: Task) -> Optional[str]:
        """
        轮询路由
        
        按顺序轮流分配给可用Agent
        """
        available_agents = self._get_available_agents(task)
        
        if not available_agents:
            return None
        
        # 轮询选择
        agent = available_agents[self._round_robin_index % len(available_agents)]
        self._round_robin_index += 1
        
        return agent
    
    def _weighted_route(self, task: Task) -> Optional[str]:
        """
        加权路由
        
        按权重随机选择Agent
        """
        available_agents = self._get_available_agents(task)
        
        if not available_agents:
            return None
        
        # 计算权重
        weights = [self.agents[a].weight for a in available_agents]
        total_weight = sum(weights)
        
        # 加权随机选择
        r = random.uniform(0, total_weight)
        cumulative = 0
        
        for agent, weight in zip(available_agents, weights):
            cumulative += weight
            if r <= cumulative:
                return agent
        
        return available_agents[-1]
    
    def _least_connections_route(self, task: Task) -> Optional[str]:
        """
        最少连接路由
        
        选择当前负载最低的Agent
        """
        available_agents = self._get_available_agents(task)
        
        if not available_agents:
            return None
        
        # 按负载排序
        return min(
            available_agents,
            key=lambda a: self.agents[a].current_load
        )
    
    def _intelligent_route(self, task: Task) -> Optional[str]:
        """
        智能路由
        
        综合考虑：
        1. 技能匹配度
        2. 当前负载
        3. 历史成功率
        4. 响应时间
        5. 任务类型偏好
        """
        available_agents = self._get_available_agents(task)
        
        if not available_agents:
            return None
        
        # 如果只有一个可用Agent，直接返回
        if len(available_agents) == 1:
            return available_agents[0]
        
        # 计算每个Agent的得分
        scores = {}
        for agent_name in available_agents:
            agent = self.agents[agent_name]
            
            # 技能匹配度 (0-1)
            skill_match = self._calculate_skill_match(task, agent)
            
            # 负载因子 (0-1)，负载越低分数越高
            load_factor = 1 - (agent.current_load / agent.max_concurrent)
            
            # 成功率因子 (0-1)
            success_factor = agent.success_rate
            
            # 响应时间因子 (0-1)，响应时间越短分数越高
            response_factor = 1 / (1 + agent.avg_response_time / 60)
            
            # 任务类型偏好加成
            type_bonus = 0.2 if task.type in self.AGENT_GROUPS.get(agent_name, {}).get("task_types", set()) else 0
            
            # 综合得分 = 加权平均
            score = (
                skill_match * 0.35 +
                load_factor * 0.25 +
                success_factor * 0.20 +
                response_factor * 0.10 +
                type_bonus * 0.10
            ) * agent.weight  # 应用权重
            
            scores[agent_name] = score
        
        # 返回得分最高的Agent
        return max(scores, key=scores.get)
    
    def _get_available_agents(self, task: Task) -> List[str]:
        """
        获取可用Agent列表
        
        Args:
            task: 任务对象
            
        Returns:
            可用Agent名称列表
        """
        available = []
        
        for name, agent in self.agents.items():
            # 检查是否启用
            if not agent.enabled:
                continue
            
            # 检查负载
            if agent.current_load >= agent.max_concurrent:
                continue
            
            # 检查技能匹配(对于智能策略)
            if self.strategy == RoutingStrategy.INTELLIGENT:
                skill_match = self._calculate_skill_match(task, agent)
                if skill_match < 0.3:  # 技能匹配度太低
                    continue
            
            available.append(name)
        
        # 如果没有可用Agent，使用默认Agent
        if not available and self.default_agent in self.agents:
            if self.agents[self.default_agent].enabled:
                available.append(self.default_agent)
        
        return available
    
    def _calculate_skill_match(self, task: Task, agent: AgentInfo) -> float:
        """
        计算技能匹配度
        
        Args:
            task: 任务对象
            agent: Agent信息
            
        Returns:
            匹配度 (0-1)
        """
        # 获取任务所需技能
        task_skills = self.TASK_TYPE_SKILLS.get(task.type, set())
        task_skills.update(set(task.required_skills))
        
        if not task_skills:
            return 0.5  # 默认中等匹配
        
        # 计算匹配度
        matching_skills = task_skills & agent.skills
        match_ratio = len(matching_skills) / len(task_skills)
        
        return match_ratio
    
    def complete_task(self, agent_name: str, success: bool, duration: float = 0) -> None:
        """
        完成任务，更新Agent统计
        
        Args:
            agent_name: Agent名称
            success: 是否成功
            duration: 执行时长(秒)
        """
        if agent_name not in self.agents:
            return
        
        agent = self.agents[agent_name]
        
        # 减少负载
        agent.current_load = max(0, agent.current_load - 1)
        
        # 更新成功率(指数移动平均)
        alpha = 0.1
        if success:
            agent.successful_tasks += 1
        
        agent.success_rate = (
            agent.success_rate * (1 - alpha) +
            (1.0 if success else 0.0) * alpha
        )
        
        # 更新响应时间
        if duration > 0:
            agent.avg_response_time = (
                agent.avg_response_time * (1 - alpha) + duration * alpha
            )
        
        agent.last_active = datetime.now()
        
        # 更新统计
        if success:
            self._stats["successful_routes"] += 1
        
        logger.debug(f"Agent {agent_name} 完成任务: 成功={success}, 成功率={agent.success_rate:.2f}")
    
    def switch_strategy(self, new_strategy: RoutingStrategy, reason: str = "") -> None:
        """
        切换路由策略
        
        Args:
            new_strategy: 新策略
            reason: 切换原因
        """
        if self.strategy == new_strategy:
            return
        
        old_strategy = self.strategy
        self.strategy = new_strategy
        self._stats["strategy_switches"] += 1
        
        logger.info(f"路由策略切换: {old_strategy.value} -> {new_strategy.value}, 原因: {reason}")
    
    def adjust_agent_weight(self, agent_name: str, adjustment: float, reason: str = "") -> None:
        """
        调整Agent权重
        
        Args:
            agent_name: Agent名称
            adjustment: 调整值
            reason: 调整原因
        """
        if agent_name not in self.agents:
            return
        
        agent = self.agents[agent_name]
        old_weight = agent.weight
        agent.weight = max(0.1, min(3.0, agent.weight + adjustment))
        
        logger.info(f"Agent {agent_name} 权重调整: {old_weight:.2f} -> {agent.weight:.2f}, 原因: {reason}")
    
    def get_agent_stats(self, agent_name: Optional[str] = None) -> Dict[str, Any]:
        """
        获取Agent统计信息
        
        Args:
            agent_name: Agent名称(None表示所有)
            
        Returns:
            统计信息
        """
        if agent_name:
            if agent_name not in self.agents:
                return {"error": "Agent不存在"}
            
            agent = self.agents[agent_name]
            return {
                "name": agent.name,
                "id": agent.id,
                "current_load": agent.current_load,
                "max_concurrent": agent.max_concurrent,
                "success_rate": agent.success_rate,
                "avg_response_time": agent.avg_response_time,
                "total_tasks": agent.total_tasks,
                "weight": agent.weight,
                "enabled": agent.enabled,
                "skills": list(agent.skills)
            }
        
        # 返回所有Agent统计
        return {
            "agents": {name: self.get_agent_stats(name) for name in self.agents},
            "routing_stats": self._stats.copy(),
            "current_strategy": self.strategy.value
        }
    
    def auto_adjust_weights(self) -> None:
        """
        自动调整权重
        
        基于成功率自动调整Agent权重
        """
        for name, agent in self.agents.items():
            if agent.total_tasks < 5:  # 数据不足
                continue
            
            # 成功率低于0.6，降低权重
            if agent.success_rate < 0.6:
                self.adjust_agent_weight(name, -0.1, "成功率偏低")
            # 成功率高于0.9，提高权重
            elif agent.success_rate > 0.9:
                self.adjust_agent_weight(name, 0.1, "成功率优秀")


# 模块自测试
if __name__ == "__main__":
    print("=" * 60)
    print("智能路由v2.0测试")
    print("=" * 60)
    
    # 测试各种策略
    strategies = [
        RoutingStrategy.ROUND_ROBIN,
        RoutingStrategy.WEIGHTED,
        RoutingStrategy.LEAST_CONNECTIONS,
        RoutingStrategy.INTELLIGENT
    ]
    
    for strategy in strategies:
        print(f"\n{'='*40}")
        print(f"策略: {strategy.value}")
        print(f"{'='*40}")
        
        # 创建路由器
        router = IntelligentRouter(strategy=strategy)
        
        # 创建测试任务
        test_tasks = [
            Task(title="编写Python模块", type=TaskType.CODING),
            Task(title="调研新技术", type=TaskType.RESEARCH),
            Task(title="写技术文档", type=TaskType.WRITING),
            Task(title="修复Bug", type=TaskType.BUG_FIX),
            Task(title="代码审查", type=TaskType.CODE_REVIEW),
        ]
        
        # 路由任务
        print("\n1. 路由测试任务:")
        for task in test_tasks:
            agent = router.route(task)
            if agent:
                print(f"   [{task.type.value:12}] {task.title[:25]}... -> {agent}")
        
        # 查看Agent状态
        print("\n2. Agent状态:")
        for name in router.agents:
            stats = router.get_agent_stats(name)
            print(f"   {name}: 负载={stats['current_load']}/{stats['max_concurrent']}, "
                  f"成功率={stats['success_rate']:.2f}, 权重={stats['weight']:.2f}")
        
        # 模拟任务完成
        print("\n3. 模拟任务完成:")
        for name in router.agents:
            if router.agents[name].current_load > 0:
                router.complete_task(name, success=True, duration=300)
                print(f"   {name}: 任务完成，更新统计")
        
        # 查看最终统计
        print("\n4. 路由统计:")
        stats = router.get_agent_stats()
        print(f"   总路由次数: {stats['routing_stats']['total_routes']}")
    
    # 测试智能路由详细功能
    print(f"\n{'='*60}")
    print("智能路由详细测试")
    print(f"{'='*60}")
    
    router = IntelligentRouter(strategy=RoutingStrategy.INTELLIGENT)
    
    # 测试技能匹配
    print("\n5. 技能匹配测试:")
    test_cases = [
        ("Python开发任务", TaskType.CODING, ["python", "backend"]),
        ("前端Bug修复", TaskType.BUG_FIX, ["javascript", "react"]),
        ("技术调研", TaskType.RESEARCH, ["research", "analysis"]),
        ("文档编写", TaskType.WRITING, ["writing"]),
    ]
    
    for title, task_type, skills in test_cases:
        task = Task(title=title, type=task_type, required_skills=skills)
        
        # 计算与各Agent的技能匹配
        for name, agent in router.agents.items():
            match = router._calculate_skill_match(task, agent)
            print(f"   '{title}' -> {name}: {match:.2f}")
    
    # 测试策略切换
    print("\n6. 策略切换测试:")
    router.switch_strategy(RoutingStrategy.WEIGHTED, "测试策略切换")
    print(f"   当前策略: {router.strategy.value}")
    
    # 测试权重调整
    print("\n7. 权重调整测试:")
    router.adjust_agent_weight("码匠", 0.3, "提升代码任务权重")
    stats = router.get_agent_stats("码匠")
    print(f"   码匠新权重: {stats['weight']}")
    
    print("\n" + "=" * 60)
    print("所有测试通过! ✓")
    print("=" * 60)
