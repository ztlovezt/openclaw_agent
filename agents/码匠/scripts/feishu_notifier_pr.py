"""
飞书 PR 审查通知器 - Phase 2

功能：
- Critical/High 优先级 PR 飞书通知
- 审查报告摘要推送
- 支持卡片消息格式

依赖：
    pip install requests
"""

import json
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class FeishuNotifierPR:
    """
    飞书 PR 审查通知器
    
    功能：
    - 高优先级 PR 实时通知
    - 审查结果摘要推送
    - 支持文本和卡片消息
    """
    
    def __init__(self, webhook_url: Optional[str] = None):
        """
        初始化通知器
        
        Args:
            webhook_url: 飞书机器人 Webhook URL，默认从环境变量 FEISHU_WEBHOOK_PR 读取
        """
        self.webhook_url = webhook_url or os.environ.get('FEISHU_WEBHOOK_PR')
        
        if not self.webhook_url:
            logger.warning("FEISHU_WEBHOOK_PR not set, notifications will be logged only")
        
        logger.info("Feishu PR notifier initialized")
    
    def notify_pr_review(
        self,
        pr_info: Dict[str, Any],
        review_result: Dict[str, Any],
        notify_threshold: str = "high"
    ) -> bool:
        """
        通知 PR 审查结果
        
        Args:
            pr_info: PR 信息
            review_result: 审查结果
            notify_threshold: 通知阈值 (critical/high/medium)
            
        Returns:
            是否成功发送
        """
        # 检查是否需要通知
        if not self._should_notify(review_result, notify_threshold):
            logger.info("Notification skipped (below threshold)")
            return True
        
        # 构建消息
        message = self._build_card_message(pr_info, review_result)
        
        # 发送通知
        return self._send_feishu_message(message)
    
    def notify_critical_pr(
        self,
        pr_info: Dict[str, Any],
        urgent_reason: str
    ) -> bool:
        """
        通知紧急 PR (Critical 级别)
        
        Args:
            pr_info: PR 信息
            urgent_reason: 紧急原因
            
        Returns:
            是否成功发送
        """
        message = {
            "msg_type": "interactive",
            "card": {
                "config": {"wide_screen_mode": True},
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": "🚨 紧急 PR 需要立即审查"
                    },
                    "template": "red"
                },
                "elements": [
                    {
                        "tag": "div",
                        "text": {
                            "tag": "lark_md",
                            "content": f"**PR**: [{pr_info.get('title', 'Unknown')}]({pr_info.get('url', '')})\n"
                                       f"**作者**: {pr_info.get('author', 'Unknown')}\n"
                                       f"**分支**: {pr_info.get('branch_from', '')} → {pr_info.get('branch_to', '')}\n"
                                       f"**原因**: {urgent_reason}"
                        }
                    },
                    {
                        "tag": "action",
                        "actions": [
                            {
                                "tag": "button",
                                "text": {"tag": "plain_text", "content": "查看 PR"},
                                "url": pr_info.get('url', ''),
                                "type": "primary"
                            }
                        ]
                    }
                ]
            }
        }
        
        return self._send_feishu_message(message)
    
    def _should_notify(
        self,
        review_result: Dict[str, Any],
        threshold: str
    ) -> bool:
        """
        检查是否需要通知
        
        Args:
            review_result: 审查结果
            threshold: 阈值
            
        Returns:
            是否需要通知
        """
        severity_levels = {'critical': 3, 'high': 2, 'medium': 1, 'low': 0}
        threshold_level = severity_levels.get(threshold, 2)
        
        issues = review_result.get('issues', [])
        
        for issue in issues:
            issue_level = severity_levels.get(issue.get('severity', 'low'), 0)
            if issue_level >= threshold_level:
                return True
        
        # 总体分数过低也通知
        if review_result.get('overall_score', 100) < 60:
            return True
        
        return False
    
    def _build_card_message(
        self,
        pr_info: Dict[str, Any],
        review_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        构建卡片消息
        
        Args:
            pr_info: PR 信息
            review_result: 审查结果
            
        Returns:
            飞书卡片消息
        """
        score = review_result.get('overall_score', 0)
        issues = review_result.get('issues', [])
        
        # 统计问题
        critical = sum(1 for i in issues if i.get('severity') == 'critical')
        high = sum(1 for i in issues if i.get('severity') == 'high')
        medium = sum(1 for i in issues if i.get('severity') == 'medium')
        
        # 根据分数确定颜色和标题
        if critical > 0 or score < 60:
            template = "red"
            title = "⚠️ PR 审查发现严重问题"
        elif high > 0 or score < 75:
            template = "orange"
            title = "⚡ PR 审查发现高风险问题"
        else:
            template = "blue"
            title = "📋 PR 审查报告"
        
        content = f"""**PR 信息**
标题: [{pr_info.get('title', 'Unknown')}]({pr_info.get('url', '')})
作者: {pr_info.get('author', 'Unknown')}
分支: {pr_info.get('branch_from', '')} → {pr_info.get('branch_to', '')}

**审查结果**
总体评分: {score}/100
Critical: {critical} | High: {high} | Medium: {medium}

**主要问题**
"""
        
        # 添加前3个问题
        for i, issue in enumerate(issues[:3], 1):
            emoji = {"critical": "🚨", "high": "⚠️", "medium": "💡", "low": "📝"}.get(
                issue.get('severity'), "•"
            )
            content += f"{i}. {emoji} {issue.get('message', '')[:50]}\n"
        
        if len(issues) > 3:
            content += f"\n... 还有 {len(issues) - 3} 个问题"
        
        message = {
            "msg_type": "interactive",
            "card": {
                "config": {"wide_screen_mode": True},
                "header": {
                    "title": {"tag": "plain_text", "content": title},
                    "template": template
                },
                "elements": [
                    {
                        "tag": "div",
                        "text": {"tag": "lark_md", "content": content}
                    },
                    {
                        "tag": "action",
                        "actions": [
                            {
                                "tag": "button",
                                "text": {"tag": "plain_text", "content": "查看 PR"},
                                "url": pr_info.get('url', ''),
                                "type": "primary"
                            }
                        ]
                    }
                ]
            }
        }
        
        return message
    
    def _send_feishu_message(self, message: Dict[str, Any]) -> bool:
        """
        发送飞书消息
        
        Args:
            message: 消息内容
            
        Returns:
            是否成功发送
        """
        if not self.webhook_url:
            logger.info("No webhook configured, logging message only")
            logger.info(f"Message: {json.dumps(message, ensure_ascii=False, indent=2)}")
            return True
        
        try:
            import requests
            
            response = requests.post(
                self.webhook_url,
                json=message,
                headers={"Content-Type": "application/json"},
                timeout=30
            )
            
            result = response.json()
            
            if result.get('code') == 0:
                logger.info("Feishu notification sent successfully")
                return True
            else:
                logger.error(f"Feishu API error: {result}")
                return False
                
        except Exception as e:
            logger.error(f"Error sending Feishu message: {e}")
            return False
    
    def send_text_message(self, content: str) -> bool:
        """
        发送纯文本消息（简单通知）
        
        Args:
            content: 消息内容
            
        Returns:
            是否成功发送
        """
        message = {
            "msg_type": "text",
            "content": {"text": content}
        }
        
        return self._send_feishu_message(message)


# 模块自测试
if __name__ == '__main__':
    print('=' * 60)
    print('Feishu Notifier PR Test')
    print('=' * 60)
    
    # 创建通知器
    notifier = FeishuNotifierPR()
    
    # 模拟PR信息
    pr_info = {
        'title': 'feat: Add user authentication',
        'author': 'developer',
        'url': 'https://github.com/test/repo/pull/123',
        'branch_from': 'feature/auth',
        'branch_to': 'main'
    }
    
    # 模拟审查结果（有严重问题）
    review_result = {
        'overall_score': 55,
        'issues': [
            {
                'severity': 'critical',
                'category': 'security',
                'message': 'Hardcoded password in auth.py',
                'file': 'src/auth.py'
            },
            {
                'severity': 'high',
                'category': 'security',
                'message': 'Use of eval() detected',
                'file': 'src/utils.py'
            },
            {
                'severity': 'medium',
                'category': 'quality',
                'message': 'Missing error handling',
                'file': 'src/api.py'
            }
        ]
    }
    
    # 测试通知
    print('\nTest 1: PR Review Notification')
    result = notifier.notify_pr_review(pr_info, review_result)
    print(f'Result: {"Sent" if result else "Failed"}')
    
    # 测试紧急通知
    print('\nTest 2: Critical PR Notification')
    result = notifier.notify_critical_pr(pr_info, 'Security vulnerability detected')
    print(f'Result: {"Sent" if result else "Failed"}')
    
    print('\n' + '=' * 60)
    print('Test completed')
    print('=' * 60)
