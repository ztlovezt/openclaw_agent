"""
GitHub PR 轮询监听器 - 无需 Webhook

功能：
- 定时轮询 GitHub API 检查新 PR
- 支持多种事件检测 (opened/updated/closed)
- 与现有发现层架构集成
- 无需公网地址

依赖：
    pip install PyGithub
"""

import asyncio
import logging
import os
import time
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List, Optional, Set

from github_client import GitHubClient, PRInfo

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GitHubPollListener:
    """
    GitHub PR 轮询监听器
    
    通过轮询 GitHub API 检测 PR 变更，无需 Webhook：
    - 定时检查仓库 PR 列表
    - 检测新 PR / 更新 / 关闭
    - 触发审查流程
    """
    
    def __init__(
        self,
        owner: str,
        repo: str,
        poll_interval: int = 60,  # 默认 60 秒轮询一次
        github_client: Optional[GitHubClient] = None
    ):
        """
        初始化轮询监听器
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            poll_interval: 轮询间隔（秒）
            github_client: GitHubClient 实例
        """
        self.owner = owner
        self.repo = repo
        self.poll_interval = poll_interval
        self.client = github_client or GitHubClient()
        
        # 状态跟踪
        self._known_prs: Dict[int, Dict[str, Any]] = {}  # PR number -> PR info
        self._running = False
        self._poll_task: Optional[asyncio.Task] = None
        self._event_callback: Optional[Callable[[Dict[str, Any]], None]] = None
        
        logger.info(f"GitHub 轮询监听器初始化: {owner}/{repo}, 间隔: {poll_interval}s")
    
    def on_event(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        """
        设置事件回调
        
        Args:
            callback: 事件处理回调函数
        """
        self._event_callback = callback
    
    async def start(self) -> None:
        """启动轮询"""
        if self._running:
            logger.warning("轮询监听器已在运行")
            return
        
        self._running = True
        
        # 初始化已知 PR 列表
        await self._init_known_prs()
        
        # 启动轮询任务
        self._poll_task = asyncio.create_task(self._poll_loop())
        
        logger.info("GitHub 轮询监听器已启动")
    
    async def stop(self) -> None:
        """停止轮询"""
        if not self._running:
            return
        
        self._running = False
        
        if self._poll_task:
            self._poll_task.cancel()
            try:
                await self._poll_task
            except asyncio.CancelledError:
                pass
        
        logger.info("GitHub 轮询监听器已停止")
    
    async def _init_known_prs(self) -> None:
        """初始化已知 PR 列表"""
        try:
            logger.info("初始化已知 PR 列表...")
            
            # 获取当前所有 open 的 PR
            repository = self.client.get_repository(self.owner, self.repo)
            open_prs = list(repository.get_pulls(state='open'))
            
            for pr in open_prs:
                self._known_prs[pr.number] = {
                    'number': pr.number,
                    'title': pr.title,
                    'updated_at': pr.updated_at,
                    'head_sha': pr.head.sha
                }
            
            logger.info(f"已记录 {len(self._known_prs)} 个 open PR")
            
        except Exception as e:
            logger.error(f"初始化 PR 列表失败: {e}")
    
    async def _poll_loop(self) -> None:
        """轮询主循环"""
        while self._running:
            try:
                await self._check_pr_updates()
                await asyncio.sleep(self.poll_interval)
            except Exception as e:
                logger.error(f"轮询错误: {e}")
                await asyncio.sleep(5)  # 出错后短暂等待
    
    async def _check_pr_updates(self) -> None:
        """检查 PR 更新"""
        try:
            repository = self.client.get_repository(self.owner, self.repo)
            
            # 获取当前所有 open PR
            current_prs = {pr.number: pr for pr in repository.get_pulls(state='open')}
            
            # 检测新 PR
            for pr_number, pr in current_prs.items():
                if pr_number not in self._known_prs:
                    # 新 PR
                    logger.info(f"检测到新 PR #{pr_number}: {pr.title}")
                    await self._emit_pr_event('opened', pr)
                    self._known_prs[pr_number] = self._pr_to_dict(pr)
                else:
                    # 检查更新
                    known_pr = self._known_prs[pr_number]
                    if pr.updated_at != known_pr['updated_at']:
                        logger.info(f"PR #{pr_number} 已更新")
                        await self._emit_pr_event('synchronize', pr)
                        self._known_prs[pr_number] = self._pr_to_dict(pr)
            
            # 检测关闭的 PR
            closed_prs = []
            for pr_number in list(self._known_prs.keys()):
                if pr_number not in current_prs:
                    closed_prs.append(pr_number)
            
            for pr_number in closed_prs:
                logger.info(f"PR #{pr_number} 已关闭")
                await self._emit_pr_event('closed', {'number': pr_number})
                del self._known_prs[pr_number]
            
        except Exception as e:
            logger.error(f"检查 PR 更新失败: {e}")
    
    def _pr_to_dict(self, pr) -> Dict[str, Any]:
        """将 PR 对象转换为字典"""
        return {
            'number': pr.number,
            'title': pr.title,
            'updated_at': pr.updated_at,
            'head_sha': pr.head.sha if pr.head else None
        }
    
    async def _emit_pr_event(self, event_type: str, pr_data) -> None:
        """
        发送 PR 事件
        
        Args:
            event_type: 事件类型 (opened/synchronize/closed)
            pr_data: PR 数据 (对象或字典)
        """
        if isinstance(pr_data, dict):
            # 如果是关闭事件，pr_data 是简化字典
            pr_number = pr_data['number']
            pr_title = 'Unknown'
        else:
            pr_number = pr_data.number
            pr_title = pr_data.title
        
        event = {
            'event_id': f"poll_{int(time.time())}_{pr_number}",
            'source': 'github_poll',
            'event_type': f'pull_request.{event_type}',
            'timestamp': datetime.now().isoformat(),
            'payload': {
                'number': pr_number,
                'title': pr_title if isinstance(pr_data, dict) else pr_data.title,
                'action': event_type,
                'url': f"https://github.com/{self.owner}/{self.repo}/pull/{pr_number}"
            }
        }
        
        if self._event_callback:
            try:
                self._event_callback(event)
                logger.info(f"事件已触发: PR #{pr_number} {event_type}")
            except Exception as e:
                logger.error(f"事件回调失败: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """获取监听器统计"""
        return {
            'owner': self.owner,
            'repo': self.repo,
            'poll_interval': self.poll_interval,
            'running': self._running,
            'known_prs_count': len(self._known_prs),
            'known_prs': list(self._known_prs.keys())
        }


# 集成到 GitDiscoverer 的适配器
class GitHubPollAdapter:
    """
    GitHub 轮询适配器
    
    与现有发现层架构集成，作为 Webhook 的替代方案
    """
    
    def __init__(self, poll_interval: int = 60):
        """
        初始化适配器
        
        Args:
            poll_interval: 轮询间隔（秒）
        """
        self.poll_interval = poll_interval
        self.listeners: List[GitHubPollListener] = []
        self._event_callback: Optional[Callable[[Dict[str, Any]], None]] = None
        
        logger.info(f"GitHub 轮询适配器初始化，轮询间隔: {poll_interval}s")
    
    def on_event(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        """设置事件回调"""
        self._event_callback = callback
    
    def add_repository(self, owner: str, repo: str) -> GitHubPollListener:
        """
        添加要监听的仓库
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            
        Returns:
            GitHubPollListener 实例
        """
        listener = GitHubPollListener(
            owner=owner,
            repo=repo,
            poll_interval=self.poll_interval
        )
        listener.on_event(self._on_pr_event)
        self.listeners.append(listener)
        logger.info(f"添加仓库监听: {owner}/{repo}")
        return listener
    
    def _on_pr_event(self, event: Dict[str, Any]) -> None:
        """内部事件处理"""
        if self._event_callback:
            self._event_callback(event)
    
    async def start(self) -> None:
        """启动所有监听器"""
        logger.info(f"启动 {len(self.listeners)} 个仓库监听器")
        for listener in self.listeners:
            await listener.start()
    
    async def stop(self) -> None:
        """停止所有监听器"""
        logger.info("停止所有仓库监听器")
        for listener in self.listeners:
            await listener.stop()


# 使用示例和测试
if __name__ == '__main__':
    import sys
    
    print("=" * 60)
    print("GitHub PR 轮询监听器测试")
    print("=" * 60)
    
    # 检查参数
    if len(sys.argv) < 3:
        print("\n用法: python github_poll_listener.py <owner> <repo>")
        print("示例: python github_poll_listener.py ztlovezt my-repo")
        sys.exit(1)
    
    owner = sys.argv[1]
    repo = sys.argv[2]
    
    print(f"\n测试仓库: {owner}/{repo}")
    print(f"轮询间隔: 60 秒")
    print("按 Ctrl+C 停止\n")
    
    # 创建监听器
    listener = GitHubPollListener(owner, repo, poll_interval=60)
    
    # 设置事件回调
    def on_event(event):
        print(f"\n[事件] {event['event_type']}")
        print(f"  PR: #{event['payload']['number']} - {event['payload']['title']}")
        print(f"  URL: {event['payload']['url']}")
    
    listener.on_event(on_event)
    
    # 运行
    async def main():
        await listener.start()
        try:
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            print("\n\n停止中...")
            await listener.stop()
    
    asyncio.run(main())
    print("测试完成")
