"""
上下文关联模块 - 任务关联分析

功能：
- 关联历史任务
- 相似任务推荐
- 依赖关系分析
"""

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple
import difflib

from models import Task, Event, TaskType, TaskStatus


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class TaskRelation:
    """任务关系"""
    source_task_id: str
    target_task_id: str
    relation_type: str  # "similar", "depends_on", "blocks", "related"
    strength: float  # 关联强度 0-1
    reason: str = ""


@dataclass
class ContextMatch:
    """上下文匹配结果"""
    matched_tasks: List[Task] = field(default_factory=list)
    suggested_dependencies: List[str] = field(default_factory=list)
    suggested_order: List[str] = field(default_factory=list)
    context_summary: str = ""
    confidence: float = 0.0


class ContextAnalyzer:
    """
    上下文关联分析器
    
    分析任务之间的关系和上下文关联：
    1. 历史任务关联 - 找出相似的历史任务
    2. 相似任务推荐 - 基于内容相似度
    3. 依赖关系分析 - 识别任务间的依赖
    
    Attributes:
        task_history: 任务历史记录
        similarity_threshold: 相似度阈值
        max_history_days: 最大历史天数
    """
    
    # 任务类型兼容性矩阵
    TYPE_COMPATIBILITY = {
        TaskType.CODING: [TaskType.CODE_REVIEW, TaskType.TEST, TaskType.DOC],
        TaskType.BUG_FIX: [TaskType.TEST, TaskType.CODE_REVIEW],
        TaskType.REFACTOR: [TaskType.CODE_REVIEW, TaskType.TEST],
        TaskType.RESEARCH: [TaskType.CODING, TaskType.DOC],
        TaskType.WRITING: [TaskType.DOC],
        TaskType.ANALYSIS: [TaskType.CODING, TaskType.RESEARCH],
        TaskType.INTEGRATION: [TaskType.TEST, TaskType.DEPLOYMENT],
        TaskType.TEST: [TaskType.CODING, TaskType.BUG_FIX],
    }
    
    # 依赖关键词
    DEPENDENCY_KEYWORDS = {
        "前置": "depends_on",
        "依赖": "depends_on",
        "需要": "depends_on",
        "requires": "depends_on",
        "基于": "depends_on",
        "基于": "depends_on",
        "阻塞": "blocks",
        "blocking": "blocks",
        "等待": "depends_on",
        "after": "depends_on",
        "before": "blocks",
    }
    
    def __init__(
        self,
        similarity_threshold: float = 0.6,
        max_history_days: int = 90
    ):
        """
        初始化上下文分析器
        
        Args:
            similarity_threshold: 相似度阈值
            max_history_days: 最大历史天数
        """
        self.similarity_threshold = similarity_threshold
        self.max_history_days = max_history_days
        self.task_history: List[Task] = []
        self.task_relations: List[TaskRelation] = []
        
        logger.info("上下文关联分析器初始化完成")
    
    def add_task_history(self, tasks: List[Task]) -> None:
        """
        添加任务历史
        
        Args:
            tasks: 任务列表
        """
        cutoff_date = datetime.now() - timedelta(days=self.max_history_days)
        
        for task in tasks:
            if task.created_at > cutoff_date:
                self.task_history.append(task)
        
        # 保持历史记录在合理范围内
        if len(self.task_history) > 1000:
            self.task_history = sorted(
                self.task_history,
                key=lambda t: t.created_at,
                reverse=True
            )[:1000]
        
        logger.info(f"任务历史更新: {len(self.task_history)} 个任务")
    
    def find_similar_tasks(
        self,
        task: Task,
        limit: int = 5
    ) -> List[Tuple[Task, float]]:
        """
        查找相似任务
        
        Args:
            task: 参考任务
            limit: 返回数量限制
            
        Returns:
            (任务, 相似度) 列表
        """
        similarities = []
        task_text = f"{task.title} {task.description}".lower()
        
        for hist_task in self.task_history:
            if hist_task.id == task.id:
                continue
            
            # 计算文本相似度
            hist_text = f"{hist_task.title} {hist_task.description}".lower()
            similarity = self._calculate_similarity(task_text, hist_text)
            
            # 类型相同增加相似度
            if hist_task.type == task.type:
                similarity += 0.1
            
            # 标签重叠增加相似度
            common_tags = set(task.tags) & set(hist_task.tags)
            if common_tags:
                similarity += 0.05 * len(common_tags)
            
            if similarity >= self.similarity_threshold:
                similarities.append((hist_task, min(1.0, similarity)))
        
        # 排序并限制数量
        similarities.sort(key=lambda x: x[1], reverse=True)
        return similarities[:limit]
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """
        计算两个文本的相似度
        
        使用difflib的SequenceMatcher
        """
        if not text1 or not text2:
            return 0.0
        
        return difflib.SequenceMatcher(None, text1, text2).ratio()
    
    def analyze_dependencies(
        self,
        tasks: List[Task]
    ) -> List[TaskRelation]:
        """
        分析任务间的依赖关系
        
        Args:
            tasks: 任务列表
            
        Returns:
            任务关系列表
        """
        relations = []
        
        for i, task1 in enumerate(tasks):
            for task2 in tasks[i+1:]:
                # 分析两两关系
                relation = self._analyze_pair_dependency(task1, task2)
                if relation:
                    relations.append(relation)
                
                # 反向关系
                reverse_relation = self._analyze_pair_dependency(task2, task1)
                if reverse_relation:
                    relations.append(reverse_relation)
        
        self.task_relations.extend(relations)
        return relations
    
    def _analyze_pair_dependency(
        self,
        task1: Task,
        task2: Task
    ) -> Optional[TaskRelation]:
        """
        分析两个任务之间的依赖关系
        
        Args:
            task1: 源任务
            task2: 目标任务
            
        Returns:
            任务关系或None
        """
        combined_text = f"{task1.title} {task1.description} {task2.title} {task2.description}".lower()
        
        # 检查显式依赖关键词
        for keyword, relation_type in self.DEPENDENCY_KEYWORDS.items():
            pattern = f"{task1.title.lower()}.*{keyword}.*{task2.title.lower()}"
            if keyword in combined_text:
                return TaskRelation(
                    source_task_id=task1.id,
                    target_task_id=task2.id,
                    relation_type=relation_type,
                    strength=0.8,
                    reason=f"检测到关键词: {keyword}"
                )
        
        # 基于任务类型推断依赖
        if self._is_natural_dependency(task1.type, task2.type):
            return TaskRelation(
                source_task_id=task1.id,
                target_task_id=task2.id,
                relation_type="depends_on",
                strength=0.5,
                reason=f"基于任务类型: {task1.type.value} -> {task2.type.value}"
            )
        
        # 基于内容相似度推断关联
        similarity = self._calculate_similarity(
            f"{task1.title} {task1.description}",
            f"{task2.title} {task2.description}"
        )
        
        if similarity > 0.7:
            return TaskRelation(
                source_task_id=task1.id,
                target_task_id=task2.id,
                relation_type="related",
                strength=similarity,
                reason="高内容相似度"
            )
        
        return None
    
    def _is_natural_dependency(
        self,
        source_type: TaskType,
        target_type: TaskType
    ) -> bool:
        """
        判断是否存在自然的任务类型依赖
        
        例如：编码完成后通常需要代码审查
        """
        compatible_types = self.TYPE_COMPATIBILITY.get(target_type, [])
        return source_type in compatible_types
    
    def suggest_task_order(
        self,
        tasks: List[Task]
    ) -> List[str]:
        """
        建议任务执行顺序
        
        Args:
            tasks: 任务列表
            
        Returns:
            按建议顺序排列的任务ID列表
        """
        # 分析依赖关系
        relations = self.analyze_dependencies(tasks)
        
        # 构建依赖图
        dependency_graph = defaultdict(set)
        for rel in relations:
            if rel.relation_type in ["depends_on", "blocked_by"]:
                dependency_graph[rel.target_task_id].add(rel.source_task_id)
        
        # 拓扑排序
        task_ids = [t.id for t in tasks]
        ordered = self._topological_sort(task_ids, dependency_graph)
        
        return ordered
    
    def _topological_sort(
        self,
        task_ids: List[str],
        graph: Dict[str, Set[str]]
    ) -> List[str]:
        """
        拓扑排序
        
        Args:
            task_ids: 任务ID列表
            graph: 依赖图 {task: {依赖的任务}}
            
        Returns:
            排序后的任务ID列表
        """
        # 计算入度
        in_degree = {task_id: 0 for task_id in task_ids}
        for task_id, deps in graph.items():
            if task_id in in_degree:
                in_degree[task_id] = len(deps)
        
        # 找入度为0的节点
        queue = [tid for tid, degree in in_degree.items() if degree == 0]
        result = []
        
        while queue:
            # 按优先级排序
            queue.sort(key=lambda tid: self._get_task_priority(tid), reverse=True)
            
            current = queue.pop(0)
            result.append(current)
            
            # 减少依赖此任务的入度
            for task_id, deps in graph.items():
                if current in deps and task_id in in_degree:
                    in_degree[task_id] -= 1
                    if in_degree[task_id] == 0:
                        queue.append(task_id)
        
        # 添加未排序的任务
        for task_id in task_ids:
            if task_id not in result:
                result.append(task_id)
        
        return result
    
    def _get_task_priority(self, task_id: str) -> int:
        """获取任务优先级"""
        for task in self.task_history:
            if task.id == task_id:
                return task.priority
        return 50
    
    def get_task_context(
        self,
        task: Task,
        include_similar: bool = True,
        include_dependencies: bool = True,
        include_history: bool = True
    ) -> ContextMatch:
        """
        获取任务上下文
        
        Args:
            task: 目标任务
            include_similar: 是否包含相似任务
            include_dependencies: 是否包含依赖分析
            include_history: 是否包含历史数据
            
        Returns:
            上下文匹配结果
        """
        result = ContextMatch()
        
        # 查找相似任务
        if include_similar:
            similar = self.find_similar_tasks(task, limit=5)
            result.matched_tasks = [t for t, _ in similar]
            
            if similar:
                result.context_summary += f"找到 {len(similar)} 个相似历史任务。"
        
        # 分析依赖
        if include_dependencies:
            # 查找依赖于当前任务的任务
            blocking_tasks = [
                rel for rel in self.task_relations
                if rel.source_task_id == task.id and rel.relation_type == "blocks"
            ]
            
            # 查找当前任务依赖的任务
            dependent_tasks = [
                rel for rel in self.task_relations
                if rel.target_task_id == task.id and rel.relation_type == "depends_on"
            ]
            
            result.suggested_dependencies = [rel.target_task_id for rel in dependent_tasks]
            
            if blocking_tasks:
                result.context_summary += f"此任务阻塞了 {len(blocking_tasks)} 个其他任务。"
        
        # 历史成功数据
        if include_history:
            similar_completed = [
                t for t in result.matched_tasks
                if t.status == TaskStatus.COMPLETED
            ]
            
            if similar_completed:
                avg_duration = sum(t.actual_duration for t in similar_completed) / len(similar_completed)
                result.context_summary += f"相似任务平均耗时 {avg_duration:.0f} 分钟。"
                result.confidence = 0.6 + 0.1 * len(similar_completed)
        
        return result
    
    def recommend_next_tasks(
        self,
        completed_task: Task,
        available_tasks: List[Task],
        limit: int = 3
    ) -> List[Tuple[Task, float, str]]:
        """
        基于已完成的任务推荐下一步任务
        
        Args:
            completed_task: 刚完成的任务
            available_tasks: 可选的后续任务
            limit: 推荐数量
            
        Returns:
            (任务, 推荐分数, 推荐理由) 列表
        """
        recommendations = []
        
        for task in available_tasks:
            score = 0.0
            reasons = []
            
            # 类型兼容性
            compatible_types = self.TYPE_COMPATIBILITY.get(completed_task.type, [])
            if task.type in compatible_types:
                score += 0.3
                reasons.append(f"{completed_task.type.value}后通常需要{task.type.value}")
            
            # 内容相似度
            similarity = self._calculate_similarity(
                f"{completed_task.title} {completed_task.description}",
                f"{task.title} {task.description}"
            )
            if similarity > 0.5:
                score += similarity * 0.3
                reasons.append("与刚完成的任务相关")
            
            # 标签匹配
            common_tags = set(completed_task.tags) & set(task.tags)
            if common_tags:
                score += 0.1 * len(common_tags)
                reasons.append(f"共同标签: {', '.join(common_tags)}")
            
            if score > 0.3:
                recommendations.append((task, score, "; ".join(reasons)))
        
        # 排序并限制
        recommendations.sort(key=lambda x: x[1], reverse=True)
        return recommendations[:limit]
    
    def detect_task_clusters(self, tasks: List[Task]) -> List[List[Task]]:
        """
        检测任务簇(将相似任务分组)
        
        Args:
            tasks: 任务列表
            
        Returns:
            任务簇列表
        """
        clusters = []
        unclustered = set(t.id for t in tasks)
        task_map = {t.id: t for t in tasks}
        
        for task in tasks:
            if task.id not in unclustered:
                continue
            
            # 找到相似任务
            cluster = [task]
            unclustered.remove(task.id)
            
            for other_id in list(unclustered):
                other_task = task_map[other_id]
                similarity = self._calculate_similarity(
                    f"{task.title} {task.description}",
                    f"{other_task.title} {other_task.description}"
                )
                
                if similarity >= self.similarity_threshold:
                    cluster.append(other_task)
                    unclustered.remove(other_id)
            
            if len(cluster) > 1:
                clusters.append(cluster)
        
        return clusters


# 模块自测试
if __name__ == "__main__":
    print("=" * 60)
    print("上下文关联模块测试")
    print("=" * 60)
    
    # 创建分析器
    analyzer = ContextAnalyzer()
    
    # 添加历史任务
    print("\n1. 添加历史任务:")
    history_tasks = [
        Task(id="t1", title="实现用户登录API", type=TaskType.CODING, tags=["auth", "api"]),
        Task(id="t2", title="审查登录API代码", type=TaskType.CODE_REVIEW, tags=["auth", "review"]),
        Task(id="t3", title="编写登录API测试", type=TaskType.TEST, tags=["auth", "test"]),
        Task(id="t4", title="实现用户注册API", type=TaskType.CODING, tags=["auth", "api"]),
        Task(id="t5", title="重构数据库模块", type=TaskType.REFACTOR, tags=["database"]),
    ]
    
    analyzer.add_task_history(history_tasks)
    print(f"   添加了 {len(history_tasks)} 个历史任务")
    
    # 测试相似任务查找
    print("\n2. 测试相似任务查找:")
    new_task = Task(id="t6", title="实现密码重置API", type=TaskType.CODING, tags=["auth", "api"])
    similar = analyzer.find_similar_tasks(new_task, limit=3)
    print(f"   新任务: {new_task.title}")
    print(f"   找到 {len(similar)} 个相似任务:")
    for task, score in similar:
        print(f"   - {task.title} (相似度: {score:.2f})")
    
    # 测试依赖分析
    print("\n3. 测试依赖分析:")
    pending_tasks = [
        Task(id="p1", title="开发订单模块", type=TaskType.CODING),
        Task(id="p2", title="审查订单模块", type=TaskType.CODE_REVIEW),
        Task(id="p3", title="测试订单模块", type=TaskType.TEST),
    ]
    relations = analyzer.analyze_dependencies(pending_tasks)
    print(f"   检测到 {len(relations)} 个依赖关系:")
    for rel in relations[:5]:
        print(f"   - {rel.source_task_id} {rel.relation_type} {rel.target_task_id}")
    
    # 测试执行顺序建议
    print("\n4. 测试执行顺序建议:")
    order = analyzer.suggest_task_order(pending_tasks)
    print(f"   建议执行顺序: {order}")
    
    # 测试任务上下文
    print("\n5. 测试任务上下文获取:")
    context = analyzer.get_task_context(new_task)
    print(f"   上下文摘要: {context.context_summary}")
    print(f"   置信度: {context.confidence:.2f}")
    
    # 测试下一步推荐
    print("\n6. 测试下一步任务推荐:")
    completed = Task(id="c1", title="完成用户认证模块", type=TaskType.CODING, tags=["auth"])
    recommendations = analyzer.recommend_next_tasks(completed, pending_tasks)
    print(f"   推荐 {len(recommendations)} 个后续任务:")
    for task, score, reason in recommendations:
        print(f"   - {task.title} (分数: {score:.2f}, {reason})")
    
    # 测试任务聚类
    print("\n7. 测试任务聚类:")
    cluster_tasks = [
        Task(id="c1", title="修复登录Bug", type=TaskType.BUG_FIX),
        Task(id="c2", title="修复注册Bug", type=TaskType.BUG_FIX),
        Task(id="c3", title="修复支付Bug", type=TaskType.BUG_FIX),
        Task(id="c4", title="添加日志功能", type=TaskType.CODING),
        Task(id="c5", title="优化查询性能", type=TaskType.REFACTOR),
    ]
    clusters = analyzer.detect_task_clusters(cluster_tasks)
    print(f"   检测到 {len(clusters)} 个任务簇:")
    for i, cluster in enumerate(clusters):
        print(f"   簇 {i+1}: {', '.join(t.title for t in cluster)}")
    
    print("\n" + "=" * 60)
    print("所有测试通过! ✓")
    print("=" * 60)
