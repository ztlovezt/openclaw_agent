"""
GitHub评论提交器 - Phase 2

功能：
- 自动提交PR评论
- 支持行级评论 (Review Comment)
- 支持整体评论 (Issue Comment)
- 评论模板管理

依赖：
    pip install PyGithub
"""

import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

from github_client import GitHubClient

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GitHubCommenter:
    """
    GitHub评论提交器
    
    自动提交代码审查评论到GitHub PR：
    - 整体评论 (PR级别)
    - 行级评论 (代码审查)
    - 审查状态标记 (Approve/Request Changes/Comment)
    """
    
    def __init__(self, github_client: Optional[GitHubClient] = None):
        """
        初始化评论提交器
        
        Args:
            github_client: GitHubClient实例，如不提供则自动创建
        """
        self.client = github_client or GitHubClient()
        logger.info("GitHub commenter initialized")
    
    def post_review_report(
        self,
        owner: str,
        repo: str,
        pr_number: int,
        review_result: Dict[str, Any]
    ) -> bool:
        """
        提交完整审查报告
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            pr_number: PR编号
            review_result: 审查结果字典
            
        Returns:
            是否成功
        """
        try:
            # 生成评论内容
            comment_body = self._generate_comment(review_result)
            
            # 提交评论
            comment = self.client.post_pr_comment(owner, repo, pr_number, comment_body)
            
            if comment:
                logger.info(f"Review report posted: {comment.html_url}")
                return True
            else:
                logger.error("Failed to post review report")
                return False
                
        except Exception as e:
            logger.error(f"Error posting review report: {e}")
            return False
    
    def post_line_comments(
        self,
        owner: str,
        repo: str,
        pr_number: int,
        issues: List[Dict[str, Any]]
    ) -> int:
        """
        提交行级评论
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            pr_number: PR编号
            issues: 问题列表
            
        Returns:
            成功提交的评论数
        """
        success_count = 0
        
        for issue in issues:
            # 只提交有文件和行号的问题
            if not issue.get('file') or not issue.get('line'):
                continue
            
            try:
                from github_client import ReviewComment
                
                comment = ReviewComment(
                    body=self._format_line_comment(issue),
                    path=issue['file'],
                    line=issue['line'],
                    side='RIGHT'
                )
                
                if self.client.post_review_comment(owner, repo, pr_number, comment):
                    success_count += 1
                    logger.info(f"Line comment posted: {issue['file']}:{issue['line']}")
                    
            except Exception as e:
                logger.error(f"Error posting line comment: {e}")
        
        logger.info(f"Posted {success_count} line comments")
        return success_count
    
    def submit_review(
        self,
        owner: str,
        repo: str,
        pr_number: int,
        review_result: Dict[str, Any],
        submit_line_comments: bool = True
    ) -> Dict[str, Any]:
        """
        提交完整审查
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            pr_number: PR编号
            review_result: 审查结果
            submit_line_comments: 是否提交行级评论
            
        Returns:
            提交结果统计
        """
        result = {
            "report_posted": False,
            "line_comments_posted": 0,
            "total_issues": len(review_result.get('issues', [])),
            "errors": []
        }
        
        # 1. 提交整体审查报告
        try:
            result["report_posted"] = self.post_review_report(
                owner, repo, pr_number, review_result
            )
        except Exception as e:
            result["errors"].append(f"Report error: {e}")
        
        # 2. 提交行级评论
        if submit_line_comments and review_result.get('issues'):
            try:
                result["line_comments_posted"] = self.post_line_comments(
                    owner, repo, pr_number, review_result['issues']
                )
            except Exception as e:
                result["errors"].append(f"Line comments error: {e}")
        
        logger.info(f"Review submission completed: {result}")
        return result
    
    def _generate_comment(self, review_result: Dict[str, Any]) -> str:
        """
        生成评论内容
        
        Args:
            review_result: 审查结果
            
        Returns:
            Markdown格式评论
        """
        score = review_result.get('overall_score', 70)
        issues = review_result.get('issues', [])
        
        # 确定总体评价
        if score >= 90:
            grade = "Excellent"
            emoji = ""
        elif score >= 80:
            grade = "Good"
            emoji = ""
        elif score >= 70:
            grade = "Acceptable"
            emoji = ""
        elif score >= 60:
            grade = "Needs Improvement"
            emoji = ""
        else:
            grade = "Requires Changes"
            emoji = ""
        
        # 统计问题
        critical = sum(1 for i in issues if i.get('severity') == 'critical')
        high = sum(1 for i in issues if i.get('severity') == 'high')
        medium = sum(1 for i in issues if i.get('severity') == 'medium')
        low = sum(1 for i in issues if i.get('severity') == 'low')
        
        comment = f"""## Code Review Report

**Overall Score**: {score}/100 ({grade})

**Summary**:
- Critical Issues: {critical}
- High Priority: {high}
- Medium Priority: {medium}
- Low Priority: {low}

---

### Issues Found

"""
        
        # 按严重程度分组
        severity_order = ['critical', 'high', 'medium', 'low']
        severity_labels = {
            'critical': 'Critical',
            'high': 'High',
            'medium': 'Medium',
            'low': 'Low'
        }
        
        for severity in severity_order:
            severity_issues = [i for i in issues if i.get('severity') == severity]
            if severity_issues:
                comment += f"**{severity_labels[severity]}**\n\n"
                for i, issue in enumerate(severity_issues, 1):
                    file_info = f" in `{issue.get('file', 'unknown')}`"
                    if issue.get('line'):
                        file_info += f":{issue['line']}"
                    
                    comment += f"{i}. {issue.get('message', 'No message')}{file_info}\n"
                    if issue.get('suggestion'):
                        comment += f"   - Suggestion: {issue['suggestion']}\n"
                    comment += "\n"
        
        if not issues:
            comment += "No significant issues found.\n\n"
        
        # 添加AI分析摘要
        if review_result.get('ai_summary'):
            comment += f"---\n\n**AI Analysis Summary**: {review_result['ai_summary']}\n\n"
        
        # 添加建议
        suggestions = review_result.get('ai_suggestions', [])
        if suggestions:
            comment += "**Recommendations**:\n"
            for suggestion in suggestions:
                comment += f"- {suggestion}\n"
            comment += "\n"
        
        comment += "---\n*This review was generated by Code Review Agent*"
        
        return comment
    
    def _format_line_comment(self, issue: Dict[str, Any]) -> str:
        """
        格式化行级评论
        
        Args:
            issue: 问题字典
            
        Returns:
            评论内容
        """
        severity_emoji = {
            'critical': '',
            'high': '',
            'medium': '',
            'low': ''
        }
        
        emoji = severity_emoji.get(issue.get('severity'), '')
        
        comment = f"{emoji} **{issue.get('category', 'Issue').upper()}**: {issue.get('message', '')}"
        
        if issue.get('suggestion'):
            comment += f"\n\nSuggestion: {issue['suggestion']}"
        
        return comment


# 模块自测试
if __name__ == '__main__':
    print('=' * 60)
    print('GitHub Commenter Test')
    print('=' * 60)
    
    # 创建评论器
    try:
        commenter = GitHubCommenter()
        print('Commenter initialized: OK')
    except Exception as e:
        print(f'Initialization failed: {e}')
        exit(1)
    
    # 模拟审查结果
    review_result = {
        'overall_score': 75,
        'issues': [
            {
                'severity': 'critical',
                'category': 'security',
                'file': 'src/auth.py',
                'line': 15,
                'message': 'Hardcoded password detected',
                'suggestion': 'Use environment variables'
            },
            {
                'severity': 'high',
                'category': 'security',
                'file': 'src/utils.py',
                'line': 42,
                'message': 'Use of eval() is dangerous',
                'suggestion': 'Use json.loads() or ast.literal_eval()'
            }
        ],
        'ai_summary': 'Security issues need to be addressed before merging.',
        'ai_suggestions': ['Fix hardcoded credentials', 'Add input validation']
    }
    
    # 测试评论生成
    comment = commenter._generate_comment(review_result)
    print('\nGenerated Comment Preview:')
    print('-' * 60)
    print(comment[:500])
    print('...')
    print('-' * 60)
    
    print('\nTest completed successfully')
    print('=' * 60)
