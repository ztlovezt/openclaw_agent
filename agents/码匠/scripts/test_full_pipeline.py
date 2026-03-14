"""
GitHub PR 审查完整流程测试

测试完整端到端流程:
1. 轮询检测 PR
2. 获取 PR 详情/diff/文件
3. 基础规则审查
4. AI 深度分析 (GLM-5)
5. 合并审查结果
6. 提交 GitHub 评论
7. 飞书通知 (高优先级)

仓库: ztlovezt/openclaw_agent
"""

import asyncio
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

# 添加脚本目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from github_client import GitHubClient
from pr_reviewer_basic import BasicPRReviewer
from pr_analyzer_ai import PRAnalyzerAI
from github_commenter import GitHubCommenter
from feishu_notifier_pr import FeishuNotifierPR

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class PRReviewPipeline:
    """PR 审查完整流程管道"""
    
    def __init__(self, owner: str, repo: str):
        """
        初始化审查管道
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
        """
        self.owner = owner
        self.repo = repo
        
        # 初始化各组件
        self.github_client = GitHubClient()
        self.basic_reviewer = BasicPRReviewer()
        self.ai_analyzer = PRAnalyzerAI()
        self.commenter = GitHubCommenter(self.github_client)
        self.notifier = FeishuNotifierPR()
        
        logger.info(f"PR审查管道初始化: {owner}/{repo}")
    
    async def process_pr(self, pr_number: int) -> dict:
        """
        处理单个 PR 的完整审查流程
        
        Args:
            pr_number: PR 编号
            
        Returns:
            处理结果
        """
        result = {
            'pr_number': pr_number,
            'status': 'started',
            'steps': [],
            'errors': []
        }
        
        try:
            # Step 1: 获取 PR 详情
            logger.info(f"Step 1: 获取 PR #{pr_number} 详情")
            pr_info = self.github_client.get_pr_info(self.owner, self.repo, pr_number)
            files = self.github_client.get_pr_files(self.owner, self.repo, pr_number)
            diff = self.github_client.get_pr_diff(self.owner, self.repo, pr_number)
            
            result['steps'].append({
                'step': 'fetch_pr',
                'status': 'success',
                'pr_title': pr_info.title,
                'files_count': len(files),
                'diff_size': len(diff)
            })
            logger.info(f"  PR: {pr_info.title}")
            logger.info(f"  文件数: {len(files)}, Diff大小: {len(diff)} 字符")
            
            # Step 2: 基础规则审查
            logger.info(f"Step 2: 基础规则审查")
            files_data = [
                {
                    'filename': f.filename,
                    'status': f.status,
                    'additions': f.additions,
                    'deletions': f.deletions,
                    'patch': f.patch or ''
                }
                for f in files
            ]
            
            basic_result = self.basic_reviewer.review(
                pr_number=pr_number,
                pr_title=pr_info.title,
                pr_body=pr_info.body,
                files=files_data,
                diff_content=diff
            )
            
            result['steps'].append({
                'step': 'basic_review',
                'status': 'success',
                'score': basic_result.overall_score,
                'issues_count': len(basic_result.issues)
            })
            logger.info(f"  基础评分: {basic_result.overall_score}/100")
            logger.info(f"  发现问题: {len(basic_result.issues)} 个")
            
            # Step 3: AI 深度分析
            logger.info(f"Step 3: AI 深度分析 (GLM-5)")
            changed_files = [{'filename': f.filename} for f in files]
            ai_result = self.ai_analyzer.analyze_pr(
                pr_title=pr_info.title,
                pr_body=pr_info.body,
                changed_files=changed_files,
                diff_content=diff
            )
            
            result['steps'].append({
                'step': 'ai_analysis',
                'status': 'success',
                'ai_provider': self.ai_analyzer.provider or 'simulated',
                'overall_score': ai_result.overall_score,
                'security_score': ai_result.security_score
            })
            logger.info(f"  AI 提供商: {self.ai_analyzer.provider or 'simulated'}")
            logger.info(f"  AI 评分: {ai_result.overall_score}/100")
            
            # Step 4: 合并审查结果
            logger.info(f"Step 4: 合并审查结果")
            merged_result = self.ai_analyzer.merge_with_basic_review(
                ai_result, basic_result.issues
            )
            
            result['steps'].append({
                'step': 'merge_results',
                'status': 'success',
                'final_score': merged_result['overall_score'],
                'total_issues': len(merged_result['issues'])
            })
            logger.info(f"  最终评分: {merged_result['overall_score']}/100")
            logger.info(f"  总问题数: {len(merged_result['issues'])}")
            
            # Step 5: 提交 GitHub 评论
            logger.info(f"Step 5: 提交 GitHub 评论")
            try:
                comment_result = self.commenter.submit_review(
                    self.owner, self.repo, pr_number, merged_result,
                    submit_line_comments=False  # Phase 2: 先只提交整体评论
                )
                
                result['steps'].append({
                    'step': 'github_comment',
                    'status': 'success' if comment_result['report_posted'] else 'failed',
                    'report_posted': comment_result['report_posted']
                })
                logger.info(f"  评论提交: {'成功' if comment_result['report_posted'] else '失败'}")
            except Exception as e:
                result['steps'].append({
                    'step': 'github_comment',
                    'status': 'error',
                    'error': str(e)
                })
                result['errors'].append(f"GitHub评论失败: {e}")
                logger.error(f"  GitHub评论失败: {e}")
            
            # Step 6: 飞书通知
            logger.info(f"Step 6: 飞书通知")
            try:
                pr_info_dict = {
                    'title': pr_info.title,
                    'author': pr_info.author,
                    'url': pr_info.url,
                    'branch_from': pr_info.branch_from,
                    'branch_to': pr_info.branch_to
                }
                
                notify_result = self.notifier.notify_pr_review(
                    pr_info_dict, merged_result, notify_threshold="high"
                )
                
                result['steps'].append({
                    'step': 'feishu_notify',
                    'status': 'success' if notify_result else 'failed'
                })
                logger.info(f"  飞书通知: {'成功' if notify_result else '失败/跳过'}")
            except Exception as e:
                result['steps'].append({
                    'step': 'feishu_notify',
                    'status': 'error',
                    'error': str(e)
                })
                result['errors'].append(f"飞书通知失败: {e}")
                logger.error(f"  飞书通知失败: {e}")
            
            result['status'] = 'completed'
            logger.info(f"PR #{pr_number} 审查流程完成!")
            
        except Exception as e:
            result['status'] = 'failed'
            result['errors'].append(str(e))
            logger.error(f"处理 PR #{pr_number} 失败: {e}")
        
        return result
    
    async def run_demo(self) -> dict:
        """
        运行演示测试
        
        获取仓库的 open PR 进行审查，如果没有则返回状态
        """
        logger.info("=" * 60)
        logger.info("GitHub PR 审查完整流程测试")
        logger.info("=" * 60)
        logger.info(f"目标仓库: {self.owner}/{self.repo}")
        logger.info("")
        
        try:
            # 获取仓库的所有 open PR
            logger.info("获取仓库 PR 列表...")
            repository = self.github_client.get_repository(self.owner, self.repo)
            open_prs = list(repository.get_pulls(state='open'))
            
            logger.info(f"找到 {len(open_prs)} 个 open PR")
            
            if not open_prs:
                logger.info("没有 open PR，无法进行审查测试")
                return {
                    'status': 'no_prs',
                    'message': '仓库中没有 open PR，请创建一个 PR 进行测试'
                }
            
            # 处理第一个 PR
            pr = open_prs[0]
            logger.info(f"选择 PR #{pr.number}: {pr.title}")
            logger.info("")
            
            result = await self.process_pr(pr.number)
            
            # 输出结果摘要
            logger.info("")
            logger.info("=" * 60)
            logger.info("测试完成!")
            logger.info("=" * 60)
            logger.info(f"状态: {result['status']}")
            logger.info(f"执行步骤: {len(result['steps'])}")
            
            if result['errors']:
                logger.warning(f"错误: {len(result['errors'])}")
                for error in result['errors']:
                    logger.warning(f"  - {error}")
            
            return result
            
        except Exception as e:
            logger.error(f"测试失败: {e}")
            return {
                'status': 'error',
                'error': str(e)
            }


async def main():
    """主函数"""
    # 仓库配置
    OWNER = "ztlovezt"
    REPO = "openclaw_agent"
    
    # 创建管道
    pipeline = PRReviewPipeline(OWNER, REPO)
    
    # 运行演示
    result = await pipeline.run_demo()
    
    # 输出 JSON 结果
    print("\n" + "=" * 60)
    print("详细结果 (JSON):")
    print("=" * 60)
    print(json.dumps(result, indent=2, default=str))


if __name__ == '__main__':
    asyncio.run(main())
