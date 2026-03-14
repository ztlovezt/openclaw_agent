"""
Task Context Package v2.0 - 任务上下文包标准
标准化Agent间任务传递格式

借鉴点三：任务上下文包标准v2.0
"""

import json
import yaml
import uuid
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field, asdict
from pathlib import Path


class TaskType(Enum):
    """任务类型枚举"""
    CODE_REVIEW = "code_review"
    BUG_FIX = "bug_fix"
    FEATURE_DEV = "feature_dev"
    RESEARCH = "research"
    DOC_WRITE = "doc_write"
    TEST_WRITE = "test_write"
    REFACTOR = "refactor"
    INTEGRATION = "integration"
    OPTIMIZATION = "optimization"
    EMERGENCY = "emergency"
    ANALYSIS = "analysis"
    DEPLOYMENT = "deployment"
    MONITORING = "monitoring"


class PriorityLevel(Enum):
    """优先级枚举"""
    P0 = "P0"  # 立即处理
    P1 = "P1"  # 今天处理
    P2 = "P2"  # 本周处理
    P3 = "P3"  # 排期处理
    P4 = "P4"  # 低优先级


class TaskSource(Enum):
    """任务来源枚举"""
    USER_DIRECT = "user_direct"      # 用户直接指派
    EVENT_TRIGGER = "event_trigger"  # 事件触发
    SCHEDULED = "scheduled"          # 定时任务
    SYSTEM_AUTO = "system_auto"      # 系统自动生成
    AGENT_DELEGATION = "agent_delegation"  # Agent委派


@dataclass
class TaskContent:
    """任务内容"""
    title: str = ""
    description: str = ""
    requirements: List[str] = field(default_factory=list)
    acceptance_criteria: List[str] = field(default_factory=list)
    expected_output: str = ""
    constraints: List[str] = field(default_factory=list)


@dataclass
class ContextInfo:
    """上下文信息"""
    source_agent: str = ""
    target_agent: str = ""
    parent_task_id: str = ""
    related_tasks: List[str] = field(default_factory=list)
    conversation_context: str = ""  # 对话上下文摘要
    previous_attempts: List[dict] = field(default_factory=list)


@dataclass
class ResourceInfo:
    """资源信息"""
    input_files: List[str] = field(default_factory=list)
    output_files: List[str] = field(default_factory=list)
    references: List[str] = field(default_factory=list)
    tools_allowed: List[str] = field(default_factory=list)
    external_apis: List[str] = field(default_factory=list)


@dataclass
class TaskMetadata:
    """任务元数据"""
    estimated_time: int = 0  # 预估时间(分钟)
    actual_time: int = 0     # 实际耗时
    complexity: str = "medium"  # low/medium/high
    tags: List[str] = field(default_factory=list)
    notes: str = ""
    created_by: str = ""
    assigned_at: datetime = None
    completed_at: datetime = None


@dataclass
class TaskContextPackage:
    """
    任务上下文包 v2.0
    
    标准化的任务传递格式，支持序列化为JSON/YAML/Markdown
    """
    # 基础标识
    task_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    version: str = "2.0"
    created_at: datetime = field(default_factory=datetime.now)
    
    # 任务定义
    task_type: TaskType = TaskType.FEATURE_DEV
    priority: PriorityLevel = PriorityLevel.P2
    source: TaskSource = TaskSource.USER_DIRECT
    
    # 内容
    content: TaskContent = field(default_factory=TaskContent)
    
    # 上下文
    context: ContextInfo = field(default_factory=ContextInfo)
    
    # 资源
    resources: ResourceInfo = field(default_factory=ResourceInfo)
    
    # 元数据
    metadata: TaskMetadata = field(default_factory=TaskMetadata)
    
    # 状态
    status: str = "pending"  # pending/assigned/in_progress/completed/failed
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "task_id": self.task_id,
            "version": self.version,
            "created_at": self.created_at.isoformat(),
            "task_type": self.task_type.value,
            "priority": self.priority.value,
            "source": self.source.value,
            "status": self.status,
            "content": asdict(self.content),
            "context": asdict(self.context),
            "resources": asdict(self.resources),
            "metadata": {
                **asdict(self.metadata),
                "assigned_at": self.metadata.assigned_at.isoformat() if self.metadata.assigned_at else None,
                "completed_at": self.metadata.completed_at.isoformat() if self.metadata.completed_at else None
            }
        }
    
    def to_json(self, indent: int = 2) -> str:
        """序列化为JSON"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)
    
    def to_yaml(self) -> str:
        """序列化为YAML"""
        return yaml.dump(self.to_dict(), allow_unicode=True, sort_keys=False)
    
    def to_markdown(self) -> str:
        """序列化为Markdown (人类可读)"""
        lines = [
            f"# Task: {self.content.title}",
            "",
            f"**任务ID**: `{self.task_id}`",
            f"**类型**: {self.task_type.value}",
            f"**优先级**: {self.priority.value}",
            f"**状态**: {self.status}",
            f"**创建时间**: {self.created_at.strftime('%Y-%m-%d %H:%M')}",
            "",
            "## 任务描述",
            "",
            self.content.description,
            "",
        ]
        
        if self.content.requirements:
            lines.extend([
                "## 具体要求",
                ""
            ])
            for i, req in enumerate(self.content.requirements, 1):
                lines.append(f"{i}. {req}")
            lines.append("")
        
        if self.content.acceptance_criteria:
            lines.extend([
                "## 验收标准",
                ""
            ])
            for i, criteria in enumerate(self.content.acceptance_criteria, 1):
                lines.append(f"- [ ] {criteria}")
            lines.append("")
        
        if self.resources.input_files or self.resources.output_files:
            lines.extend([
                "## 文件资源",
                ""
            ])
            if self.resources.input_files:
                lines.append("**输入文件**:")
                for f in self.resources.input_files:
                    lines.append(f"- `{f}`")
                lines.append("")
            if self.resources.output_files:
                lines.append("**预期输出**:")
                for f in self.resources.output_files:
                    lines.append(f"- `{f}`")
                lines.append("")
        
        if self.resources.references:
            lines.extend([
                "## 参考资料",
                ""
            ])
            for ref in self.resources.references:
                lines.append(f"- {ref}")
            lines.append("")
        
        if self.metadata.tags:
            lines.extend([
                "## 标签",
                "",
                " ".join([f"`{tag}`" for tag in self.metadata.tags]),
                ""
            ])
        
        if self.metadata.notes:
            lines.extend([
                "## 备注",
                "",
                self.metadata.notes,
                ""
            ])
        
        lines.extend([
            "---",
            "",
            f"_创建者_: {self.metadata.created_by or 'Unknown'}  ",
            f"_来源Agent_: {self.context.source_agent or 'N/A'}  ",
            f"_目标Agent_: {self.context.target_agent or 'N/A'}  ",
            ""
        ])
        
        return "\n".join(lines)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TaskContextPackage':
        """从字典创建"""
        package = cls(
            task_id=data.get("task_id", str(uuid.uuid4())),
            version=data.get("version", "2.0"),
            created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.now(),
            task_type=TaskType(data.get("task_type", "feature_dev")),
            priority=PriorityLevel(data.get("priority", "P2")),
            source=TaskSource(data.get("source", "user_direct")),
            status=data.get("status", "pending")
        )
        
        # 解析content
        if "content" in data:
            content_data = data["content"]
            package.content = TaskContent(
                title=content_data.get("title", ""),
                description=content_data.get("description", ""),
                requirements=content_data.get("requirements", []),
                acceptance_criteria=content_data.get("acceptance_criteria", []),
                expected_output=content_data.get("expected_output", ""),
                constraints=content_data.get("constraints", [])
            )
        
        # 解析context
        if "context" in data:
            ctx_data = data["context"]
            package.context = ContextInfo(
                source_agent=ctx_data.get("source_agent", ""),
                target_agent=ctx_data.get("target_agent", ""),
                parent_task_id=ctx_data.get("parent_task_id", ""),
                related_tasks=ctx_data.get("related_tasks", []),
                conversation_context=ctx_data.get("conversation_context", ""),
                previous_attempts=ctx_data.get("previous_attempts", [])
            )
        
        # 解析resources
        if "resources" in data:
            res_data = data["resources"]
            package.resources = ResourceInfo(
                input_files=res_data.get("input_files", []),
                output_files=res_data.get("output_files", []),
                references=res_data.get("references", []),
                tools_allowed=res_data.get("tools_allowed", []),
                external_apis=res_data.get("external_apis", [])
            )
        
        # 解析metadata
        if "metadata" in data:
            meta_data = data["metadata"]
            package.metadata = TaskMetadata(
                estimated_time=meta_data.get("estimated_time", 0),
                actual_time=meta_data.get("actual_time", 0),
                complexity=meta_data.get("complexity", "medium"),
                tags=meta_data.get("tags", []),
                notes=meta_data.get("notes", ""),
                created_by=meta_data.get("created_by", ""),
                assigned_at=datetime.fromisoformat(meta_data["assigned_at"]) if meta_data.get("assigned_at") else None,
                completed_at=datetime.fromisoformat(meta_data["completed_at"]) if meta_data.get("completed_at") else None
            )
        
        return package
    
    @classmethod
    def from_json(cls, json_str: str) -> 'TaskContextPackage':
        """从JSON创建"""
        return cls.from_dict(json.loads(json_str))
    
    @classmethod
    def from_yaml(cls, yaml_str: str) -> 'TaskContextPackage':
        """从YAML创建"""
        return cls.from_dict(yaml.safe_load(yaml_str))
    
    def save_to_file(self, filepath: str, format: str = "auto"):
        """保存到文件"""
        path = Path(filepath)
        
        if format == "auto":
            format = path.suffix.lstrip(".")
        
        if format in ["json"]:
            content = self.to_json()
        elif format in ["yaml", "yml"]:
            content = self.to_yaml()
        elif format in ["md", "markdown"]:
            content = self.to_markdown()
        else:
            content = self.to_json()
        
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
    
    @classmethod
    def load_from_file(cls, filepath: str) -> 'TaskContextPackage':
        """从文件加载"""
        path = Path(filepath)
        
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        suffix = path.suffix.lstrip(".").lower()
        if suffix in ["json"]:
            return cls.from_json(content)
        elif suffix in ["yaml", "yml"]:
            return cls.from_yaml(content)
        else:
            # 尝试JSON解析
            try:
                return cls.from_json(content)
            except:
                return cls.from_yaml(content)


class TaskTemplateLibrary:
    """
    任务模板库
    提供标准化的任务模板
    """
    
    TEMPLATES = {
        TaskType.CODE_REVIEW: {
            "title_template": "代码审查: {target}",
            "description": "对指定代码进行审查，检查代码质量、安全性和最佳实践遵循情况。",
            "requirements": [
                "检查代码风格和规范遵循",
                "识别潜在的安全漏洞",
                "评估代码可维护性",
                "提供改进建议"
            ],
            "acceptance_criteria": [
                "完成代码文件审查",
                "输出审查报告",
                "列出所有发现的问题",
                "提供修复建议"
            ]
        },
        TaskType.BUG_FIX: {
            "title_template": "Bug修复: {issue_title}",
            "description": "修复报告的Bug问题，确保修复方案完整且不会引入新问题。",
            "requirements": [
                "复现并确认Bug",
                "定位根本原因",
                "实施修复方案",
                "添加回归测试"
            ],
            "acceptance_criteria": [
                "Bug被成功修复",
                "通过所有测试用例",
                "代码审查通过",
                "更新相关文档"
            ]
        },
        TaskType.FEATURE_DEV: {
            "title_template": "功能开发: {feature_name}",
            "description": "开发新功能，包括设计、实现、测试和文档。",
            "requirements": [
                "理解功能需求和设计",
                "编写核心实现代码",
                "添加单元测试",
                "编写技术文档"
            ],
            "acceptance_criteria": [
                "功能按需求实现",
                "代码通过审查",
                "测试覆盖率达标",
                "文档完整"
            ]
        },
        TaskType.RESEARCH: {
            "title_template": "调研分析: {topic}",
            "description": "对指定主题进行深入调研分析，输出结构化报告。",
            "requirements": [
                "收集相关资料和信息",
                "分析竞品或现有方案",
                "评估可行性和优劣",
                "提出建议和方案"
            ],
            "acceptance_criteria": [
                "调研报告完整",
                "分析深入透彻",
                "建议具体可行",
                "引用资料可靠"
            ]
        },
        TaskType.DOC_WRITE: {
            "title_template": "文档编写: {doc_title}",
            "description": "编写技术文档、用户手册或API文档。",
            "requirements": [
                "理解文档目标和受众",
                "组织清晰的文档结构",
                "使用准确的术语",
                "提供示例代码"
            ],
            "acceptance_criteria": [
                "文档结构清晰",
                "内容准确完整",
                "示例可运行",
                "格式规范统一"
            ]
        },
        TaskType.TEST_WRITE: {
            "title_template": "测试编写: {target_module}",
            "description": "为指定模块编写测试用例，确保代码质量。",
            "requirements": [
                "理解被测代码逻辑",
                "设计覆盖各种场景的用例",
                "包括正常和异常情况",
                "确保测试可维护"
            ],
            "acceptance_criteria": [
                "测试用例覆盖主要逻辑",
                "所有测试通过",
                "边界条件被覆盖",
                "测试报告生成"
            ]
        },
        TaskType.REFACTOR: {
            "title_template": "代码重构: {target}",
            "description": "重构代码以提高可维护性、性能和可读性。",
            "requirements": [
                "分析现有代码问题",
                "制定重构计划",
                "分步实施重构",
                "保持功能不变"
            ],
            "acceptance_criteria": [
                "代码质量提升",
                "所有测试通过",
                "性能无退化",
                "文档更新"
            ]
        },
        TaskType.INTEGRATION: {
            "title_template": "系统集成: {components}",
            "description": "将多个组件或服务集成，确保协同工作。",
            "requirements": [
                "理解各组件接口",
                "设计集成方案",
                "实现集成代码",
                "测试集成效果"
            ],
            "acceptance_criteria": [
                "组件成功集成",
                "接口调用正常",
                "数据流转正确",
                "集成测试通过"
            ]
        },
        TaskType.OPTIMIZATION: {
            "title_template": "性能优化: {target}",
            "description": "优化系统性能，提升响应速度和资源利用率。",
            "requirements": [
                "分析性能瓶颈",
                "设计优化方案",
                "实施优化代码",
                "验证优化效果"
            ],
            "acceptance_criteria": [
                "性能指标提升",
                "资源占用优化",
                "无功能回归",
                "优化报告输出"
            ]
        },
        TaskType.EMERGENCY: {
            "title_template": "🚨 紧急处理: {issue}",
            "description": "处理紧急问题，需要立即响应和快速解决。",
            "requirements": [
                "快速评估问题严重性",
                "实施临时缓解措施",
                "修复根本问题",
                "验证修复效果"
            ],
            "acceptance_criteria": [
                "问题被紧急处理",
                "服务恢复正常",
                "事后分析报告",
                "预防措施制定"
            ]
        }
    }
    
    @classmethod
    def get_template(cls, task_type: TaskType) -> Dict[str, Any]:
        """获取任务模板"""
        return cls.TEMPLATES.get(task_type, cls.TEMPLATES[TaskType.FEATURE_DEV])
    
    @classmethod
    def create_from_template(
        cls,
        task_type: TaskType,
        title_params: Dict[str, str],
        priority: PriorityLevel = PriorityLevel.P2,
        **kwargs
    ) -> TaskContextPackage:
        """从模板创建任务包"""
        template = cls.get_template(task_type)
        
        package = TaskContextPackage(
            task_type=task_type,
            priority=priority,
            content=TaskContent(
                title=template["title_template"].format(**title_params),
                description=kwargs.get("description", template["description"]),
                requirements=kwargs.get("requirements", template["requirements"].copy()),
                acceptance_criteria=kwargs.get("acceptance_criteria", template["acceptance_criteria"].copy()),
                expected_output=kwargs.get("expected_output", ""),
                constraints=kwargs.get("constraints", [])
            ),
            context=ContextInfo(
                source_agent=kwargs.get("source_agent", ""),
                target_agent=kwargs.get("target_agent", ""),
                parent_task_id=kwargs.get("parent_task_id", ""),
                related_tasks=kwargs.get("related_tasks", []),
                conversation_context=kwargs.get("conversation_context", "")
            ),
            resources=ResourceInfo(
                input_files=kwargs.get("input_files", []),
                output_files=kwargs.get("output_files", []),
                references=kwargs.get("references", []),
                tools_allowed=kwargs.get("tools_allowed", []),
                external_apis=kwargs.get("external_apis", [])
            ),
            metadata=TaskMetadata(
                estimated_time=kwargs.get("estimated_time", 0),
                complexity=kwargs.get("complexity", "medium"),
                tags=kwargs.get("tags", []),
                notes=kwargs.get("notes", ""),
                created_by=kwargs.get("created_by", "")
            )
        )
        
        return package
    
    @classmethod
    def list_templates(cls) -> List[str]:
        """列出所有可用模板"""
        return [t.value for t in cls.TEMPLATES.keys()]


def create_task(
    task_type: str,
    title: str,
    description: str,
    priority: str = "P2",
    target_agent: str = "",
    **kwargs
) -> TaskContextPackage:
    """
    便捷函数：创建任务
    
    示例:
        task = create_task(
            task_type="code_review",
            title="审查PR #123",
            description="审查用户认证模块的代码变更",
            priority="P1",
            target_agent="码匠"
        )
    """
    try:
        task_type_enum = TaskType(task_type)
    except ValueError:
        task_type_enum = TaskType.FEATURE_DEV
    
    try:
        priority_enum = PriorityLevel(priority)
    except ValueError:
        priority_enum = PriorityLevel.P2
    
    package = TaskContextPackage(
        task_type=task_type_enum,
        priority=priority_enum,
        content=TaskContent(
            title=title,
            description=description,
            requirements=kwargs.get("requirements", []),
            acceptance_criteria=kwargs.get("acceptance_criteria", []),
            expected_output=kwargs.get("expected_output", ""),
            constraints=kwargs.get("constraints", [])
        ),
        context=ContextInfo(
            source_agent=kwargs.get("source_agent", ""),
            target_agent=target_agent,
            parent_task_id=kwargs.get("parent_task_id", ""),
            related_tasks=kwargs.get("related_tasks", [])
        ),
        resources=ResourceInfo(
            input_files=kwargs.get("input_files", []),
            output_files=kwargs.get("output_files", []),
            references=kwargs.get("references", [])
        ),
        metadata=TaskMetadata(
            estimated_time=kwargs.get("estimated_time", 0),
            tags=kwargs.get("tags", []),
            notes=kwargs.get("notes", ""),
            created_by=kwargs.get("created_by", "")
        )
    )
    
    return package
