"""
GitHub API 客户端 - Phase 1 基础版

功能：
- 封装 PyGithub 调用
- 获取 PR 详情、diff、文件列表
- 提交评论到 PR

依赖：
    pip install PyGithub
"""

import logging
import os
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# 尝试导入 PyGithub
try:
    from github import Github, Auth
    from github.PullRequest import PullRequest
    from github.PullRequestComment import PullRequestComment
    from github.Repository import Repository
    GITHUB_AVAILABLE = True
except ImportError:
    GITHUB_AVAILABLE = False
    print("警告: PyGithub 未安装，请运行: pip install PyGithub")


# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class PRFileChange:
    """PR 文件变更信息"""
    filename: str
    status: str  # added, removed, modified, renamed
    additions: int
    deletions: int
    changes: int
    patch: Optional[str] = None
    previous_filename: Optional[str] = None


@dataclass
class PRInfo:
    """PR 信息"""
    number: int
    title: str
    body: str
    state: str
    author: str
    branch_from: str
    branch_to: str
    url: str
    additions: int
    deletions: int
    changed_files: int
    created_at: datetime
    updated_at: datetime
    mergeable: Optional[bool] = None
    mergeable_state: Optional[str] = None


@dataclass
class ReviewComment:
    """审查评论"""
    body: str
    path: Optional[str] = None
    line: Optional[int] = None
    side: str = 'RIGHT'  # LEFT or RIGHT


class GitHubClient:
    """
    GitHub API 客户端
    
    封装 PyGithub，提供 PR 相关操作：
    - 获取 PR 详情
    - 获取文件变更列表
    - 获取 diff 内容
    - 提交评论
    """
    
    def __init__(self, token: Optional[str] = None):
        """
        初始化 GitHub 客户端
        
        Args:
            token: GitHub Personal Access Token
                  如果不提供，从环境变量 GITHUB_TOKEN 读取
        """
        if not GITHUB_AVAILABLE:
            raise ImportError("PyGithub 未安装，请运行: pip install PyGithub")
        
        self.token = token or os.environ.get('GITHUB_TOKEN')
        if not self.token:
            raise ValueError(
                "GitHub Token 未提供。\n"
                "请设置 GITHUB_TOKEN 环境变量或在初始化时传入。\n"
                "获取 Token: https://github.com/settings/tokens"
            )
        
        # 初始化 Github 客户端
        auth = Auth.Token(self.token)
        self.github = Github(auth=auth)
        
        # 验证连接
        self._verify_connection()
        
        logger.info("GitHub 客户端初始化完成")
    
    def _verify_connection(self):
        """验证 GitHub 连接"""
        try:
            user = self.github.get_user()
            logger.info(f"GitHub 连接成功，用户: {user.login}")
        except Exception as e:
            logger.error(f"GitHub 连接失败: {e}")
            raise
    
    def get_repository(self, owner: str, repo: str) -> Repository:
        """
        获取仓库对象
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            
        Returns:
            Repository 对象
        """
        full_name = f"{owner}/{repo}"
        try:
            repository = self.github.get_repo(full_name)
            logger.debug(f"获取仓库: {full_name}")
            return repository
        except Exception as e:
            logger.error(f"获取仓库失败 {full_name}: {e}")
            raise
    
    def get_pr(self, owner: str, repo: str, pr_number: int) -> PullRequest:
        """
        获取 PR 对象
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            pr_number: PR 编号
            
        Returns:
            PullRequest 对象
        """
        repository = self.get_repository(owner, repo)
        try:
            pr = repository.get_pull(pr_number)
            logger.debug(f"获取 PR #{pr_number}: {pr.title}")
            return pr
        except Exception as e:
            logger.error(f"获取 PR 失败 #{pr_number}: {e}")
            raise
    
    def get_pr_info(self, owner: str, repo: str, pr_number: int) -> PRInfo:
        """
        获取 PR 详细信息
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            pr_number: PR 编号
            
        Returns:
            PRInfo 数据类
        """
        pr = self.get_pr(owner, repo, pr_number)
        
        return PRInfo(
            number=pr.number,
            title=pr.title,
            body=pr.body or '',
            state=pr.state,
            author=pr.user.login if pr.user else 'unknown',
            branch_from=pr.head.ref,
            branch_to=pr.base.ref,
            url=pr.html_url,
            additions=pr.additions,
            deletions=pr.deletions,
            changed_files=pr.changed_files,
            created_at=pr.created_at,
            updated_at=pr.updated_at,
            mergeable=pr.mergeable,
            mergeable_state=pr.mergeable_state
        )
    
    def get_pr_files(self, owner: str, repo: str, pr_number: int) -> List[PRFileChange]:
        """
        获取 PR 变更文件列表
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            pr_number: PR 编号
            
        Returns:
            PRFileChange 列表
        """
        pr = self.get_pr(owner, repo, pr_number)
        
        files = []
        try:
            for file in pr.get_files():
                files.append(PRFileChange(
                    filename=file.filename,
                    status=file.status,
                    additions=file.additions,
                    deletions=file.deletions,
                    changes=file.changes,
                    patch=file.patch,
                    previous_filename=file.previous_filename
                ))
            
            logger.info(f"获取到 {len(files)} 个变更文件")
            return files
            
        except Exception as e:
            logger.error(f"获取文件列表失败: {e}")
            return []
    
    def get_pr_diff(self, owner: str, repo: str, pr_number: int) -> str:
        """
        获取 PR diff 内容
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            pr_number: PR 编号
            
        Returns:
            diff 文本
        """
        import requests
        
        url = f"https://api.github.com/repos/{owner}/{repo}/pulls/{pr_number}"
        headers = {
            'Authorization': f'token {self.token}',
            'Accept': 'application/vnd.github.v3.diff'
        }
        
        try:
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            diff_content = response.text
            logger.info(f"获取 diff 成功，大小: {len(diff_content)} 字符")
            return diff_content
        except Exception as e:
            logger.error(f"获取 diff 失败: {e}")
            return ""
    
    def post_pr_comment(
        self,
        owner: str,
        repo: str,
        pr_number: int,
        body: str
    ) -> Optional[PullRequestComment]:
        """
        提交 PR 评论
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            pr_number: PR 编号
            body: 评论内容
            
        Returns:
            PullRequestComment 对象
        """
        pr = self.get_pr(owner, repo, pr_number)
        
        try:
            comment = pr.create_issue_comment(body)
            logger.info(f"评论已提交: {comment.html_url}")
            return comment
        except Exception as e:
            logger.error(f"提交评论失败: {e}")
            return None
    
    def post_review_comment(
        self,
        owner: str,
        repo: str,
        pr_number: int,
        comment: ReviewComment
    ) -> bool:
        """
        提交行级审查评论
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            pr_number: PR 编号
            comment: ReviewComment 对象
            
        Returns:
            是否成功
        """
        pr = self.get_pr(owner, repo, pr_number)
        
        try:
            pr.create_review_comment(
                body=comment.body,
                path=comment.path,
                line=comment.line,
                side=comment.side
            )
            logger.info(f"行级评论已提交: {comment.path}:{comment.line}")
            return True
        except Exception as e:
            logger.error(f"提交行级评论失败: {e}")
            return False
    
    def get_pr_commits(
        self,
        owner: str,
        repo: str,
        pr_number: int
    ) -> List[Dict[str, Any]]:
        """
        获取 PR 包含的 commits
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            pr_number: PR 编号
            
        Returns:
            commit 列表
        """
        pr = self.get_pr(owner, repo, pr_number)
        
        commits = []
        try:
            for commit in pr.get_commits():
                commits.append({
                    'sha': commit.sha,
                    'message': commit.commit.message,
                    'author': commit.commit.author.name if commit.commit.author else 'unknown',
                    'date': commit.commit.author.date if commit.commit.author else None
                })
            
            logger.info(f"获取到 {len(commits)} 个 commits")
            return commits
            
        except Exception as e:
            logger.error(f"获取 commits 失败: {e}")
            return []
    
    def close(self):
        """关闭客户端连接"""
        if hasattr(self.github, 'close'):
            self.github.close()
            logger.info("GitHub 客户端已关闭")


# 模块自测试
if __name__ == '__main__':
    print("=" * 60)
    print("GitHub API 客户端测试")
    print("=" * 60)
    
    if not GITHUB_AVAILABLE:
        print("\n❌ PyGithub 未安装")
        print("请运行: pip install PyGithub")
        sys.exit(1)
    
    # 检查 Token
    token = os.environ.get('GITHUB_TOKEN')
    if not token:
        print("\n⚠️ GITHUB_TOKEN 环境变量未设置")
        print("测试将使用模拟模式")
        print("\n获取 Token:")
        print("1. 访问 https://github.com/settings/tokens")
        print("2. 点击 'Generate new token'")
        print("3. 勾选 'repo' 权限")
        print("4. 复制 Token 并设置环境变量:")
        print("   $env:GITHUB_TOKEN='your_token_here'")
        sys.exit(0)
    
    try:
        # 创建客户端
        client = GitHubClient(token)
        
        # 获取当前用户
        user = client.github.get_user()
        print(f"\n✅ 连接成功")
        print(f"用户: {user.login}")
        print(f"名称: {user.name or 'N/A'}")
        print(f"邮箱: {user.email or 'N/A'}")
        
        # 列出用户的仓库
        print("\n📁 你的仓库 (前5个):")
        repos = list(client.github.get_user().get_repos())[:5]
        for repo in repos:
            print(f"  - {repo.full_name} ({repo.stargazers_count}⭐)")
        
        print("\n" + "=" * 60)
        print("测试完成! 客户端工作正常。")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        sys.exit(1)
    
    finally:
        if 'client' in locals():
            client.close()
