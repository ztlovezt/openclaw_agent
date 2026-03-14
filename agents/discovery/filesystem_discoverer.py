"""
文件系统发现器 - 监听workspace文件变更

使用watchdog库监听文件系统事件，自动发现新增文档、代码变更和配置文件变更
"""

import asyncio
import fnmatch
import logging
import queue
import threading
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set

from watchdog.events import (
    FileSystemEvent,
    FileSystemEventHandler,
    FileCreatedEvent,
    FileModifiedEvent,
    FileDeletedEvent,
    DirCreatedEvent,
    DirModifiedEvent,
    DirDeletedEvent,
)
from watchdog.observers import Observer

from models import Event, EventSource, PriorityLevel, TaskType


# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class FileSystemDiscoverer(FileSystemEventHandler):
    """
    文件系统发现器
    
    监听workspace目录的文件变更事件，包括：
    - 新增文档 → 触发文档分析任务
    - 代码变更 → 触发代码审查任务
    - 配置文件变更 → 触发配置验证任务
    
    Attributes:
        workspace_path: 监听的工作空间路径
        observer: watchdog观察者实例
        event_callback: 事件回调函数
        patterns: 关注的文件模式
        ignore_patterns: 忽略的文件模式
        recursive: 是否递归监听子目录
    """
    
    # 文件类型映射到任务类型
    FILE_TYPE_TASK_MAP = {
        ".py": TaskType.CODING,
        ".js": TaskType.CODING,
        ".ts": TaskType.CODING,
        ".jsx": TaskType.CODING,
        ".tsx": TaskType.CODING,
        ".java": TaskType.CODING,
        ".go": TaskType.CODING,
        ".rs": TaskType.CODING,
        ".cpp": TaskType.CODING,
        ".c": TaskType.CODING,
        ".h": TaskType.CODING,
        ".md": TaskType.WRITING,
        ".rst": TaskType.WRITING,
        ".txt": TaskType.WRITING,
        ".json": TaskType.CODE_REVIEW,
        ".yaml": TaskType.CODE_REVIEW,
        ".yml": TaskType.CODE_REVIEW,
        ".toml": TaskType.CODE_REVIEW,
        ".ini": TaskType.CODE_REVIEW,
        ".cfg": TaskType.CODE_REVIEW,
        ".pylintrc": TaskType.CODE_REVIEW,
        ".flake8": TaskType.CODE_REVIEW,
        ".gitignore": TaskType.CODE_REVIEW,
        ".dockerfile": TaskType.CODE_REVIEW,
        "docker-compose": TaskType.CODE_REVIEW,
        ".sql": TaskType.ANALYSIS,
        ".test.": TaskType.TEST,
        "_test.": TaskType.TEST,
        "test_": TaskType.TEST,
        ".spec.": TaskType.TEST,
    }
    
    # 代码相关文件扩展名
    CODE_EXTENSIONS = {
        ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rs",
        ".cpp", ".c", ".h", ".hpp", ".cs", ".rb", ".php", ".swift",
        ".kt", ".scala", ".r", ".m", ".mm"
    }
    
    # 配置文件扩展名
    CONFIG_EXTENSIONS = {
        ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf"
    }
    
    # 文档文件扩展名
    DOC_EXTENSIONS = {
        ".md", ".rst", ".txt", ".doc", ".docx"
    }
    
    def __init__(
        self,
        workspace_path: str,
        patterns: Optional[List[str]] = None,
        ignore_patterns: Optional[List[str]] = None,
        recursive: bool = True,
        debounce_seconds: float = 1.0
    ):
        """
        初始化文件系统发现器
        
        Args:
            workspace_path: 监听的工作空间路径
            patterns: 关注的文件模式列表(如["*.py", "*.md"])
            ignore_patterns: 忽略的文件模式列表(如["node_modules/*", ".git/*"])
            recursive: 是否递归监听子目录
            debounce_seconds: 防抖时间(秒)，避免频繁触发
        """
        super().__init__()
        self.workspace_path = Path(workspace_path).resolve()
        self.patterns = patterns or ["*"]
        self.ignore_patterns = ignore_patterns or [
            "node_modules/*",
            ".git/*",
            "__pycache__/*",
            "*.pyc",
            ".pytest_cache/*",
            ".coverage",
            "*.log",
            ".clawhub/*",
            ".agents/*",
        ]
        self.recursive = recursive
        self.debounce_seconds = debounce_seconds
        
        self.observer: Optional[Observer] = None
        self.event_callback: Optional[Callable[[Event], None]] = None
        self._debounce_timers: Dict[str, asyncio.TimerHandle] = {}
        self._running = False

        # 异步事件循环和队列
        self._event_queue: queue.Queue = queue.Queue()
        self._event_loop: Optional[asyncio.AbstractEventLoop] = None
        self._loop_thread: Optional[threading.Thread] = None
        self._loop_running = False
        
        logger.info(f"文件系统发现器初始化: {self.workspace_path}")
    
    def on_event(self, callback: Callable[[Event], None]) -> None:
        """
        设置事件回调函数
        
        Args:
            callback: 回调函数，接收Event对象
        """
        self.event_callback = callback
    
    def start(self) -> None:
        """启动文件系统监听"""
        if self._running:
            logger.warning("文件系统发现器已在运行")
            return

        # 启动异步事件循环线程
        self._start_event_loop()

        self.observer = Observer()
        self.observer.schedule(
            self,
            str(self.workspace_path),
            recursive=self.recursive
        )
        self.observer.start()
        self._running = True

        logger.info(f"文件系统监听已启动: {self.workspace_path}")
    
    def stop(self) -> None:
        """停止文件系统监听"""
        if not self._running:
            return

        self._running = False

        if self.observer:
            self.observer.stop()
            self.observer.join()
            self.observer = None

        # 停止事件循环
        self._stop_event_loop()

        logger.info("文件系统监听已停止")
    
    def _should_process(self, path: str) -> bool:
        """
        检查是否应该处理该路径
        
        Args:
            path: 文件路径
            
        Returns:
            是否应该处理
        """
        # 检查忽略模式
        for pattern in self.ignore_patterns:
            if fnmatch.fnmatch(path, pattern) or fnmatch.fnmatch(Path(path).name, pattern):
                return False
        
        # 检查关注模式
        if self.patterns == ["*"]:
            return True
        
        for pattern in self.patterns:
            if fnmatch.fnmatch(path, pattern) or fnmatch.fnmatch(Path(path).name, pattern):
                return True
        
        return False
    
    def _detect_task_type(self, path: str) -> TaskType:
        """
        根据文件路径检测任务类型
        
        Args:
            path: 文件路径
            
        Returns:
            任务类型
        """
        path_lower = path.lower()
        ext = Path(path).suffix.lower()
        filename = Path(path).name.lower()
        
        # 测试文件检测
        if "test" in filename or ".test." in filename or "_test." in filename:
            return TaskType.TEST
        
        # 根据扩展名判断
        if ext in self.CODE_EXTENSIONS:
            return TaskType.CODING
        elif ext in self.CONFIG_EXTENSIONS:
            return TaskType.CODE_REVIEW
        elif ext in self.DOC_EXTENSIONS:
            return TaskType.WRITING
        
        # 特殊文件检测
        if "docker" in filename or "dockerfile" in filename:
            return TaskType.CODE_REVIEW
        elif "requirements" in filename or "pipfile" in filename:
            return TaskType.CODE_REVIEW
        elif "makefile" in filename or ".mk" in filename:
            return TaskType.CODING
        
        return TaskType.UNKNOWN

    def _start_event_loop(self) -> None:
        """启动异步事件循环线程"""
        if self._loop_running:
            return

        def run_loop():
            """在后台线程中运行事件循环"""
            self._event_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._event_loop)
            self._loop_running = True

            # 处理队列中的事件
            while self._loop_running:
                try:
                    # 非阻塞获取事件
                    event = self._event_queue.get(timeout=0.1)
                    if event:
                        # 在事件循环中调度防抖任务
                        self._event_loop.call_soon_threadsafe(
                            self._schedule_debounced_emit,
                            event
                        )
                except queue.Empty:
                    continue
                except Exception as e:
                    logger.error(f"事件循环错误: {e}")

            # 取消所有待处理的定时器
            for timer in self._debounce_timers.values():
                if timer:
                    timer.cancel()
            self._debounce_timers.clear()

            logger.info("事件循环已停止")

        self._loop_thread = threading.Thread(target=run_loop, daemon=True)
        self._loop_thread.start()
        logger.info("事件循环线程已启动")

    def _stop_event_loop(self) -> None:
        """停止异步事件循环"""
        self._loop_running = False

        if self._loop_thread:
            self._loop_thread.join(timeout=2)
            self._loop_thread = None

        self._event_loop = None
        logger.info("事件循环线程已停止")

    def _schedule_debounced_emit(self, event: Event) -> None:
        """
        在事件循环中调度防抖发射（线程安全）

        Args:
            event: 事件对象
        """
        if not self._event_loop or not self._event_loop.is_running():
            logger.warning("事件循环未运行，无法调度事件")
            return

        path = event.payload.get("path", "")

        # 取消之前的定时器
        if path in self._debounce_timers and self._debounce_timers[path]:
            self._debounce_timers[path].cancel()

        # 创建新的防抖定时器
        timer = self._event_loop.call_later(
            self.debounce_seconds,
            self._emit_callback,
            event
        )
        self._debounce_timers[path] = timer

    def _emit_callback(self, event: Event) -> None:
        """
        防抖后的回调函数

        Args:
            event: 事件对象
        """
        path = event.payload.get("path", "")

        # 清理定时器
        if path in self._debounce_timers:
            del self._debounce_timers[path]

        # 调用用户回调
        if self.event_callback:
            try:
                self.event_callback(event)
            except Exception as e:
                logger.error(f"事件回调错误: {e}")
    
    def _get_priority_hint(self, path: str, event_type: str) -> PriorityLevel:
        """
        获取优先级提示
        
        Args:
            path: 文件路径
            event_type: 事件类型
            
        Returns:
            优先级提示
        """
        filename = Path(path).name.lower()
        
        # 关键配置文件高优先级
        critical_files = [
            "config.yaml", "config.json", "settings.py",
            "dockerfile", "docker-compose.yml",
            ".env", ".env.example"
        ]
        
        if filename in critical_files:
            return PriorityLevel.HIGH
        
        # 核心代码文件
        if filename in ["main.py", "app.py", "server.py", "index.js"]:
            return PriorityLevel.HIGH
        
        # 新增文件通常需要更多关注
        if event_type == "created":
            return PriorityLevel.MEDIUM
        
        return PriorityLevel.LOW
    
    def _create_event(self, event: FileSystemEvent, event_type: str) -> Optional[Event]:
        """
        创建Event对象
        
        Args:
            event: 文件系统事件
            event_type: 事件类型(create/modify/delete)
            
        Returns:
            Event对象或None
        """
        path = str(event.src_path)
        
        if not self._should_process(path):
            return None
        
        # 获取文件信息
        file_info = {}
        try:
            file_path = Path(path)
            if file_path.exists() and file_path.is_file():
                stat = file_path.stat()
                file_info = {
                    "size": stat.st_size,
                    "modified_time": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    "created_time": datetime.fromtimestamp(stat.st_ctime).isoformat(),
                }
        except Exception as e:
            logger.debug(f"获取文件信息失败: {e}")
        
        task_type = self._detect_task_type(path)
        priority_hint = self._get_priority_hint(path, event_type)
        
        return Event(
            source=EventSource.FILESYSTEM,
            event_type=f"file_{event_type}",
            payload={
                "path": path,
                "relative_path": str(Path(path).relative_to(self.workspace_path)),
                "filename": Path(path).name,
                "extension": Path(path).suffix,
                "task_type": task_type.value,
                "is_directory": event.is_directory,
                "file_info": file_info
            },
            priority_hint=priority_hint,
            raw_data={
                "event_type": event.event_type,
                "src_path": str(event.src_path),
                "is_directory": event.is_directory
            }
        )

    def _emit_event(self, event: Event) -> None:
        """
        发射事件(带防抖) - 线程安全版本

        Args:
            event: 事件对象
        """
        # 将事件放入队列，由事件循环线程处理
        try:
            self._event_queue.put_nowait(event)
        except queue.Full:
            logger.error("事件队列已满，丢弃事件")
    
    # Watchdog事件处理器
    def on_created(self, event: FileSystemEvent) -> None:
        """处理文件/目录创建事件"""
        if isinstance(event, (FileCreatedEvent, DirCreatedEvent)):
            ev = self._create_event(event, "created")
            if ev:
                logger.info(f"检测到新文件: {ev.payload['relative_path']}")
                self._emit_event(ev)
    
    def on_modified(self, event: FileSystemEvent) -> None:
        """处理文件/目录修改事件"""
        if isinstance(event, (FileModifiedEvent, DirModifiedEvent)):
            ev = self._create_event(event, "modified")
            if ev:
                logger.info(f"检测到文件修改: {ev.payload['relative_path']}")
                self._emit_event(ev)
    
    def on_deleted(self, event: FileSystemEvent) -> None:
        """处理文件/目录删除事件"""
        if isinstance(event, (FileDeletedEvent, DirDeletedEvent)):
            ev = self._create_event(event, "deleted")
            if ev:
                logger.info(f"检测到文件删除: {ev.payload.get('relative_path', 'unknown')}")
                self._emit_event(ev)
    
    def on_moved(self, event: FileSystemEvent) -> None:
        """处理文件/目录移动/重命名事件"""
        # 处理为删除+创建
        src_path = str(event.src_path)
        dest_path = str(event.dest_path) if hasattr(event, 'dest_path') else None
        
        if self._should_process(src_path):
            delete_event = Event(
                source=EventSource.FILESYSTEM,
                event_type="file_deleted",
                payload={
                    "path": src_path,
                    "relative_path": str(Path(src_path).relative_to(self.workspace_path)),
                    "reason": "moved"
                }
            )
            if self.event_callback:
                self.event_callback(delete_event)
        
        if dest_path and self._should_process(dest_path):
            task_type = self._detect_task_type(dest_path)
            create_event = Event(
                source=EventSource.FILESYSTEM,
                event_type="file_created",
                payload={
                    "path": dest_path,
                    "relative_path": str(Path(dest_path).relative_to(self.workspace_path)),
                    "filename": Path(dest_path).name,
                    "task_type": task_type.value,
                    "reason": "moved"
                },
                priority_hint=self._get_priority_hint(dest_path, "created")
            )
            logger.info(f"检测到文件移动: {create_event.payload['relative_path']}")
            self._emit_event(create_event)
    
    def scan_existing(self) -> List[Event]:
        """
        扫描现有文件并生成事件
        
        Returns:
            事件列表
        """
        events = []
        
        if not self.workspace_path.exists():
            logger.warning(f"工作空间不存在: {self.workspace_path}")
            return events
        
        pattern = "**/*" if self.recursive else "*"
        
        for path in self.workspace_path.glob(pattern):
            if path.is_file() and self._should_process(str(path)):
                task_type = self._detect_task_type(str(path))
                event = Event(
                    source=EventSource.FILESYSTEM,
                    event_type="file_existing",
                    payload={
                        "path": str(path),
                        "relative_path": str(path.relative_to(self.workspace_path)),
                        "filename": path.name,
                        "extension": path.suffix,
                        "task_type": task_type.value,
                        "is_directory": False
                    },
                    priority_hint=PriorityLevel.LOW
                )
                events.append(event)
        
        logger.info(f"扫描到 {len(events)} 个现有文件")
        return events


# 模块自测试
if __name__ == "__main__":
    print("=" * 60)
    print("文件系统发现器测试")
    print("=" * 60)
    
    import tempfile
    import time
    
    # 创建临时目录用于测试
    with tempfile.TemporaryDirectory() as tmpdir:
        print(f"\n1. 创建测试目录: {tmpdir}")
        
        # 创建发现器
        discoverer = FileSystemDiscoverer(
            workspace_path=tmpdir,
            debounce_seconds=0.5
        )
        
        # 设置回调
        received_events = []
        def callback(event: Event):
            received_events.append(event)
            print(f"   收到事件: {event.event_type} - {event.payload.get('filename', 'unknown')}")
        
        discoverer.on_event(callback)
        
        # 启动监听
        print("\n2. 启动文件系统监听...")
        discoverer.start()
        time.sleep(0.5)
        
        # 创建测试文件
        print("\n3. 创建测试文件...")
        test_file = Path(tmpdir) / "test.py"
        test_file.write_text("print('hello')")
        time.sleep(1)
        
        # 修改测试文件
        print("\n4. 修改测试文件...")
        test_file.write_text("print('world')")
        time.sleep(1)
        
        # 创建markdown文件
        print("\n5. 创建文档文件...")
        doc_file = Path(tmpdir) / "readme.md"
        doc_file.write_text("# Test")
        time.sleep(1)
        
        # 停止监听
        print("\n6. 停止监听...")
        discoverer.stop()
        
        # 打印结果
        print(f"\n7. 测试结果:")
        print(f"   共收到 {len(received_events)} 个事件")
        for ev in received_events:
            print(f"   - {ev.event_type}: {ev.payload.get('filename')}")
        
        # 测试扫描现有文件
        print("\n8. 测试扫描现有文件...")
        discoverer2 = FileSystemDiscoverer(workspace_path=tmpdir)
        existing_events = discoverer2.scan_existing()
        print(f"   扫描到 {len(existing_events)} 个现有文件")
        for ev in existing_events:
            print(f"   - {ev.payload.get('filename')} ({ev.payload.get('task_type')})")
        
        # 测试任务类型检测
        print("\n9. 测试任务类型检测:")
        test_cases = [
            ("test.py", "Python代码"),
            ("readme.md", "文档"),
            ("config.yaml", "配置"),
            ("test_main.py", "测试"),
            ("Dockerfile", "配置"),
        ]
        for filename, desc in test_cases:
            task_type = discoverer._detect_task_type(filename)
            print(f"   {filename} ({desc}): {task_type.value}")
    
    print("\n" + "=" * 60)
    print("所有测试完成! ✓")
    print("=" * 60)
