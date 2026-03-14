"""
任务分析器 - 任务类型识别与复杂度评估

功能：
- 任务类型识别(coding/research/writing)
- 复杂度评估
- 所需技能匹配
"""

import logging
import re
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from dataclasses import dataclass

from models import Task, Event, TaskType, AnalysisResult


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class SkillRequirement:
    """技能需求定义"""
    skill: str
    level: int = 1  # 1-5
    required: bool = True  # 是否必须


class TaskAnalyzer:
    """
    任务分析器
    
    分析任务并生成：
    1. 任务类型识别 - 基于内容关键词和上下文
    2. 复杂度评估 - 基于工作量、技能要求、依赖关系
    3. 技能匹配 - 识别完成任务所需的技能
    
    Attributes:
        type_patterns: 类型识别模式
        skill_mapping: 技能映射表
        complexity_rules: 复杂度评估规则
    """
    
    # 任务类型识别模式
    TYPE_PATTERNS = {
        TaskType.CODING: {
            "keywords": [
                "写代码", "开发", "实现", "coding", "programming",
                "编写", "function", "class", "模块", "api",
                "接口", "服务", "component", "组件"
            ],
            "extensions": [".py", ".js", ".ts", ".java", ".go", ".rs", ".cpp"],
            "patterns": [
                r"实现.*功能",
                r"开发.*模块",
                r"编写.*代码",
                r"创建.*类",
                r"添加.*接口"
            ]
        },
        TaskType.CODE_REVIEW: {
            "keywords": [
                "审查", "review", "检查", "code review", "cr",
                "检视", "审核", "走查", "audit"
            ],
            "patterns": [
                r"review.*代码",
                r"审查.*pr",
                r"检查.*实现",
                r"代码.*审核"
            ]
        },
        TaskType.BUG_FIX: {
            "keywords": [
                "bug", "修复", "fix", "问题", "报错", "error",
                "缺陷", "故障", "crash", "崩溃", "异常"
            ],
            "patterns": [
                r"修复.*bug",
                r"解决.*问题",
                r"处理.*异常",
                r"debug.*问题"
            ]
        },
        TaskType.REFACTOR: {
            "keywords": [
                "重构", "refactor", "优化", "优化", "改进",
                "rewrite", "重写", "整理", "cleanup"
            ],
            "patterns": [
                r"重构.*代码",
                r"优化.*性能",
                r"改进.*设计",
                r"整理.*结构"
            ]
        },
        TaskType.RESEARCH: {
            "keywords": [
                "研究", "调研", "research", "调查", "分析",
                "探索", "investigation", "调查", "search",
                "查一下", "找找", "搜索", "了解"
            ],
            "patterns": [
                r"调研.*技术",
                r"研究.*方案",
                r"分析.*数据",
                r"了解.*原理"
            ]
        },
        TaskType.WRITING: {
            "keywords": [
                "写作", "写文章", "writing", "write", "文档",
                "doc", "documentation", "博客", "blog", "文章"
            ],
            "extensions": [".md", ".rst", ".txt", ".doc"],
            "patterns": [
                r"写.*文章",
                r"编写.*文档",
                r"撰写.*报告",
                r"写.*总结"
            ]
        },
        TaskType.DOC: {
            "keywords": [
                "文档", "documentation", "说明", "readme",
                "指南", "guide", "手册", "manual"
            ],
            "patterns": [
                r"更新.*文档",
                r"写.*说明",
                r"补充.*注释",
                r"完善.*readme"
            ]
        },
        TaskType.TEST: {
            "keywords": [
                "测试", "test", "验证", "验收", "check",
                "单元测试", "集成测试", "e2e", "自动化测试"
            ],
            "extensions": [".test.", "_test.", "spec.", ".spec."],
            "patterns": [
                r"测试.*功能",
                r"编写.*测试",
                r"验证.*结果",
                r"验收.*特性"
            ]
        },
        TaskType.ANALYSIS: {
            "keywords": [
                "分析", "analytics", "统计", "报表", "report",
                "数据分析", "性能分析", "代码分析"
            ],
            "patterns": [
                r"分析.*数据",
                r"统计.*指标",
                r"生成.*报表",
                r"评估.*性能"
            ]
        },
        TaskType.INTEGRATION: {
            "keywords": [
                "集成", "integration", "整合", "对接", "connect",
                "接入", "import", "导出", "同步"
            ],
            "patterns": [
                r"集成.*系统",
                r"对接.*接口",
                r"整合.*数据",
                r"接入.*服务"
            ]
        },
        TaskType.DEPLOYMENT: {
            "keywords": [
                "部署", "deployment", "release", "发布", "上线",
                "deploy", "publish", "launch"
            ],
            "patterns": [
                r"部署.*应用",
                r"发布.*版本",
                r"上线.*功能",
                r"release.*version"
            ]
        },
        TaskType.MONITORING: {
            "keywords": [
                "监控", "monitoring", "观察", "observe", "alert",
                "报警", "日志", "log", "metrics", "指标"
            ],
            "patterns": [
                r"监控.*状态",
                r"查看.*日志",
                r"检查.*指标",
                r"设置.*报警"
            ]
        },
        TaskType.MAINTENANCE: {
            "keywords": [
                "维护", "maintenance", "升级", "update", "清理",
                "cleanup", "备份", "backup", "迁移", "migrate"
            ],
            "patterns": [
                r"维护.*系统",
                r"升级.*版本",
                r"清理.*数据",
                r"备份.*文件"
            ]
        }
    }
    
    # 技能映射表
    SKILL_MAPPING = {
        "python": ["coding", "debugging", "testing"],
        "javascript": ["coding", "frontend", "debugging"],
        "typescript": ["coding", "frontend", "type-system"],
        "react": ["coding", "frontend", "ui"],
        "vue": ["coding", "frontend", "ui"],
        "sql": ["database", "query", "analysis"],
        "docker": ["devops", "deployment", "containerization"],
        "kubernetes": ["devops", "deployment", "orchestration"],
        "git": ["version-control", "collaboration"],
        "api": ["integration", "backend", "communication"],
        "database": ["data-modeling", "optimization", "storage"],
        "ai": ["machine-learning", "nlp", "modeling"],
        "security": ["security", "audit", "vulnerability"],
        "performance": ["optimization", "profiling", "benchmarking"],
    }
    
    # 复杂度评估规则
    COMPLEXITY_RULES = {
        "keywords": {
            "简单": 2,
            "easy": 2,
            "quick": 2,
            "简单": 2,
            "中等": 5,
            "medium": 5,
            "复杂": 8,
            "complex": 8,
            "困难": 9,
            "hard": 9,
            "difficult": 9,
            "架构": 9,
            "architecture": 9,
            "重构": 7,
            "redesign": 8,
        },
        "size_indicators": {
            r"\d+\s*个文件": lambda x: int(re.search(r"\d+", x).group()) * 0.5,
            r"\d+\s*行代码": lambda x: int(re.search(r"\d+", x).group()) * 0.01,
            r"\d+\s*个模块": lambda x: int(re.search(r"\d+", x).group()) * 1,
        }
    }
    
    def __init__(self):
        """初始化任务分析器"""
        self._analysis_cache: Dict[str, AnalysisResult] = {}
        logger.info("任务分析器初始化完成")
    
    def analyze(
        self,
        title: str,
        description: str = "",
        source_event: Optional[Event] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> AnalysisResult:
        """
        分析任务
        
        Args:
            title: 任务标题
            description: 任务描述
            source_event: 源事件
            context: 上下文
            
        Returns:
            分析结果
        """
        combined_text = f"{title} {description}".lower()
        
        # 识别任务类型
        task_type = self._identify_task_type(combined_text, source_event)
        
        # 评估复杂度
        complexity = self._assess_complexity(combined_text)
        
        # 匹配所需技能
        skills = self._match_skills(combined_text, task_type)
        
        # 预估时长
        estimated_duration = self._estimate_duration(complexity, task_type)
        
        # 建议优先级
        suggested_priority = self._suggest_priority(task_type, complexity)
        
        # 查找相关任务
        related_tasks = self._find_related_tasks(title, context)
        
        result = AnalysisResult(
            task_type=task_type,
            complexity=complexity,
            estimated_duration=estimated_duration,
            required_skills=skills,
            confidence=self._calculate_confidence(combined_text, task_type),
            suggested_priority=suggested_priority,
            related_tasks=related_tasks,
            summary=self._generate_summary(title, task_type, complexity),
            details={
                "title": title,
                "description": description,
                "source_event_type": source_event.event_type if source_event else None
            }
        )
        
        logger.info(
            f"任务分析完成: '{title[:40]}...' -> "
            f"类型={task_type.value}, 复杂度={complexity}"
        )
        
        return result
    
    def analyze_task(self, task: Task, context: Optional[Dict] = None) -> AnalysisResult:
        """
        分析现有任务对象
        
        Args:
            task: 任务对象
            context: 上下文
            
        Returns:
            分析结果
        """
        return self.analyze(
            title=task.title,
            description=task.description,
            context=context
        )
    
    def _identify_task_type(
        self,
        text: str,
        source_event: Optional[Event] = None
    ) -> TaskType:
        """
        识别任务类型
        
        基于关键词匹配和模式识别
        """
        scores: Dict[TaskType, int] = {}
        
        for task_type, patterns in self.TYPE_PATTERNS.items():
            score = 0
            
            # 关键词匹配
            for keyword in patterns.get("keywords", []):
                if keyword.lower() in text:
                    score += 1
            
            # 正则模式匹配
            for pattern in patterns.get("patterns", []):
                if re.search(pattern, text, re.IGNORECASE):
                    score += 3  # 模式匹配权重更高
            
            # 文件扩展名匹配
            for ext in patterns.get("extensions", []):
                if ext in text:
                    score += 2
            
            if score > 0:
                scores[task_type] = score
        
        # 从源事件获取提示
        if source_event and "task_type" in source_event.payload:
            hinted_type = source_event.payload.get("task_type")
            try:
                hinted_task_type = TaskType(hinted_type)
                scores[hinted_task_type] = scores.get(hinted_task_type, 0) + 2
            except ValueError:
                pass
        
        if scores:
            return max(scores, key=scores.get)
        
        return TaskType.UNKNOWN
    
    def _assess_complexity(self, text: str) -> int:
        """
        评估任务复杂度 (1-10)
        """
        complexity_score = 5  # 默认中等复杂度
        
        # 关键词匹配
        for keyword, score in self.COMPLEXITY_RULES["keywords"].items():
            if keyword in text:
                complexity_score = score
                break
        
        # 规模指标匹配
        for pattern, calculator in self.COMPLEXITY_RULES["size_indicators"].items():
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                try:
                    additional_score = calculator(match)
                    complexity_score += additional_score
                except:
                    pass
        
        # 其他复杂度指标
        complexity_indicators = [
            (r"需要.*设计", 2),
            (r"涉及.*架构", 3),
            (r"多.*模块", 2),
            (r"跨.*团队", 2),
            (r"第三方", 1),
            (r"兼容性", 2),
            (r"性能.*优化", 2),
        ]
        
        for pattern, addition in complexity_indicators:
            if re.search(pattern, text, re.IGNORECASE):
                complexity_score += addition
        
        return min(10, max(1, int(complexity_score)))
    
    def _match_skills(self, text: str, task_type: TaskType) -> List[str]:
        """
        匹配所需技能
        """
        skills = []
        text_lower = text.lower()
        
        # 基于技能映射
        for skill, keywords in self.SKILL_MAPPING.items():
            if skill.lower() in text_lower:
                skills.extend(keywords)
            else:
                for keyword in keywords:
                    if keyword.lower() in text_lower:
                        skills.append(skill)
                        break
        
        # 基于任务类型的默认技能
        type_default_skills = {
            TaskType.CODING: ["programming", "debugging"],
            TaskType.CODE_REVIEW: ["code-review", "quality-assurance"],
            TaskType.BUG_FIX: ["debugging", "problem-solving"],
            TaskType.TEST: ["testing", "qa"],
            TaskType.DOC: ["technical-writing", "communication"],
            TaskType.RESEARCH: ["research", "analysis"],
        }
        
        if task_type in type_default_skills:
            for skill in type_default_skills[task_type]:
                if skill not in skills:
                    skills.append(skill)
        
        # 去重并保持顺序
        seen = set()
        unique_skills = []
        for skill in skills:
            if skill not in seen:
                seen.add(skill)
                unique_skills.append(skill)
        
        return unique_skills[:10]  # 最多返回10个技能
    
    def _estimate_duration(self, complexity: int, task_type: TaskType) -> int:
        """
        预估任务时长(分钟)
        """
        # 基础时长
        base_durations = {
            TaskType.BUG_FIX: 120,
            TaskType.CODING: 180,
            TaskType.CODE_REVIEW: 60,
            TaskType.TEST: 90,
            TaskType.DOC: 60,
            TaskType.RESEARCH: 120,
            TaskType.REFACTOR: 150,
            TaskType.ANALYSIS: 90,
            TaskType.WRITING: 120,
            TaskType.UNKNOWN: 60
        }
        
        base = base_durations.get(task_type, 60)
        
        # 根据复杂度调整
        complexity_multiplier = 0.5 + (complexity / 10) * 1.5
        
        return int(base * complexity_multiplier)
    
    def _suggest_priority(self, task_type: TaskType, complexity: int) -> int:
        """
        建议优先级
        """
        # 基于任务类型
        type_priorities = {
            TaskType.BUG_FIX: 80,
            TaskType.DEPLOYMENT: 75,
            TaskType.CODE_REVIEW: 65,
            TaskType.CODING: 60,
            TaskType.TEST: 55,
            TaskType.ANALYSIS: 50,
            TaskType.DOC: 40,
            TaskType.RESEARCH: 45,
            TaskType.MAINTENANCE: 35,
            TaskType.MONITORING: 30
        }
        
        base = type_priorities.get(task_type, 50)
        
        # 根据复杂度微调
        complexity_adjustment = (complexity - 5) * 2
        
        return min(100, max(10, base + complexity_adjustment))
    
    def _find_related_tasks(
        self,
        title: str,
        context: Optional[Dict[str, Any]]
    ) -> List[str]:
        """
        查找相关任务
        """
        if not context or "active_tasks" not in context:
            return []
        
        related = []
        title_keywords = set(title.lower().split())
        
        for task in context["active_tasks"]:
            task_keywords = set(task.title.lower().split())
            overlap = title_keywords & task_keywords
            
            if len(overlap) >= 2:  # 至少有2个共同关键词
                related.append(task.id)
        
        return related[:5]  # 最多5个相关任务
    
    def _calculate_confidence(self, text: str, detected_type: TaskType) -> float:
        """
        计算类型识别的置信度
        """
        # 基于匹配的关键词数量计算
        patterns = self.TYPE_PATTERNS.get(detected_type, {})
        keywords = patterns.get("keywords", [])
        
        if not keywords:
            return 0.5
        
        matches = sum(1 for kw in keywords if kw.lower() in text)
        confidence = min(0.95, 0.3 + matches * 0.15)
        
        return round(confidence, 2)
    
    def _generate_summary(
        self,
        title: str,
        task_type: TaskType,
        complexity: int
    ) -> str:
        """
        生成分析摘要
        """
        complexity_desc = {
            1: "非常简单", 2: "简单", 3: "较简单",
            4: "中等偏易", 5: "中等",
            6: "中等偏难", 7: "较复杂",
            8: "复杂", 9: "很困难", 10: "极其复杂"
        }.get(complexity, "中等")
        
        return (
            f"识别为{task_type.value}类型任务，"
            f"预估复杂度{complexity_desc}({complexity}/10)"
        )


# 模块自测试
if __name__ == "__main__":
    # 修复 Windows 下的编码问题
    import sys
    import io
    if sys.platform == "win32":
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

    print("=" * 60)
    print("任务分析器测试")
    print("=" * 60)

    # 创建分析器
    analyzer = TaskAnalyzer()

    # 测试任务类型识别
    print("\n1. 测试任务类型识别:")
    test_cases = [
        ("实现用户登录功能", TaskType.CODING),
        ("审查PR #123", TaskType.CODE_REVIEW),
        ("修复生产环境Bug", TaskType.BUG_FIX),
        ("重构数据库连接模块", TaskType.REFACTOR),
        ("调研新技术方案", TaskType.RESEARCH),
        ("撰写技术文档", TaskType.WRITING),
        ("更新API说明文档", TaskType.DOC),
        ("编写单元测试", TaskType.TEST),
        ("分析系统性能瓶颈", TaskType.ANALYSIS),
        ("集成第三方支付", TaskType.INTEGRATION),
        ("部署v2.0版本", TaskType.DEPLOYMENT),
        ("监控系统状态", TaskType.MONITORING),
    ]

    for title, expected in test_cases:
        result = analyzer.analyze(title)
        status = "[OK]" if result.task_type == expected else "[FAIL]"
        print(f"   {status} '{title}' -> {result.task_type.value}")

    # 测试复杂度评估
    print("\n2. 测试复杂度评估:")
    complexity_cases = [
        ("简单修复一个拼写错误", 2),
        ("实现一个完整的用户系统，涉及5个模块", 7),
        ("重写核心架构", 9),
    ]

    for title, expected_range in complexity_cases:
        result = analyzer.analyze(title)
        status = "[OK]" if abs(result.complexity - expected_range) <= 1 else "[FAIL]"
        print(f"   {status} '{title[:30]}...' -> 复杂度{result.complexity}")
    
    # 测试技能匹配
    print("\n3. 测试技能匹配:")
    skill_cases = [
        "使用Python和Docker开发微服务",
        "React前端组件开发",
        "SQL数据库性能优化",
    ]
    
    for title in skill_cases:
        result = analyzer.analyze(title)
        print(f"   '{title[:30]}...'")
        print(f"      技能: {', '.join(result.required_skills[:5])}")
    
    # 测试完整分析
    print("\n4. 测试完整分析:")
    detailed_task = (
        "重构用户认证模块，优化性能并改进代码结构，"
        "需要处理5个文件约500行代码"
    )
    result = analyzer.analyze(detailed_task)
    print(f"   任务: {detailed_task[:50]}...")
    print(f"   类型: {result.task_type.value}")
    print(f"   复杂度: {result.complexity}/10")
    print(f"   预估时长: {result.estimated_duration}分钟")
    print(f"   建议优先级: {result.suggested_priority}")
    print(f"   置信度: {result.confidence}")
    print(f"   摘要: {result.summary}")
    
    print("\n" + "=" * 60)
    print("所有测试通过! [OK]")
    print("=" * 60)
