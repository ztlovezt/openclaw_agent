"""
智能任务发现器 - 统一入口与多源聚合

整合所有发现器，提供统一的任务发现入口：
- 多源聚合(文件系统、飞书、Git、定时、AI推理)
- 去重合并
- 统一事件流
"""

import asyncio
import logging
from collections import deque
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from models import (
    Task, Event, TaskType, TaskStatus, EventSource,
    DiscoveryContext, AnalysisResult, PriorityFactors
)
from filesystem_discoverer import FileSystemDiscoverer
from feishu_discoverer import FeishuDiscoverer
from enhanced_scheduled_discoverer import EnhancedScheduledDiscoverer
from ai_inference_discoverer import AIInferenceDiscoverer
from task_analyzer import TaskAnalyzer
from intelligent_prioritizer import IntelligentPrioritizer
from context_analyzer import ContextAnalyzer


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class IntelligentTaskDiscoverer:
    """
    智能任务发现器 - 主发现器
    
    整合所有发现源，提供：
    1. 统一事件流 - 汇集所有来源的事件
    2. 智能去重 - 基于内容相似度去重
    3. 自动分析 - 调用分析器生成任务
    4. 上下文维护 - 维护发现上下文
    
    Attributes:
        context: 发现上下文
        discoverers: 子发现器字典
        event_queue: 事件队列
        task_queue: 任务队列
        event_handlers: 事件处理器列表
        task_handlers: 任务处理器列表
    """
    
    def __init__(
        self,
        workspace_path: str,
        config: Optional[Dict[str, Any]] = None
    ):
        """
        初始化智能任务发现器
        
        Args:
            workspace_path: 工作空间路径
            config: 配置字典
        """
        self.workspace_path = workspace_path
        self.config = config or {}
        
        # 初始化上下文
        self.context = DiscoveryContext(workspace_path=workspace_path)
        
        # 初始化分析组件
        self.task_analyzer = TaskAnalyzer()
        self.prioritizer = IntelligentPrioritizer()
        self.context_analyzer = ContextAnalyzer()
        
        # 初始化发现器
        self.discoverers: Dict[str, Any] = {}
        self._init_discoverers()
        
        # 事件和任务队列
        self.event_queue: deque = deque(maxlen=1000)
        self.task_queue: deque = deque(maxlen=500)
        
        # 处理器
        self.event_handlers: List[Callable[[Event], None]] = []
        self.task_handlers: List[Callable[[Task], None]] = []
        
        # 去重记录
        self._recent_event_signatures: Set[str] = set()
        self._dedup_window = timedelta(minutes=5)
        
        # 运行状态
        self._running = False
        self._ai_inference_task: Optional[asyncio.Task] = None
        
        logger.info("智能任务发现器初始化完成")
    
    def _init_discoverers(self) -> None:
        """初始化所有子发现器"""
        # 文件系统发现器
        if self.config.get("filesystem", {}).get("enabled", True):
            fs_config = self.config.get("filesystem", {})
            self.discoverers["filesystem"] = FileSystemDiscoverer(
                workspace_path=self.workspace_path,
                patterns=fs_config.get("patterns"),
                ignore_patterns=fs_config.get("ignore_patterns"),
                debounce_seconds=fs_config.get("debounce_seconds", 1.0)
            )
            self.discoverers["filesystem"].on_event(self._on_discoverer_event)
            logger.info("文件系统发现器已初始化")
        
        # 飞书发现器
        if self.config.get("feishu", {}).get("enabled", False):
            feishu_config = self.config.get("feishu", {})
            self.discoverers["feishu"] = FeishuDiscoverer(
                webhook_path=feishu_config.get("webhook_path", "/webhook/feishu"),
                webhook_port=feishu_config.get("webhook_port", 8080),
                keywords=feishu_config.get("keywords"),
                groups=feishu_config.get("groups")
            )
            self.discoverers["feishu"].on_event(self._on_discoverer_event)
            logger.info("飞书发现器已初始化")
        
        # 定时扫描器
        if self.config.get("scheduled", {}).get("enabled", True):
            self.discoverers["scheduled"] = EnhancedScheduledDiscoverer()
            self.discoverers["scheduled"].on_event(self._on_discoverer_event)
            
            # 添加默认定时任务
            self._init_default_scheduled_tasks()
            logger.info("定时扫描器已初始化")
        
        # AI推理引擎
        if self.config.get("ai_inference", {}).get("enabled", True):
            ai_config = self.config.get("ai_inference", {})
            self.discoverers["ai"] = AIInferenceDiscoverer(
                context=self.context,
                inference_interval=ai_config.get("interval_minutes", 30)
            )
            self.discoverers["ai"].on_event(self._on_discoverer_event)
            logger.info("AI推理引擎已初始化")
    
    def _init_default_scheduled_tasks(self) -> None:
        """初始化默认定时任务"""
        scheduled = self.discoverers.get("scheduled")
        if not scheduled:
            return
        
        # 从模板添加常用任务
        templates = ["daily_health_check", "hourly_sync"]
        for template in templates:
            try:
                scheduled.add_task_from_template(template)
            except Exception as e:
                logger.warning(f"添加模板任务失败 {template}: {e}")
    
    def _on_discoverer_event(self, event: Event) -> None:
        """
        处理子发现器事件
        
        Args:
            event: 事件对象
        """
        # 添加到队列
        self.event_queue.append(event)
        
        # 更新上下文
        self.context.add_event(event)
        
        # 去重检查
        if self._is_duplicate(event):
            logger.debug(f"跳过重复事件: {event.event_type}")
            return
        
        # 转换为任务
        task = self._event_to_task(event)
        if task:
            self._process_task(task, event)
        
        # 调用事件处理器
        for handler in self.event_handlers:
            try:
                handler(event)
            except Exception as e:
                logger.error(f"事件处理器执行失败: {e}")
    
    def _is_duplicate(self, event: Event) -> bool:
        """
        检查事件是否重复
        
        Args:
            event: 事件对象
            
        Returns:
            是否重复
        """
        # 生成事件签名
        signature = self._generate_event_signature(event)
        
        # 检查是否在近期记录中
        if signature in self._recent_event_signatures:
            return True
        
        # 添加到记录
        self._recent_event_signatures.add(signature)
        
        # 清理过期记录(简单策略：限制集合大小)
        if len(self._recent_event_signatures) > 1000:
            self._recent_event_signatures = set(list(self._recent_event_signatures)[-500:])
        
        return False
    
    def _generate_event_signature(self, event: Event) -> str:
        """
        生成事件签名用于去重
        
        Args:
            event: 事件对象
            
        Returns:
            签名字符串
        """
        # 基于关键字段生成签名
        key_parts = [
            event.source.value,
            event.event_type,
        ]
        
        # 添加payload中的关键字段
        if "path" in event.payload:
            key_parts.append(event.payload["path"])
        elif "message_id" in event.payload:
            key_parts.append(event.payload["message_id"])
        elif "task_name" in event.payload:
            key_parts.append(event.payload["task_name"])
        
        return "|".join(key_parts)
    
    def _event_to_task(self, event: Event) -> Optional[Task]:
        """
        将事件转换为任务
        
        Args:
            event: 事件对象
            
        Returns:
            任务对象或None
        """
        # 提取任务信息
        title = event.payload.get("filename") or \
                event.payload.get("task_name") or \
                event.payload.get("text", "")[:50] or \
                f"{event.source.value}_{event.event_type}"
        
        description = event.payload.get("description", "") or \
                     event.payload.get("content", "") or \
                     str(event.payload)
        
        # 分析任务
        analysis = self.task_analyzer.analyze(
            title=title,
            description=description,
            source_event=event
        )
        
        # 创建任务
        task = Task(
            type=analysis.task_type,
            title=title,
            description=description,
            source=event.source,
            context={
                "source_event": event.to_dict(),
                "analysis": analysis.to_dict()
            },
            estimated_duration=analysis.estimated_duration,
            required_skills=analysis.required_skills,
            tags=event.payload.get("tags", [])
        )
        
        # 计算优先级
        task.priority = self.prioritizer.calculate_priority(task, source_event=event)
        
        return task
    
    def _process_task(self, task: Task, source_event: Event) -> None:
        """
        处理任务
        
        Args:
            task: 任务对象
            source_event: 源事件
        """
        # 添加到队列
        self.task_queue.append(task)
        self.context.add_task(task)
        
        # 查找相似任务和依赖
        similar = self.context_analyzer.find_similar_tasks(task)
        if similar:
            task.context["similar_tasks"] = [
                {"id": t.id, "title": t.title, "similarity": s}
                for t, s in similar[:3]
            ]
        
        logger.info(
            f"发现新任务: [{task.type.value}] {task.title[:40]}... "
            f"(优先级: {task.priority})"
        )
        
        # 调用任务处理器
        for handler in self.task_handlers:
            try:
                handler(task)
            except Exception as e:
                logger.error(f"任务处理器执行失败: {e}")
    
    async def start(self) -> None:
        """启动所有发现器"""
        if self._running:
            logger.warning("发现器已在运行")
            return
        
        self._running = True
        logger.info("启动智能任务发现器...")
        
        # 启动文件系统发现器
        if "filesystem" in self.discoverers:
            self.discoverers["filesystem"].start()
        
        # 启动飞书发现器
        if "feishu" in self.discoverers:
            await self.discoverers["feishu"].start()
        
        # 启动定时扫描器
        if "scheduled" in self.discoverers:
            self.discoverers["scheduled"].start()
        
        # 启动AI推理循环
        if "ai" in self.discoverers:
            self._ai_inference_task = asyncio.create_task(self._ai_inference_loop())
        
        logger.info("智能任务发现器已启动")
    
    async def stop(self) -> None:
        """停止所有发现器"""
        if not self._running:
            return
        
        self._running = False
        logger.info("停止智能任务发现器...")
        
        # 停止文件系统发现器
        if "filesystem" in self.discoverers:
            self.discoverers["filesystem"].stop()
        
        # 停止飞书发现器
        if "feishu" in self.discoverers:
            await self.discoverers["feishu"].stop()
        
        # 停止定时扫描器
        if "scheduled" in self.discoverers:
            self.discoverers["scheduled"].stop()
        
        # 停止AI推理
        if self._ai_inference_task:
            self._ai_inference_task.cancel()
            try:
                await self._ai_inference_task
            except asyncio.CancelledError:
                pass
        
        logger.info("智能任务发现器已停止")
    
    async def _ai_inference_loop(self) -> None:
        """AI推理循环"""
        ai_discoverer = self.discoverers.get("ai")
        if not ai_discoverer:
            return
        
        while self._running:
            try:
                await ai_discoverer.run_inference()
                # 每小时运行一次AI推理
                await asyncio.sleep(3600)
            except Exception as e:
                logger.error(f"AI推理循环错误: {e}")
                await asyncio.sleep(60)
    
    def on_event(self, handler: Callable[[Event], None]) -> None:
        """
        注册事件处理器
        
        Args:
            handler: 事件处理函数
        """
        self.event_handlers.append(handler)
    
    def on_task(self, handler: Callable[[Task], None]) -> None:
        """
        注册任务处理器
        
        Args:
            handler: 任务处理函数
        """
        self.task_handlers.append(handler)
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取发现器统计信息
        
        Returns:
            统计信息字典
        """
        return {
            "running": self._running,
            "active_discoverers": list(self.discoverers.keys()),
            "event_queue_size": len(self.event_queue),
            "task_queue_size": len(self.task_queue),
            "context": {
                "session_id": self.context.session_id,
                "recent_events_count": len(self.context.recent_events),
                "active_tasks_count": len(self.context.active_tasks),
                "workspace_path": self.context.workspace_path
            }
        }
    
    def get_pending_tasks(self) -> List[Task]:
        """
        获取待处理任务列表
        
        Returns:
            任务列表
        """
        return list(self.task_queue)
    
    def get_events_by_source(
        self,
        source: EventSource,
        limit: int = 10
    ) -> List[Event]:
        """
        获取特定来源的事件
        
        Args:
            source: 事件来源
            limit: 数量限制
            
        Returns:
            事件列表
        """
        events = [e for e in self.event_queue if e.source == source]
        return events[-limit:]


# 模块自测试
if __name__ == "__main__":
    print("=" * 60)
    print("智能任务发现器测试")
    print("=" * 60)
    
    import tempfile
    import time
    
    # 创建临时工作空间
    with tempfile.TemporaryDirectory() as tmpdir:
        print(f"\n1. 创建工作空间: {tmpdir}")
        
        # 创建发现器
        config = {
            "filesystem": {"enabled": True},
            "feishu": {"enabled": False},  # 测试时关闭
            "scheduled": {"enabled": True},
            "ai_inference": {"enabled": False}  # 测试时关闭
        }
        
        discoverer = IntelligentTaskDiscoverer(
            workspace_path=tmpdir,
            config=config
        )
        
        # 注册处理器
        events_received = []
        tasks_received = []
        
        def on_event(event: Event):
            events_received.append(event)
        
        def on_task(task: Task):
            tasks_received.append(task)
        
        discoverer.on_event(on_event)
        discoverer.on_task(on_task)
        
        # 启动发现器
        print("\n2. 启动发现器...")
        asyncio.run(discoverer.start())
        time.sleep(0.5)
        
        # 创建测试文件
        print("\n3. 创建测试文件触发事件...")
        test_file = Path(tmpdir) / "test.py"
        test_file.write_text("print('test')")
        time.sleep(1.5)  # 等待防抖
        
        # 查看结果
        print(f"\n4. 测试结果:")
        print(f"   收到事件: {len(events_received)}")
        print(f"   生成任务: {len(tasks_received)}")
        
        for task in tasks_received:
            print(f"   - [{task.type.value}] {task.title[:40]} (P:{task.priority})")
        
        # 查看统计
        print("\n5. 查看统计:")
        stats = discoverer.get_stats()
        print(f"   运行状态: {stats['running']}")
        print(f"   活动发现器: {stats['active_discoverers']}")
        print(f"   事件队列: {stats['event_queue_size']}")
        
        # 停止发现器
        print("\n6. 停止发现器...")
        asyncio.run(discoverer.stop())
    
    print("\n" + "=" * 60)
    print("测试完成! ✓")
    print("=" * 60)
