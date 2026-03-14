"""
PR AI分析引擎 - Phase 2

功能：
- 接入 GLM-5 / Claude API 进行深度代码分析
- 安全漏洞检测
- 代码质量评估
- 性能问题识别
- 架构影响分析

依赖：
    pip install openai  # 用于 GLM-5
    或
    pip install anthropic  # 用于 Claude
"""

import json
import logging
import os
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class AIAnalysisResult:
    """AI分析结果"""
    overall_score: int
    security_score: int
    quality_score: int
    performance_score: int
    maintainability_score: int
    issues: List[Dict[str, Any]]
    summary: str
    suggestions: List[str]
    generated_at: datetime = field(default_factory=datetime.now)


class PRAnalyzerAI:
    """
    PR AI分析器
    
    使用Claude API进行深度代码分析：
    - 安全漏洞扫描
    - 代码质量评估
    - 性能问题识别
    - 架构合理性分析
    """
    
    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None):
        """
        初始化AI分析器
        
        支持两种模式:
        1. GLM-5 (OpenAI兼容): 使用 OPENAI_API_KEY + OPENAI_BASE_URL
        2. Claude: 使用 ANTHROPIC_API_KEY
        
        Args:
            api_key: API Key，优先从环境变量读取
            base_url: API Base URL (GLM-5需要)
        """
        self.client = None
        self.provider = None
        
        # 优先尝试 GLM-5 (OpenAI兼容模式)
        glm_key = api_key or os.environ.get('OPENAI_API_KEY')
        glm_base = base_url or os.environ.get('OPENAI_BASE_URL')
        
        if glm_key and glm_base:
            try:
                import openai
                # 兼容新旧版本 openai
                if hasattr(openai, 'OpenAI'):
                    # 新版 (>=1.0)
                    self.client = openai.OpenAI(
                        api_key=glm_key,
                        base_url=glm_base
                    )
                else:
                    # 旧版 (<1.0)
                    openai.api_key = glm_key
                    openai.api_base = glm_base
                    self.client = openai
                
                self.provider = "glm-5"
                logger.info("GLM-5 client initialized")
                return
            except ImportError:
                logger.warning("openai package not installed, run: pip install openai")
            except Exception as e:
                logger.error(f"GLM-5 init failed: {e}")
        
        # 回退到 Claude
        claude_key = os.environ.get('ANTHROPIC_API_KEY')
        if claude_key:
            try:
                import anthropic
                self.client = anthropic.Anthropic(api_key=claude_key)
                self.provider = "claude"
                logger.info("Claude client initialized")
                return
            except ImportError:
                logger.warning("anthropic package not installed, run: pip install anthropic")
        
        logger.warning("No AI API configured, analysis will be simulated")
    
    def analyze_pr(
        self,
        pr_title: str,
        pr_body: str,
        changed_files: List[Dict[str, Any]],
        diff_content: str
    ) -> AIAnalysisResult:
        """
        分析PR
        
        Args:
            pr_title: PR标题
            pr_body: PR描述
            changed_files: 变更文件列表
            diff_content: diff内容
            
        Returns:
            AIAnalysisResult对象
        """
        logger.info(f"Analyzing PR: {pr_title}")
        
        if self.client and self.provider == "glm-5":
            return self._analyze_with_glm5(pr_title, pr_body, changed_files, diff_content)
        elif self.client and self.provider == "claude":
            return self._analyze_with_claude(pr_title, pr_body, changed_files, diff_content)
        else:
            return self._simulate_analysis(pr_title, pr_body, changed_files, diff_content)
    
    def _analyze_with_glm5(
        self,
        pr_title: str,
        pr_body: str,
        changed_files: List[Dict[str, Any]],
        diff_content: str
    ) -> AIAnalysisResult:
        """使用GLM-5 API进行分析"""
        
        prompt = self._build_analysis_prompt(pr_title, pr_body, changed_files, diff_content)
        
        try:
            # 检查 openai 版本
            import openai
            if hasattr(openai, 'OpenAI'):
                # 新版 API (>=1.0)
                response = self.client.chat.completions.create(
                    model="glm-5",
                    messages=[
                        {"role": "system", "content": "You are a senior code reviewer specializing in security, code quality, and performance analysis."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.1,
                    max_tokens=4000
                )
                result_text = response.choices[0].message.content
            else:
                # 旧版 API (<1.0)
                response = openai.ChatCompletion.create(
                    model="glm-5",
                    messages=[
                        {"role": "system", "content": "You are a senior code reviewer specializing in security, code quality, and performance analysis."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.1,
                    max_tokens=4000
                )
                result_text = response['choices'][0]['message']['content']
            
            return self._parse_ai_response(result_text)
            
        except Exception as e:
            logger.error(f"GLM-5 API error: {e}")
            return self._simulate_analysis(pr_title, pr_body, changed_files, diff_content)
    
    def _analyze_with_claude(
        self,
        pr_title: str,
        pr_body: str,
        changed_files: List[Dict[str, Any]],
        diff_content: str
    ) -> AIAnalysisResult:
        """使用Claude API进行分析"""
        
        # 构建prompt
        prompt = self._build_analysis_prompt(pr_title, pr_body, changed_files, diff_content)
        
        try:
            response = self.client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=4000,
                temperature=0.1,
                system="You are a senior code reviewer specializing in security, code quality, and performance analysis.",
                messages=[{
                    "role": "user",
                    "content": prompt
                }]
            )
            
            # 解析响应
            result_text = response.content[0].text
            return self._parse_ai_response(result_text)
            
        except Exception as e:
            logger.error(f"Claude API error: {e}")
            return self._simulate_analysis(pr_title, pr_body, changed_files, diff_content)
    
    def _build_analysis_prompt(
        self,
        pr_title: str,
        pr_body: str,
        changed_files: List[Dict[str, Any]],
        diff_content: str
    ) -> str:
        """构建分析prompt"""
        
        files_info = "\n".join([
            f"- {f['filename']} ({f.get('status', 'modified')}, +{f.get('additions', 0)} -{f.get('deletions', 0)})"
            for f in changed_files[:10]  # 限制文件数量
        ])
        
        # 限制diff长度
        diff_truncated = diff_content[:5000] if len(diff_content) > 5000 else diff_content
        
        prompt = f"""Please analyze this Pull Request as a senior code reviewer.

PR Title: {pr_title}
PR Description: {pr_body}

Changed Files:
{files_info}

Diff Content:
```diff
{diff_truncated}
```

Please provide a comprehensive analysis in the following JSON format:
{{
    "overall_score": 0-100,
    "security_score": 0-100,
    "quality_score": 0-100,
    "performance_score": 0-100,
    "maintainability_score": 0-100,
    "issues": [
        {{
            "severity": "critical|high|medium|low",
            "category": "security|quality|performance|maintainability",
            "file": "filename",
            "line": line_number,
            "message": "issue description",
            "suggestion": "how to fix"
        }}
    ],
    "summary": "brief overall assessment",
    "suggestions": ["improvement suggestion 1", "improvement suggestion 2"]
}}

Focus on:
1. Security vulnerabilities (SQL injection, XSS, hardcoded secrets, etc.)
2. Code quality (clean code principles, error handling, logging)
3. Performance issues (inefficient algorithms, database queries, memory leaks)
4. Maintainability (readability, documentation, test coverage)"""
        
        return prompt
    
    def _parse_ai_response(self, response_text: str) -> AIAnalysisResult:
        """解析Claude响应"""
        
        try:
            # 提取JSON
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
            else:
                data = json.loads(response_text)
            
            return AIAnalysisResult(
                overall_score=data.get('overall_score', 70),
                security_score=data.get('security_score', 70),
                quality_score=data.get('quality_score', 70),
                performance_score=data.get('performance_score', 70),
                maintainability_score=data.get('maintainability_score', 70),
                issues=data.get('issues', []),
                summary=data.get('summary', 'No summary provided'),
                suggestions=data.get('suggestions', [])
            )
            
        except Exception as e:
            logger.error(f"Failed to parse Claude response: {e}")
            return self._fallback_result()
    
    def _simulate_analysis(
        self,
        pr_title: str,
        pr_body: str,
        changed_files: List[Dict[str, Any]],
        diff_content: str
    ) -> AIAnalysisResult:
        """模拟分析（当API不可用时）"""
        
        logger.info("Using simulated analysis (Claude API not available)")
        
        # 基础规则检查
        issues = []
        
        # 检查安全风险
        if 'password' in diff_content.lower() or 'secret' in diff_content.lower():
            issues.append({
                "severity": "high",
                "category": "security",
                "file": "unknown",
                "line": 0,
                "message": "Potential hardcoded credentials detected",
                "suggestion": "Use environment variables or secure secret management"
            })
        
        if 'eval(' in diff_content or 'exec(' in diff_content:
            issues.append({
                "severity": "critical",
                "category": "security",
                "file": "unknown",
                "line": 0,
                "message": "Dangerous eval/exec usage detected",
                "suggestion": "Avoid eval/exec, use safer alternatives"
            })
        
        # 计算分数
        score = max(60, 100 - len(issues) * 10)
        
        return AIAnalysisResult(
            overall_score=score,
            security_score=score,
            quality_score=score + 5,
            performance_score=score + 10,
            maintainability_score=score + 5,
            issues=issues,
            summary=f"Simulated analysis found {len(issues)} issues. Configure ANTHROPIC_API_KEY for real AI analysis.",
            suggestions=["Configure Claude API for deeper analysis", "Add unit tests for changed code"]
        )
    
    def _fallback_result(self) -> AIAnalysisResult:
        """返回默认结果"""
        return AIAnalysisResult(
            overall_score=70,
            security_score=70,
            quality_score=70,
            performance_score=70,
            maintainability_score=70,
            issues=[],
            summary="Analysis failed, using fallback",
            suggestions=[]
        )
    
    def merge_with_basic_review(
        self,
        ai_result: AIAnalysisResult,
        basic_issues: List[Any]
    ) -> Dict[str, Any]:
        """
        合并AI分析和基础审查结果
        
        Args:
            ai_result: AI分析结果
            basic_issues: 基础审查发现的问题
            
        Returns:
            合并后的结果
        """
        # 转换基础审查问题格式
        basic_converted = [
            {
                "severity": issue.severity,
                "category": issue.category,
                "file": issue.file or "unknown",
                "line": issue.line or 0,
                "message": issue.message,
                "suggestion": issue.suggestion or "Review and fix"
            }
            for issue in basic_issues
        ]
        
        # 合并问题列表（去重）
        all_issues = ai_result.issues + basic_converted
        
        # 按严重程度排序
        severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        all_issues.sort(key=lambda x: severity_order.get(x["severity"], 4))
        
        # 重新计算综合分数
        base_score = 100
        for issue in all_issues:
            penalty = {"critical": 15, "high": 10, "medium": 5, "low": 2}.get(issue["severity"], 2)
            base_score -= penalty
        
        final_score = max(0, min(100, base_score))
        
        return {
            "overall_score": final_score,
            "ai_scores": {
                "security": ai_result.security_score,
                "quality": ai_result.quality_score,
                "performance": ai_result.performance_score,
                "maintainability": ai_result.maintainability_score
            },
            "issues": all_issues,
            "ai_summary": ai_result.summary,
            "ai_suggestions": ai_result.suggestions,
            "analysis_method": "AI + Rule-based"
        }


# 模块自测试
if __name__ == '__main__':
    print('=' * 60)
    print('PR AI Analyzer Test')
    print('=' * 60)
    
    # 创建分析器
    analyzer = PRAnalyzerAI()
    
    # 测试数据
    test_files = [
        {'filename': 'src/auth.py', 'status': 'added', 'additions': 50, 'deletions': 0},
        {'filename': 'config/settings.py', 'status': 'modified', 'additions': 10, 'deletions': 2}
    ]
    
    diff = '''
+ def login():
+     password = "hardcoded"
+     eval(user_input)
+     API_KEY = "sk-test"
'''
    
    # 执行分析
    result = analyzer.analyze_pr(
        pr_title='Test PR',
        pr_body='Test description',
        changed_files=test_files,
        diff_content=diff
    )
    
    print(f'Overall Score: {result.overall_score}/100')
    print(f'Security: {result.security_score}')
    print(f'Quality: {result.quality_score}')
    print(f'Performance: {result.performance_score}')
    print(f'Maintainability: {result.maintainability_score}')
    print(f'Issues: {len(result.issues)}')
    print(f'Summary: {result.summary[:100]}...')
    
    print('=' * 60)
    print('Test completed')
    print('=' * 60)
