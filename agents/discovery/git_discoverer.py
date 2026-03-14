"""
Git发现器 - 监听Git仓库变更

功能：
- 监听commit
- 监听PR/MR
- 监听分支变更
"""

import asyncio
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

try:
    import git
    from git import Repo
    try:
        from git import Commit
    except ImportError:
        # GitPython < 3.0 没有 Commit 类
        Commit = None
    GIT_AVAILABLE = True
except ImportError:
    GIT_AVAILABLE = False
    Commit = None

from models import Event, EventSource, PriorityLevel, TaskType


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GitDiscoverer:
    """
    Git发现器
    
    监听Git仓库变更，包括：
    - 新提交(commit)
    - 代码推送(push)
    - 分支变更(branch change)
    - PR/MR事件(通过Webhook或API)
    
    Attributes:
        repo_path: Git仓库路径
        repo: GitPython Repo对象
        event_callback: 事件回调
        last_commit_hash: 上次处理的commit hash
        watch_interval: 检查间隔(秒)
        branches_to_watch: 监听的分支列表
    """
    
    # 触发代码审查的关键词
    REVIEW_TRIGGERS = [
        "fix", "bug", "修复", "紧急", "critical", "hotfix",
        "refactor", "重构", "redesign",
        "security", "安全", "漏洞",
        "performance", "性能", "优化"
    ]
    
    # 需要关注的文件模式
    IMPORTANT_PATTERNS = [
        r"config\.",
        r"settings\.",
        r"requirements\.txt",
        r"Dockerfile",
        r"docker-compose",
        r"\.env",
        r"main\.",
        r"app\.",
        r"server\.",
    ]
    
    def __init__(
        self,
        repo_path: str,
        watch_interval: int = 60,
        branches_to_watch: Optional[List[str]] = None,
        max_commits_per_check: int = 10
    ):
        """
        初始化Git发现器
        
        Args:
            repo_path: Git仓库路径
            watch_interval: 检查间隔(秒)
            branches_to_watch: 监听的分支列表(None表示监听所有)
            max_commits_per_check: 每次检查最大commit数
        """
        if not GIT_AVAILABLE:
            raise ImportError("GitPython未安装，请运行: pip install GitPython")
        
        self.repo_path = Path(repo_path).resolve()
        self.watch_interval = watch_interval
        self.branches_to_watch = set(branches_to_watch or ["main", "master", "develop"])
        self.max_commits_per_check = max_commits_per_check
        
        self.repo: Optional[Repo] = None
        self.event_callback: Optional[Callable[[Event], None]] = None
        self.last_commit_hash: Optional[str] = None
        self._known_branches: Set[str] = set()
        self._running = False
        self._watch_task: Optional[asyncio.Task] = None
        
        # 尝试初始化repo
        self._init_repo()
        
        logger.info(f"Git发现器初始化: {self.repo_path}")
    
    def _init_repo(self) -> None:
        """初始化Git仓库"""
        try:
            self.repo = Repo(self.repo_path)
            if self.repo.bare:
                raise ValueError("仓库是bare仓库")
            
            # 获取当前commit
            if self.repo.head.is_valid():
                self.last_commit_hash = self.repo.head.commit.hexsha
                logger.info(f"当前commit: {self.last_commit_hash[:8]}")
            
            # 记录已知分支
            self._known_branches = {ref.name for ref in self.repo.refs}
            
        except Exception as e:
            logger.error(f"初始化Git仓库失败: {e}")
            self.repo = None
    
    def on_event(self, callback: Callable[[Event], None]) -> None:
        """
        设置事件回调函数
        
        Args:
            callback: 回调函数
        """
        self.event_callback = callback
    
    async def start(self) -> None:
        """启动Git监听"""
        if self._running:
            logger.warning("Git发现器已在运行")
            return
        
        if not self.repo:
            logger.error("Git仓库未初始化，无法启动")
            return
        
        self._running = True
        self._watch_task = asyncio.create_task(self._watch_loop())
        
        logger.info("Git监听已启动")
    
    async def stop(self) -> None:
        """停止Git监听"""
        if not self._running:
            return
        
        self._running = False
        
        if self._watch_task:
            self._watch_task.cancel()
            try:
                await self._watch_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Git监听已停止")
    
    async def _watch_loop(self) -> None:
        """Git监听循环"""
        while self._running:
            try:
                self._check_changes()
                await asyncio.sleep(self.watch_interval)
            except Exception as e:
                logger.error(f"Git检查错误: {e}")
                await asyncio.sleep(5)
    
    def _check_changes(self) -> None:
        """检查Git变更"""
        if not self.repo:
            return
        
        try:
            # 获取最新commit
            current_commit = self.repo.head.commit
            
            # 检查新commit
            if self.last_commit_hash and current_commit.hexsha != self.last_commit_hash:
                self._process_new_commits(current_commit)
            
            # 检查分支变更
            self._check_branch_changes()
            
            # 更新last_commit
            self.last_commit_hash = current_commit.hexsha
            
        except Exception as e:
            logger.error(f"检查Git变更失败: {e}")
    
    def _process_new_commits(self, current_commit: Commit) -> None:
        """
        处理新commit
        
        Args:
            current_commit: 当前commit
        """
        try:
            # 获取新commit列表
            commits = list(
                self.repo.iter_commits(
                    f"{self.last_commit_hash}..{current_commit.hexsha}"
                )
            )[:self.max_commits_per_check]
            
            for commit in reversed(commits):  # 按时间顺序
                event = self._commit_to_event(commit)
                if event and self.event_callback:
                    self.event_callback(event)
                    logger.info(f"检测到新commit: {commit.hexsha[:8]} - {commit.message.strip()[:50]}")
                    
        except Exception as e:
            logger.error(f"处理新commit失败: {e}")
    
    def _commit_to_event(self, commit: Commit) -> Optional[Event]:
        """
        将commit转换为事件
        
        Args:
            commit: Git commit对象
            
        Returns:
            Event对象
        """
        message = commit.message.strip()
        short_hash = commit.hexsha[:8]
        
        # 分析commit
        task_type = self._analyze_commit_type(message)
        priority = self._determine_priority(message, commit)
        
        # 获取变更文件
        changed_files = self._get_changed_files(commit)
        
        # 检测是否需要代码审查
        needs_review = self._needs_code_review(message, changed_files)
        
        return Event(
            source=EventSource.GIT,
            event_type="commit",
            payload={
                "commit_hash": commit.hexsha,
                "short_hash": short_hash,
                "message": message,
                "author": {
                    "name": commit.author.name,
                    "email": commit.author.email,
                },
                "timestamp": datetime.fromtimestamp(commit.committed_date).isoformat(),
                "changed_files": changed_files,
                "stats": {
                    "insertions": commit.stats.total["insertions"],
                    "deletions": commit.stats.total["deletions"],
                    "lines": commit.stats.total["lines"]
                },
                "task_type": task_type.value,
                "needs_review": needs_review,
                "branch": self.repo.active_branch.name if self.repo.head.is_valid() else "unknown"
            },
            priority_hint=priority,
            raw_data={
                "hexsha": commit.hexsha,
                "parents": [p.hexsha for p in commit.parents]
            }
        )
    
    def _analyze_commit_type(self, message: str) -> TaskType:
        """
        分析commit类型
        
        Args:
            message: commit消息
            
        Returns:
            任务类型
        """
        message_lower = message.lower()
        
        # Bug修复
        if any(kw in message_lower for kw in ["fix", "bug", "修复", "hotfix"]):
            return TaskType.BUG_FIX
        
        # 重构
        if any(kw in message_lower for kw in ["refactor", "重构", "rewrite", "重写"]):
            return TaskType.REFACTOR
        
        # 文档
        if any(kw in message_lower for kw in ["doc", "文档", "readme", "comment"]):
            return TaskType.DOC
        
        # 测试
        if any(kw in message_lower for kw in ["test", "测试", "spec"]):
            return TaskType.TEST
        
        # 默认编码
        return TaskType.CODING
    
    def _determine_priority(self, message: str, commit: Commit) -> PriorityLevel:
        """
        确定commit优先级
        
        Args:
            message: commit消息
            commit: commit对象
            
        Returns:
            优先级
        """
        message_lower = message.lower()
        
        # 紧急关键词
        if any(kw in message_lower for kw in ["紧急", "urgent", "critical", "hotfix", "严重"]):
            return PriorityLevel.CRITICAL
        
        # Bug修复
        if "fix" in message_lower or "bug" in message_lower or "修复" in message:
            return PriorityLevel.HIGH
        
        # 大规模变更
        if commit.stats.total["lines"] > 200:
            return PriorityLevel.HIGH
        
        # 重要文件变更
        important_changed = any(
            re.search(pattern, file_path)
            for file_path in [item.a_path for item in commit.diff()]
            for pattern in self.IMPORTANT_PATTERNS
        )
        if important_changed:
            return PriorityLevel.HIGH
        
        # 常规提交
        return PriorityLevel.MEDIUM
    
    def _get_changed_files(self, commit: Commit) -> List[Dict[str, Any]]:
        """
        获取变更文件列表
        
        Args:
            commit: commit对象
            
        Returns:
            文件变更列表
        """
        files = []
        
        try:
            for item in commit.diff():
                files.append({
                    "path": item.a_path,
                    "change_type": item.change_type,  # A=Added, M=Modified, D=Deleted, R=Renamed
                    "insertions": 0,  # 详细统计需要额外计算
                    "deletions": 0
                })
        except Exception as e:
            logger.debug(f"获取变更文件失败: {e}")
        
        return files
    
    def _needs_code_review(self, message: str, changed_files: List[Dict]) -> bool:
        """
        判断是否需要代码审查
        
        Args:
            message: commit消息
            changed_files: 变更文件列表
            
        Returns:
            是否需要审查
        """
        message_lower = message.lower()
        
        # 关键词触发
        if any(kw in message_lower for kw in self.REVIEW_TRIGGERS):
            return True
        
        # 重要文件变更
        for file_info in changed_files:
            for pattern in self.IMPORTANT_PATTERNS:
                if re.search(pattern, file_info["path"]):
                    return True
        
        return False
    
    def _check_branch_changes(self) -> None:
        """检查分支变更"""
        try:
            current_branches = {ref.name for ref in self.repo.refs}
            
            # 检测新分支
            new_branches = current_branches - self._known_branches
            for branch_name in new_branches:
                if self.branches_to_watch and branch_name not in self.branches_to_watch:
                    continue
                
                event = Event(
                    source=EventSource.GIT,
                    event_type="branch_created",
                    payload={
                        "branch_name": branch_name,
                        "timestamp": datetime.now().isoformat()
                    },
                    priority_hint=PriorityLevel.LOW
                )
                
                if self.event_callback:
                    self.event_callback(event)
                
                logger.info(f"检测到新分支: {branch_name}")
            
            # 检测删除的分支
            deleted_branches = self._known_branches - current_branches
            for branch_name in deleted_branches:
                event = Event(
                    source=EventSource.GIT,
                    event_type="branch_deleted",
                    payload={
                        "branch_name": branch_name,
                        "timestamp": datetime.now().isoformat()
                    },
                    priority_hint=PriorityLevel.LOW
                )
                
                if self.event_callback:
                    self.event_callback(event)
                
                logger.info(f"分支已删除: {branch_name}")
            
            # 更新已知分支
            self._known_branches = current_branches
            
        except Exception as e:
            logger.error(f"检查分支变更失败: {e}")
    
    def get_repo_info(self) -> Dict[str, Any]:
        """
        获取仓库信息
        
        Returns:
            仓库信息字典
        """
        if not self.repo:
            return {"error": "仓库未初始化"}
        
        try:
            return {
                "path": str(self.repo_path),
                "active_branch": self.repo.active_branch.name if self.repo.head.is_valid() else None,
                "last_commit": self.last_commit_hash[:8] if self.last_commit_hash else None,
                "branches": list(self._known_branches),
                "is_dirty": self.repo.is_dirty(),
                "untracked_files": self.repo.untracked_files[:10]  # 最多10个
            }
        except Exception as e:
            return {"error": str(e)}
    
    def scan_commits(
        self,
        since: Optional[datetime] = None,
        max_count: int = 20
    ) -> List[Event]:
        """
        扫描历史commit
        
        Args:
            since: 起始时间
            max_count: 最大数量
            
        Returns:
            事件列表
        """
        if not self.repo:
            return []
        
        events = []
        
        try:
            commits = list(self.repo.iter_commits(max_count=max_count))
            
            for commit in commits:
                commit_time = datetime.fromtimestamp(commit.committed_date)
                
                if since and commit_time < since:
                    continue
                
                event = self._commit_to_event(commit)
                if event:
                    events.append(event)
                    
        except Exception as e:
            logger.error(f"扫描commit失败: {e}")
        
        return events


# 模块自测试
if __name__ == "__main__":
    print("=" * 60)
    print("Git发现器测试")
    print("=" * 60)
    
    if not GIT_AVAILABLE:
        print("\n错误: GitPython未安装")
        print("请运行: pip install GitPython")
        exit(1)
    
    # 查找当前git仓库
    import os
    current_dir = Path.cwd()
    
    # 向上查找.git目录
    git_dir = current_dir
    while git_dir != git_dir.parent:
        if (git_dir / ".git").exists():
            break
        git_dir = git_dir.parent
    
    if not (git_dir / ".git").exists():
        print("\n错误: 未找到Git仓库")
        print("请在Git仓库目录中运行此测试")
        exit(1)
    
    print(f"\n1. 使用Git仓库: {git_dir}")
    
    # 创建发现器
    discoverer = GitDiscoverer(repo_path=str(git_dir))
    
    # 获取仓库信息
    print("\n2. 仓库信息:")
    info = discoverer.get_repo_info()
    print(f"   路径: {info.get('path')}")
    print(f"   当前分支: {info.get('active_branch')}")
    print(f"   最后提交: {info.get('last_commit')}")
    print(f"   分支数: {len(info.get('branches', []))}")
    
    # 测试commit分析
    print("\n3. 测试Commit分析:")
    test_messages = [
        "fix: 修复登录Bug",
        "feat: 添加用户管理功能",
        "refactor: 重构数据库连接",
        "docs: 更新API文档",
        "test: 添加单元测试",
        "hotfix: 紧急修复生产问题",
    ]
    
    for msg in test_messages:
        task_type = discoverer._analyze_commit_type(msg)
        priority = discoverer._determine_priority(msg, type('obj', (object,), {'stats': {'total': {'lines': 100}}})())
        needs_review = discoverer._needs_code_review(msg, [])
        print(f"   '{msg}' -> 类型:{task_type.value}, 优先级:{priority.name}, 需审查:{needs_review}")
    
    # 扫描历史commit
    print("\n4. 扫描历史Commit:")
    events = discoverer.scan_commits(max_count=5)
    print(f"   扫描到 {len(events)} 个commit:")
    for event in events[:3]:
        print(f"   - [{event.payload['short_hash']}] {event.payload['message'][:40]}...")
    
    print("\n" + "=" * 60)
    print("测试完成! ✓")
    print("=" * 60)
    print("\n注意: 完整测试需要启动监听循环以检测实时变更")
