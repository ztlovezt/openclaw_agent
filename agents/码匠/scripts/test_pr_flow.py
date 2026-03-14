"""
PR 审查流程测试脚本 - Phase 1

功能：
- 测试 Webhook 接收
- 测试 GitHub 客户端连接
- 测试基础审查器
- 端到端流程验证

使用方法：
    python test_pr_flow.py
    python test_pr_flow.py --test webhook
    python test_pr_flow.py --test github
    python test_pr_flow.py --test reviewer
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

# 添加脚本目录到路径
sys.path.insert(0, str(Path(__file__).parent))


def test_webhook_server():
    """测试 Webhook 服务"""
    print("\n" + "=" * 60)
    print("🧪 测试 Webhook 服务")
    print("=" * 60)
    
    try:
        from github_webhook_server import GitHubWebhookHandler
        
        # 创建处理器
        handler = GitHubWebhookHandler(secret="test_secret")
        
        # 测试签名验证
        import hmac
        import hashlib
        
        payload = b'{"action":"opened","number":1}'
        signature = 'sha256=' + hmac.new(
            b"test_secret",
            payload,
            hashlib.sha256
        ).hexdigest()
        
        is_valid = handler.verify_signature(payload, signature)
        print(f"✅ 签名验证: {'通过' if is_valid else '失败'}")
        
        # 测试事件处理
        test_payload = {
            'action': 'opened',
            'number': 123,
            'pull_request': {
                'number': 123,
                'title': 'Test PR',
                'body': 'Test description',
                'state': 'open',
                'user': {'login': 'test_user'},
                'head': {'ref': 'feature/test'},
                'base': {'ref': 'main'},
                'html_url': 'https://github.com/test/repo/pull/123',
                'additions': 100,
                'deletions': 10,
                'changed_files': 5,
                'created_at': datetime.now().isoformat(),
                'updated_at': datetime.now().isoformat(),
                'labels': []
            }
        }
        
        result = handler.process_event('pull_request', test_payload)
        print(f"✅ 事件处理: {result['status']}")
        print(f"   消息: {result.get('message', 'N/A')}")
        
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_github_client():
    """测试 GitHub 客户端"""
    print("\n" + "=" * 60)
    print("🧪 测试 GitHub 客户端")
    print("=" * 60)
    
    try:
        from github_client import GitHubClient
        
        # 检查 Token
        token = os.environ.get('GITHUB_TOKEN')
        if not token:
            print("⚠️ GITHUB_TOKEN 未设置，跳过实时测试")
            print("   设置方法: $env:GITHUB_TOKEN='your_token'")
            return True  # 不算失败，只是跳过
        
        # 创建客户端
        client = GitHubClient(token)
        
        # 获取当前用户
        user = client.github.get_user()
        print(f"✅ 连接成功: {user.login}")
        
        # 列出仓库
        repos = list(client.github.get_user().get_repos())[:3]
        if repos:
            print(f"✅ 获取仓库列表: {len(repos)} 个")
            for repo in repos:
                print(f"   - {repo.full_name}")
        
        client.close()
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_reviewer():
    """测试基础审查器"""
    print("\n" + "=" * 60)
    print("🧪 测试基础审查器")
    print("=" * 60)
    
    try:
        from pr_reviewer_basic import BasicPRReviewer
        
        # 创建审查器
        reviewer = BasicPRReviewer()
        
        # 模拟 PR 数据
        test_files = [
            {
                'filename': 'src/auth.py',
                'status': 'added',
                'additions': 50,
                'deletions': 0,
                'patch': '+ password = "secret123"\n+ eval(user_input)'
            },
            {
                'filename': 'config/settings.py',
                'status': 'modified',
                'additions': 10,
                'deletions': 2,
                'patch': '+ API_KEY = "sk-test-key"'
            }
        ]
        
        # 执行审查
        result = reviewer.review(
            pr_number=1,
            pr_title='Test PR with security issues',
            pr_body='This is a test PR',
            files=test_files,
            diff_content='+ sk-live-api-key\n+ password = "test"'
        )
        
        print(f"✅ 审查完成")
        print(f"   评分: {result.overall_score}/100")
        print(f"   问题数: {len(result.issues)}")
        
        # 验证结果
        assert result.pr_number == 1
        assert 0 <= result.overall_score <= 100
        assert len(result.issues) > 0  # 应该发现问题
        
        # 检查是否有安全问题
        security_issues = [i for i in result.issues if i.category == 'security']
        print(f"   安全问题: {len(security_issues)} 个")
        
        # 测试 Markdown 输出
        markdown = result.to_markdown()
        assert len(markdown) > 0
        print(f"✅ Markdown 报告生成: {len(markdown)} 字符")
        
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_end_to_end():
    """端到端流程测试"""
    print("\n" + "=" * 60)
    print("🧪 端到端流程测试 (模拟)")
    print("=" * 60)
    
    try:
        from github_webhook_server import GitHubWebhookHandler
        from pr_reviewer_basic import BasicPRReviewer
        
        # 模拟 Webhook 事件
        webhook_payload = {
            'action': 'opened',
            'number': 42,
            'pull_request': {
                'number': 42,
                'title': 'feat: Add user login with password auth',
                'body': 'Implements user authentication. TODO: Add more tests',
                'state': 'open',
                'user': {'login': 'developer'},
                'head': {'ref': 'feature/login'},
                'base': {'ref': 'main'},
                'html_url': 'https://github.com/test/repo/pull/42',
                'additions': 150,
                'deletions': 10,
                'changed_files': 3,
                'created_at': datetime.now().isoformat(),
                'updated_at': datetime.now().isoformat(),
                'labels': []
            }
        }
        
        # 1. Webhook 接收
        print("1️⃣ 模拟 Webhook 接收...")
        handler = GitHubWebhookHandler()
        result = handler.process_event('pull_request', webhook_payload)
        print(f"   状态: {result['status']}")
        
        # 2. 模拟文件数据
        print("2️⃣ 模拟获取文件数据...")
        files = [
            {
                'filename': 'src/auth.py',
                'status': 'added',
                'additions': 80,
                'deletions': 0,
                'patch': '+ def login():\n+     password = "admin123"\n+     eval(request.data)'
            },
            {
                'filename': 'config/settings.py',
                'status': 'modified',
                'additions': 20,
                'deletions': 5,
                'patch': '+ SECRET_KEY = "sk-production-key"'
            },
            {
                'filename': 'tests/test_auth.py',
                'status': 'added',
                'additions': 50,
                'deletions': 0,
                'patch': '+ def test_login(): pass'
            }
        ]
        print(f"   获取到 {len(files)} 个文件")
        
        # 3. 执行审查
        print("3️⃣ 执行代码审查...")
        reviewer = BasicPRReviewer()
        review_result = reviewer.review(
            pr_number=webhook_payload['pull_request']['number'],
            pr_title=webhook_payload['pull_request']['title'],
            pr_body=webhook_payload['pull_request']['body'],
            files=files
        )
        print(f"   评分: {review_result.overall_score}/100")
        print(f"   问题: {len(review_result.issues)} 个")
        
        # 4. 生成报告
        print("4️⃣ 生成审查报告...")
        report = review_result.to_markdown()
        print(f"   报告长度: {len(report)} 字符")
        
        # 5. 输出摘要
        print("\n📊 审查摘要:")
        for key, value in review_result.summary.items():
            print(f"   {key}: {value}")
        
        # 显示部分报告
        print("\n📝 报告预览 (前500字符):")
        print("-" * 60)
        print(report[:500])
        print("-" * 60)
        
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='PR 审查流程测试')
    parser.add_argument(
        '--test',
        choices=['webhook', 'github', 'reviewer', 'e2e', 'all'],
        default='all',
        help='要运行的测试 (默认: all)'
    )
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("🚀 GitHub PR 审查系统 - Phase 1 测试")
    print("=" * 60)
    
    results = {}
    
    # 运行测试
    if args.test in ['webhook', 'all']:
        results['webhook'] = test_webhook_server()
    
    if args.test in ['github', 'all']:
        results['github'] = test_github_client()
    
    if args.test in ['reviewer', 'all']:
        results['reviewer'] = test_reviewer()
    
    if args.test in ['e2e', 'all']:
        results['e2e'] = test_end_to_end()
    
    # 输出结果
    print("\n" + "=" * 60)
    print("📋 测试结果汇总")
    print("=" * 60)
    
    for name, passed in results.items():
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"{name:15} {status}")
    
    all_passed = all(results.values())
    
    print("\n" + "=" * 60)
    if all_passed:
        print("🎉 所有测试通过! Phase 1 基础版就绪。")
    else:
        print("⚠️ 部分测试失败，请检查错误信息。")
    print("=" * 60)
    
    return 0 if all_passed else 1


if __name__ == '__main__':
    sys.exit(main())
