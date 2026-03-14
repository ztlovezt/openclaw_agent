"""
GitHub Webhook 接收服务 - Phase 1 基础版

功能：
- 接收 GitHub PR 事件 Webhook
- 验证 Webhook Secret
- 解析事件并触发审查流程

启动方式:
    python github_webhook_server.py
    
或指定端口:
    python github_webhook_server.py --port 5000
"""

import argparse
import hashlib
import hmac
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

# 尝试导入 Flask
try:
    from flask import Flask, request, jsonify
    FLASK_AVAILABLE = True
except ImportError:
    FLASK_AVAILABLE = False
    print("错误: Flask 未安装，请运行: pip install flask")
    sys.exit(1)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 创建 Flask 应用
app = Flask(__name__)


class GitHubWebhookHandler:
    """
    GitHub Webhook 处理器
    
    处理 PR 相关事件：
    - pull_request.opened: PR 创建
    - pull_request.synchronize: PR 更新
    - pull_request.review_requested: 请求审查
    """
    
    # 支持的事件类型
    SUPPORTED_EVENTS = {
        'pull_request': [
            'opened',
            'synchronize', 
            'reopened',
            'review_requested'
        ],
        'pull_request_review': [
            'submitted'
        ]
    }
    
    def __init__(self, secret: Optional[str] = None):
        """
        初始化 Webhook 处理器
        
        Args:
            secret: GitHub Webhook Secret (用于验证签名)
        """
        self.secret = secret or os.environ.get('GITHUB_WEBHOOK_SECRET')
        self.event_handlers = {}
        
        # 注册默认处理器
        self.register_handler('pull_request', self._handle_pull_request)
        self.register_handler('pull_request_review', self._handle_pull_request_review)
        
        logger.info(f"Webhook 处理器初始化完成 (Secret: {'已配置' if self.secret else '未配置'})")
    
    def register_handler(self, event_type: str, handler: callable):
        """
        注册事件处理器
        
        Args:
            event_type: 事件类型 (如 'pull_request')
            handler: 处理函数
        """
        self.event_handlers[event_type] = handler
        logger.debug(f"注册处理器: {event_type}")
    
    def verify_signature(self, payload: bytes, signature: str) -> bool:
        """
        验证 GitHub Webhook 签名
        
        Args:
            payload: 请求体字节
            signature: X-Hub-Signature-256 头
            
        Returns:
            签名是否有效
        """
        if not self.secret:
            logger.warning("未配置 Webhook Secret，跳过签名验证")
            return True
        
        if not signature:
            logger.warning("请求缺少签名头")
            return False
        
        # 计算预期签名
        expected_signature = 'sha256=' + hmac.new(
            self.secret.encode('utf-8'),
            payload,
            hashlib.sha256
        ).hexdigest()
        
        # 使用常量时间比较防止时序攻击
        return hmac.compare_digest(expected_signature, signature)
    
    def process_event(self, event_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理 Webhook 事件
        
        Args:
            event_type: 事件类型
            payload: 事件数据
            
        Returns:
            处理结果
        """
        logger.info(f"处理事件: {event_type}")
        
        # 获取动作类型
        action = payload.get('action', 'unknown')
        logger.info(f"动作: {action}")
        
        # 检查是否支持该事件类型
        if event_type not in self.SUPPORTED_EVENTS:
            return {
                'status': 'ignored',
                'reason': f'不支持的事件类型: {event_type}'
            }
        
        # 检查动作是否支持
        supported_actions = self.SUPPORTED_EVENTS.get(event_type, [])
        if action not in supported_actions:
            return {
                'status': 'ignored', 
                'reason': f'不支持的动作: {action}'
            }
        
        # 调用处理器
        handler = self.event_handlers.get(event_type)
        if handler:
            return handler(payload)
        
        return {
            'status': 'error',
            'reason': '未找到处理器'
        }
    
    def _handle_pull_request(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理 Pull Request 事件
        
        Args:
            payload: PR 事件数据
            
        Returns:
            处理结果
        """
        pr_data = payload.get('pull_request', {})
        action = payload.get('action', 'unknown')
        
        # 提取关键信息
        pr_info = {
            'number': pr_data.get('number'),
            'title': pr_data.get('title'),
            'body': pr_data.get('body', '')[:500],  # 限制长度
            'state': pr_data.get('state'),
            'author': pr_data.get('user', {}).get('login'),
            'branch_from': pr_data.get('head', {}).get('ref'),
            'branch_to': pr_data.get('base', {}).get('ref'),
            'url': pr_data.get('html_url'),
            'additions': pr_data.get('additions', 0),
            'deletions': pr_data.get('deletions', 0),
            'changed_files': pr_data.get('changed_files', 0),
            'created_at': pr_data.get('created_at'),
            'updated_at': pr_data.get('updated_at')
        }
        
        logger.info(f"PR #{pr_info['number']}: {pr_info['title']}")
        logger.info(f"作者: {pr_info['author']}")
        logger.info(f"分支: {pr_info['branch_from']} → {pr_info['branch_to']}")
        logger.info(f"变更: +{pr_info['additions']} -{pr_info['deletions']} ({pr_info['changed_files']} files)")
        
        # 检查是否需要跳过
        if self._should_skip_pr(pr_data):
            return {
                'status': 'skipped',
                'reason': '根据规则跳过',
                'pr_info': pr_info
            }
        
        # 触发审查流程 (Phase 1: 仅记录，不实际审查)
        # TODO: Phase 2 中接入 PR 审查器
        self._trigger_review(pr_info)
        
        return {
            'status': 'success',
            'action': action,
            'pr_info': pr_info,
            'message': 'PR 事件已接收，审查任务已创建'
        }
    
    def _handle_pull_request_review(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理 PR Review 事件
        
        Args:
            payload: Review 事件数据
            
        Returns:
            处理结果
        """
        review_data = payload.get('review', {})
        pr_data = payload.get('pull_request', {})
        
        review_info = {
            'pr_number': pr_data.get('number'),
            'reviewer': review_data.get('user', {}).get('login'),
            'state': review_data.get('state'),  # commented, approved, changes_requested
            'body': review_data.get('body', '')[:200]
        }
        
        logger.info(f"PR #{review_info['pr_number']} 收到 Review")
        logger.info(f"Reviewer: {review_info['reviewer']}, State: {review_info['state']}")
        
        return {
            'status': 'success',
            'review_info': review_info
        }
    
    def _should_skip_pr(self, pr_data: Dict[str, Any]) -> bool:
        """
        判断是否应该跳过该 PR
        
        Args:
            pr_data: PR 数据
            
        Returns:
            是否跳过
        """
        title = pr_data.get('title', '').lower()
        labels = [label.get('name', '').lower() for label in pr_data.get('labels', [])]
        author = pr_data.get('user', {}).get('login', '').lower()
        
        # 跳过 WIP PR
        if '[wip]' in title or 'wip' in labels:
            logger.info(f"跳过 WIP PR: {title}")
            return True
        
        # 跳过 bot 创建的 PR
        if '[bot]' in author or author.endswith('[bot]'):
            logger.info(f"跳过 Bot PR: {author}")
            return True
        
        return False
    
    def _trigger_review(self, pr_info: Dict[str, Any]):
        """
        触发代码审查
        
        Phase 1: 仅记录日志
        Phase 2: 调用 PRAnalyzer 进行实际审查
        """
        logger.info(f"=" * 60)
        logger.info(f"🔍 审查任务已创建")
        logger.info(f"PR: #{pr_info['number']} - {pr_info['title']}")
        logger.info(f"URL: {pr_info['url']}")
        logger.info(f"=" * 60)
        
        # TODO: Phase 2 接入实际审查逻辑
        # from pr_reviewer import PRReviewer
        # reviewer = PRReviewer()
        # review_result = reviewer.review(pr_info)


# 创建全局处理器实例
webhook_handler = None


def init_handler(secret: Optional[str] = None):
    """初始化 Webhook 处理器"""
    global webhook_handler
    webhook_handler = GitHubWebhookHandler(secret)


@app.route('/github/webhook', methods=['POST'])
def github_webhook():
    """
    GitHub Webhook 接收端点
    
    Returns:
        JSON 响应
    """
    if webhook_handler is None:
        return jsonify({'error': 'Webhook handler not initialized'}), 500
    
    # 获取签名
    signature = request.headers.get('X-Hub-Signature-256')
    event_type = request.headers.get('X-GitHub-Event')
    
    # 获取原始请求体
    payload_bytes = request.get_data()
    
    # 验证签名
    if not webhook_handler.verify_signature(payload_bytes, signature):
        logger.warning("签名验证失败")
        return jsonify({'error': 'Invalid signature'}), 401
    
    # 解析 JSON
    try:
        payload = request.get_json()
    except Exception as e:
        logger.error(f"解析 JSON 失败: {e}")
        return jsonify({'error': 'Invalid JSON'}), 400
    
    # 处理事件
    result = webhook_handler.process_event(event_type, payload)
    
    return jsonify(result), 200


@app.route('/health', methods=['GET'])
def health_check():
    """健康检查端点"""
    return jsonify({
        'status': 'ok',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0-phase1'
    }), 200


@app.route('/', methods=['GET'])
def index():
    """首页"""
    return jsonify({
        'service': 'GitHub PR Review Webhook Server',
        'version': '1.0.0-phase1',
        'endpoints': [
            '/github/webhook - Webhook 接收端点 (POST)',
            '/health - 健康检查 (GET)'
        ]
    }), 200


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='GitHub Webhook Server')
    parser.add_argument('--port', type=int, default=5000, help='服务端口 (默认: 5000)')
    parser.add_argument('--host', type=str, default='0.0.0.0', help='绑定地址 (默认: 0.0.0.0)')
    parser.add_argument('--secret', type=str, help='GitHub Webhook Secret')
    parser.add_argument('--debug', action='store_true', help='调试模式')
    
    args = parser.parse_args()
    
    # 设置日志级别
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # 初始化处理器
    init_handler(args.secret)
    
    logger.info("=" * 60)
    logger.info("🚀 GitHub Webhook 服务启动")
    logger.info(f"监听地址: {args.host}:{args.port}")
    logger.info(f"Webhook 端点: http://{args.host}:{args.port}/github/webhook")
    logger.info(f"健康检查: http://{args.host}:{args.port}/health")
    logger.info("=" * 60)
    
    # 启动 Flask
    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == '__main__':
    main()
