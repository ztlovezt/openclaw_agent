"""
PR 基础审查引擎 - Phase 1

功能：
- 关键词扫描 (安全风险/代码质量)
- 统计信息分析
- 生成基础审查报告

Phase 1 限制：
- 不使用 AI，仅基于规则分析
- 仅输出到控制台/日志
- 不自动提交 GitHub 评论
"""

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class ReviewIssue:
    """审查发现的问题"""
    severity: str  # critical, high, medium, low
    category: str  # security, bug, style, performance, etc.
    message: str
    file: Optional[str] = None
    line: Optional[int] = None
    suggestion: Optional[str] = None


@dataclass
class ReviewResult:
    """审查结果"""
    pr_number: int
    pr_title: str
    overall_score: int  # 0-100
    issues: List[ReviewIssue] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)
    generated_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'pr_number': self.pr_number,
            'pr_title': self.pr_title,
            'overall_score': self.overall_score,
            'issues': [
                {
                    'severity': issue.severity,
                    'category': issue.category,
                    'message': issue.message,
                    'file': issue.file,
                    'line': issue.line,
                    'suggestion': issue.suggestion
                }
                for issue in self.issues
            ],
            'summary': self.summary,
            'generated_at': self.generated_at.isoformat()
        }
    
    def to_markdown(self) -> str:
        """生成 Markdown 报告"""
        lines = [
            "## 🤖 Agent Code Review Report (Phase 1)",
            "",
            f"**PR**: #{self.pr_number} - {self.pr_title}",
            f"**评分**: {self.overall_score}/100",
            f"**时间**: {self.generated_at.strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "---",
            "",
            "### 📊 审查摘要",
            "",
        ]
        
        # 添加摘要统计
        for key, value in self.summary.items():
            lines.append(f"- **{key}**: {value}")
        
        lines.extend(["", "---", "", "### ⚠️ 发现的问题", ""])
        
        # 按严重程度分组
        severity_order = ['critical', 'high', 'medium', 'low']
        severity_emoji = {
            'critical': '🔴',
            'high': '🟠',
            'medium': '🟡',
            'low': '🔵'
        }
        severity_title = {
            'critical': 'Critical (必须修复)',
            'high': 'High (建议修复)',
            'medium': 'Medium (可选优化)',
            'low': 'Low (参考)'
        }
        
        issues_by_severity = {s: [] for s in severity_order}
        for issue in self.issues:
            issues_by_severity.get(issue.severity, issues_by_severity['low']).append(issue)
        
        # 输出各组问题
        for severity in severity_order:
            issues = issues_by_severity[severity]
            if not issues:
                continue
            
            lines.append(f"#### {severity_emoji[severity]} {severity_title[severity]}")
            lines.append("")
            
            for i, issue in enumerate(issues, 1):
                lines.append(f"{i}. **[{issue.category}]** {issue.message}")
                if issue.file:
                    lines.append(f"   - 文件: `{issue.file}`")
                if issue.line:
                    lines.append(f"   - 行号: {issue.line}")
                if issue.suggestion:
                    lines.append(f"   - 建议: {issue.suggestion}")
                lines.append("")
        
        if not self.issues:
            lines.append("✅ 未发现明显问题")
            lines.append("")
        
        lines.extend([
            "---",
            "",
            "*注: 这是 Phase 1 基础版审查报告，仅包含规则扫描结果。*",
            "*Phase 2 将接入 AI 进行深度代码分析。*"
        ])
        
        return '\n'.join(lines)


class BasicPRReviewer:
    """
    PR 基础审查器
    
    Phase 1 功能：
    - 关键词扫描 (安全风险、代码质量问题)
    - 文件类型检查
    - 变更规模评估
    - 生成基础报告
    """
    
    # 安全风险关键词
    SECURITY_PATTERNS = [
        (r'password\s*=\s*["\'][^"\']+["\']', '硬编码密码'),
        (r'secret\s*=\s*["\'][^"\']+["\']', '硬编码密钥'),
        (r'api_key\s*=\s*["\'][^"\']+["\']', '硬编码 API Key'),
        (r'token\s*=\s*["\'][^"\']+["\']', '硬编码 Token'),
        (r'eval\s*\(', '使用 eval()'),
        (r'exec\s*\(', '使用 exec()'),
        (r'subprocess\.call\s*\([^)]*shell\s*=\s*True', 'shell=True 安全风险'),
        (r'\.format\s*\([^)]*%', '字符串格式化 SQL 注入风险'),
        (r'f["\'][^"\']*{[^}]+}[^"\']*["\'].*SELECT|INSERT|UPDATE|DELETE', 'f-string SQL 拼接'),
    ]
    
    # 代码质量问题关键词
    QUALITY_PATTERNS = [
        (r'TODO|FIXME|XXX|HACK', '遗留 TODO/FIXME'),
        (r'print\s*\(', '使用 print (建议使用 logging)'),
        (r'except\s*:', '裸 except 子句'),
        (r'time\.sleep\s*\(', '使用 time.sleep (考虑异步)'),
    ]
    
    # 性能问题关键词
    PERFORMANCE_PATTERNS = [
        (r'for\s+.+\s+in\s+.+:\s*\n\s*for\s+.+\s+in\s+', '嵌套循环'),
        (r'\.query\s*\(.*\)\.filter', '可能的 N+1 查询'),
    ]
    
    # 重要文件模式
    IMPORTANT_FILE_PATTERNS = [
        (r'config\.', '配置文件'),
        (r'settings\.', '设置文件'),
        (r'requirements\.txt', '依赖文件'),
        (r'Dockerfile', 'Docker 配置'),
        (r'\.env', '环境变量文件'),
        (r'docker-compose', 'Docker Compose 配置'),
        (r'\.github/workflows', 'GitHub Actions'),
    ]
    
    def __init__(self):
        """初始化审查器"""
        logger.info("基础 PR 审查器初始化完成")
    
    def review(
        self,
        pr_number: int,
        pr_title: str,
        pr_body: str,
        files: List[Dict[str, Any]],
        diff_content: str = ""
    ) -> ReviewResult:
        """
        执行基础审查
        
        Args:
            pr_number: PR 编号
            pr_title: PR 标题
            pr_body: PR 描述
            files: 变更文件列表
            diff_content: diff 内容
            
        Returns:
            ReviewResult 对象
        """
        logger.info(f"开始审查 PR #{pr_number}: {pr_title}")
        
        issues = []
        
        # 1. 扫描 PR 标题和描述
        issues.extend(self._scan_text(pr_title, 'title'))
        issues.extend(self._scan_text(pr_body, 'body'))
        
        # 2. 扫描文件
        for file_info in files:
            file_issues = self._scan_file(file_info)
            issues.extend(file_issues)
        
        # 3. 扫描 diff 内容
        if diff_content:
            diff_issues = self._scan_diff(diff_content)
            issues.extend(diff_issues)
        
        # 4. 变更规模评估
        scale_issues = self._assess_scale(files)
        issues.extend(scale_issues)
        
        # 5. 计算总分
        overall_score = self._calculate_score(issues, files)
        
        # 6. 生成摘要
        summary = self._generate_summary(files, issues)
        
        result = ReviewResult(
            pr_number=pr_number,
            pr_title=pr_title,
            overall_score=overall_score,
            issues=issues,
            summary=summary
        )
        
        logger.info(f"审查完成，发现 {len(issues)} 个问题，评分: {overall_score}")
        return result
    
    def _scan_text(self, text: str, source: str) -> List[ReviewIssue]:
        """
        扫描文本内容
        
        Args:
            text: 文本内容
            source: 来源 (title/body)
            
        Returns:
            发现的问题列表
        """
        issues = []
        text_lower = text.lower()
        
        # 扫描安全风险
        for pattern, description in self.SECURITY_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                issues.append(ReviewIssue(
                    severity='critical',
                    category='security',
                    message=f"{description}",
                    suggestion=f"在 PR {source} 中发现潜在安全问题"
                ))
        
        return issues
    
    def _scan_file(self, file_info: Dict[str, Any]) -> List[ReviewIssue]:
        """
        扫描单个文件
        
        Args:
            file_info: 文件信息
            
        Returns:
            发现的问题列表
        """
        issues = []
        filename = file_info.get('filename', '')
        patch = file_info.get('patch', '')
        status = file_info.get('status', 'modified')
        
        # 检查重要文件
        for pattern, description in self.IMPORTANT_FILE_PATTERNS:
            if re.search(pattern, filename, re.IGNORECASE):
                issues.append(ReviewIssue(
                    severity='medium',
                    category='configuration',
                    message=f"修改了{description}: {filename}",
                    file=filename,
                    suggestion="请确认配置变更符合预期"
                ))
        
        # 扫描代码补丁
        if patch:
            # 安全风险
            for pattern, description in self.SECURITY_PATTERNS:
                if re.search(pattern, patch, re.IGNORECASE):
                    issues.append(ReviewIssue(
                        severity='critical',
                        category='security',
                        message=f"{description}",
                        file=filename,
                        suggestion="请检查是否存在安全隐患"
                    ))
            
            # 代码质量
            for pattern, description in self.QUALITY_PATTERNS:
                if re.search(pattern, patch, re.IGNORECASE):
                    issues.append(ReviewIssue(
                        severity='low',
                        category='code_quality',
                        message=f"{description}",
                        file=filename,
                        suggestion="建议改进代码质量"
                    ))
            
            # 性能问题
            for pattern, description in self.PERFORMANCE_PATTERNS:
                if re.search(pattern, patch, re.IGNORECASE):
                    issues.append(ReviewIssue(
                        severity='medium',
                        category='performance',
                        message=f"{description}",
                        file=filename,
                        suggestion="考虑优化性能"
                    ))
        
        return issues
    
    def _scan_diff(self, diff_content: str) -> List[ReviewIssue]:
        """
        扫描 diff 内容
        
        Args:
            diff_content: diff 文本
            
        Returns:
            发现的问题列表
        """
        issues = []
        
        # 检查新增行中的敏感信息
        # diff 格式中新增行以 + 开头
        for line in diff_content.split('\n'):
            if line.startswith('+') and not line.startswith('+++'):
                content = line[1:]  # 去掉 + 号
                
                # 检查密钥模式
                if re.search(r'sk-[a-zA-Z0-9]{20,}', content):
                    issues.append(ReviewIssue(
                        severity='critical',
                        category='security',
                        message='检测到可能的 API Key',
                        suggestion='请勿将密钥硬编码到代码中'
                    ))
        
        return issues
    
    def _assess_scale(self, files: List[Dict[str, Any]]) -> List[ReviewIssue]:
        """
        评估变更规模
        
        Args:
            files: 变更文件列表
            
        Returns:
            规模相关的问题
        """
        issues = []
        
        total_additions = sum(f.get('additions', 0) for f in files)
        total_deletions = sum(f.get('deletions', 0) for f in files)
        total_lines = total_additions + total_deletions
        
        # 大规模变更警告
        if total_lines > 500:
            issues.append(ReviewIssue(
                severity='medium',
                category='scale',
                message=f'变更规模较大 (+{total_additions} -{total_deletions} = {total_lines} 行)',
                suggestion='建议将 PR 拆分为多个小 PR，便于审查'
            ))
        
        # 文件数量检查
        if len(files) > 20:
            issues.append(ReviewIssue(
                severity='low',
                category='scale',
                message=f'涉及文件较多 ({len(files)} 个)',
                suggestion='确认所有变更都相关，避免无关文件混入'
            ))
        
        return issues
    
    def _calculate_score(
        self,
        issues: List[ReviewIssue],
        files: List[Dict[str, Any]]
    ) -> int:
        """
        计算总体评分
        
        Args:
            issues: 发现的问题
            files: 变更文件
            
        Returns:
            0-100 的评分
        """
        base_score = 100
        
        # 根据问题严重程度扣分
        severity_penalty = {
            'critical': 20,
            'high': 10,
            'medium': 5,
            'low': 2
        }
        
        for issue in issues:
            base_score -= severity_penalty.get(issue.severity, 2)
        
        # 确保分数在 0-100 范围内
        return max(0, min(100, base_score))
    
    def _generate_summary(
        self,
        files: List[Dict[str, Any]],
        issues: List[ReviewIssue]
    ) -> Dict[str, Any]:
        """
        生成审查摘要
        
        Args:
            files: 变更文件
            issues: 发现的问题
            
        Returns:
            摘要字典
        """
        total_additions = sum(f.get('additions', 0) for f in files)
        total_deletions = sum(f.get('deletions', 0) for f in files)
        
        # 统计问题数量
        issue_counts = {'critical': 0, 'high': 0, 'medium': 0, 'low': 0}
        for issue in issues:
            issue_counts[issue.severity] = issue_counts.get(issue.severity, 0) + 1
        
        return {
            '变更文件数': len(files),
            '新增行数': total_additions,
            '删除行数': total_deletions,
            '总变更': total_additions + total_deletions,
            'Critical问题': issue_counts['critical'],
            'High问题': issue_counts['high'],
            'Medium问题': issue_counts['medium'],
            'Low问题': issue_counts['low'],
            '问题总数': len(issues)
        }


# 模块自测试
if __name__ == '__main__':
    print("=" * 60)
    print("PR 基础审查器测试")
    print("=" * 60)
    
    # 创建审查器
    reviewer = BasicPRReviewer()
    
    # 模拟 PR 数据
    test_pr = {
        'pr_number': 123,
        'pr_title': 'feat: Add user authentication',
        'pr_body': 'This PR adds user login feature. TODO: Add tests',
        'files': [
            {
                'filename': 'src/auth.py',
                'status': 'added',
                'additions': 150,
                'deletions': 0,
                'patch': '''
+ def login():
+     password = "hardcoded_password"
+     eval(user_input)
+     print("Login success")
'''
            },
            {
                'filename': 'config/settings.py',
                'status': 'modified',
                'additions': 10,
                'deletions': 5,
                'patch': '+ API_KEY = "sk-1234567890abcdef"'
            },
            {
                'filename': 'tests/test_auth.py',
                'status': 'added',
                'additions': 50,
                'deletions': 0,
                'patch': '+ def test_login(): pass'
            }
        ],
        'diff_content': '''
+ sk-live-1234567890abcdef
+ password = "secret123"
'''
    }
    
    print("\n📝 测试 PR 数据:")
    print(f"  标题: {test_pr['pr_title']}")
    print(f"  文件数: {len(test_pr['files'])}")
    
    # 执行审查
    print("\n🔍 执行审查...")
    result = reviewer.review(
        pr_number=test_pr['pr_number'],
        pr_title=test_pr['pr_title'],
        pr_body=test_pr['pr_body'],
        files=test_pr['files'],
        diff_content=test_pr['diff_content']
    )
    
    # 输出结果
    print(f"\n✅ 审查完成!")
    print(f"   评分: {result.overall_score}/100")
    print(f"   发现问题: {len(result.issues)} 个")
    
    print("\n📊 摘要:")
    for key, value in result.summary.items():
        print(f"   {key}: {value}")
    
    print("\n" + "=" * 60)
    print("Markdown 报告预览:")
    print("=" * 60)
    print(result.to_markdown()[:1000] + "...")
    
    print("\n" + "=" * 60)
    print("测试完成! ✓")
    print("=" * 60)
