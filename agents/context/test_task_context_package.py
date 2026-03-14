#!/usr/bin/env python3
"""
Task Context Package v2.0 - 单元测试

测试覆盖:
1. TaskContextPackage 核心功能
2. 序列化/反序列化 (JSON/YAML/Markdown)
3. TaskTemplateLibrary 模板功能
4. 文件保存和加载
5. 边界条件和错误处理

作者: ⚡ 码匠
日期: 2026-03-12
"""

import os
import sys
import json
import yaml
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

# 添加模块路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from context.task_context_package import (
    TaskContextPackage,
    TaskContent,
    ContextInfo,
    ResourceInfo,
    TaskMetadata,
    TaskType,
    PriorityLevel,
    TaskSource,
    TaskTemplateLibrary,
    create_task
)


class TestTaskEnums(unittest.TestCase):
    """测试枚举类型"""

    def test_task_type_values(self):
        """测试任务类型枚举"""
        self.assertEqual(TaskType.CODE_REVIEW.value, "code_review")
        self.assertEqual(TaskType.BUG_FIX.value, "bug_fix")
        self.assertEqual(TaskType.FEATURE_DEV.value, "feature_dev")
        self.assertEqual(TaskType.RESEARCH.value, "research")
        self.assertEqual(TaskType.DOC_WRITE.value, "doc_write")
        self.assertEqual(TaskType.TEST_WRITE.value, "test_write")
        self.assertEqual(TaskType.REFACTOR.value, "refactor")
        self.assertEqual(TaskType.INTEGRATION.value, "integration")
        self.assertEqual(TaskType.OPTIMIZATION.value, "optimization")
        self.assertEqual(TaskType.EMERGENCY.value, "emergency")
        self.assertEqual(TaskType.ANALYSIS.value, "analysis")
        self.assertEqual(TaskType.DEPLOYMENT.value, "deployment")
        self.assertEqual(TaskType.MONITORING.value, "monitoring")

    def test_priority_level_values(self):
        """测试优先级枚举"""
        self.assertEqual(PriorityLevel.P0.value, "P0")
        self.assertEqual(PriorityLevel.P1.value, "P1")
        self.assertEqual(PriorityLevel.P2.value, "P2")
        self.assertEqual(PriorityLevel.P3.value, "P3")
        self.assertEqual(PriorityLevel.P4.value, "P4")

    def test_task_source_values(self):
        """测试任务来源枚举"""
        self.assertEqual(TaskSource.USER_DIRECT.value, "user_direct")
        self.assertEqual(TaskSource.EVENT_TRIGGER.value, "event_trigger")
        self.assertEqual(TaskSource.SCHEDULED.value, "scheduled")
        self.assertEqual(TaskSource.SYSTEM_AUTO.value, "system_auto")
        self.assertEqual(TaskSource.AGENT_DELEGATION.value, "agent_delegation")


class TestDataClasses(unittest.TestCase):
    """测试数据类"""

    def test_task_content_creation(self):
        """测试任务内容创建"""
        content = TaskContent(
            title="测试任务",
            description="这是一个测试任务",
            requirements=["要求1", "要求2"],
            acceptance_criteria=["标准1", "标准2"],
            expected_output="预期输出",
            constraints=["约束1"]
        )

        self.assertEqual(content.title, "测试任务")
        self.assertEqual(len(content.requirements), 2)
        self.assertEqual(len(content.acceptance_criteria), 2)

    def test_context_info_creation(self):
        """测试上下文信息创建"""
        context = ContextInfo(
            source_agent="码匠",
            target_agent="蛛网",
            parent_task_id="parent_123",
            related_tasks=["task1", "task2"],
            conversation_context="对话上下文"
        )

        self.assertEqual(context.source_agent, "码匠")
        self.assertEqual(context.target_agent, "蛛网")
        self.assertEqual(len(context.related_tasks), 2)

    def test_resource_info_creation(self):
        """测试资源信息创建"""
        resources = ResourceInfo(
            input_files=["file1.py", "file2.py"],
            output_files=["output.md"],
            references=["ref1"],
            tools_allowed=["git", "docker"],
            external_apis=["github_api"]
        )

        self.assertEqual(len(resources.input_files), 2)
        self.assertEqual(len(resources.tools_allowed), 2)

    def test_task_metadata_creation(self):
        """测试任务元数据创建"""
        now = datetime.now()
        metadata = TaskMetadata(
            estimated_time=60,
            actual_time=45,
            complexity="high",
            tags=["urgent", "backend"],
            notes="备注信息",
            created_by="码匠",
            assigned_at=now,
            completed_at=None
        )

        self.assertEqual(metadata.estimated_time, 60)
        self.assertEqual(metadata.complexity, "high")
        self.assertEqual(len(metadata.tags), 2)


class TestTaskContextPackage(unittest.TestCase):
    """测试任务上下文包"""

    def test_package_creation(self):
        """测试包创建"""
        package = TaskContextPackage(
            task_type=TaskType.CODE_REVIEW,
            priority=PriorityLevel.P1,
            source=TaskSource.USER_DIRECT,
            content=TaskContent(
                title="代码审查",
                description="审查用户认证模块"
            )
        )

        self.assertIsNotNone(package.task_id)
        self.assertEqual(package.version, "2.0")
        self.assertEqual(package.task_type, TaskType.CODE_REVIEW)
        self.assertEqual(package.priority, PriorityLevel.P1)
        self.assertEqual(package.status, "pending")

    def test_package_to_dict(self):
        """测试转换为字典"""
        package = TaskContextPackage(
            task_type=TaskType.BUG_FIX,
            priority=PriorityLevel.P0,
            content=TaskContent(
                title="修复Bug",
                description="修复登录问题"
            )
        )

        data = package.to_dict()

        self.assertIn('task_id', data)
        self.assertIn('version', data)
        self.assertEqual(data['task_type'], 'bug_fix')
        self.assertEqual(data['priority'], 'P0')
        self.assertEqual(data['status'], 'pending')
        self.assertIn('content', data)
        self.assertIn('context', data)
        self.assertIn('resources', data)
        self.assertIn('metadata', data)

    def test_package_to_json(self):
        """测试序列化为JSON"""
        package = TaskContextPackage(
            task_type=TaskType.FEATURE_DEV,
            content=TaskContent(
                title="新功能",
                description="开发新功能"
            )
        )

        json_str = package.to_json()
        data = json.loads(json_str)

        self.assertEqual(data['task_type'], 'feature_dev')
        self.assertIn('task_id', data)

    def test_package_to_yaml(self):
        """测试序列化为YAML"""
        package = TaskContextPackage(
            task_type=TaskType.RESEARCH,
            content=TaskContent(
                title="调研",
                description="技术调研"
            )
        )

        yaml_str = package.to_yaml()
        data = yaml.safe_load(yaml_str)

        self.assertEqual(data['task_type'], 'research')
        self.assertIn('task_id', data)

    def test_package_to_markdown(self):
        """测试序列化为Markdown"""
        package = TaskContextPackage(
            content=TaskContent(
                title="测试任务",
                description="任务描述",
                requirements=["要求1", "要求2"],
                acceptance_criteria=["标准1"]
            )
        )

        markdown = package.to_markdown()

        self.assertIn("# Task: 测试任务", markdown)
        self.assertIn("## 任务描述", markdown)
        self.assertIn("## 具体要求", markdown)
        self.assertIn("## 验收标准", markdown)
        self.assertIn("要求1", markdown)
        self.assertIn("标准1", markdown)

    def test_package_from_dict(self):
        """测试从字典创建"""
        data = {
            "task_id": "test-123",
            "version": "2.0",
            "created_at": datetime.now().isoformat(),
            "task_type": "code_review",
            "priority": "P1",
            "source": "user_direct",
            "status": "pending",
            "content": {
                "title": "代码审查",
                "description": "审查代码",
                "requirements": [],
                "acceptance_criteria": []
            },
            "context": {
                "source_agent": "",
                "target_agent": "",
                "parent_task_id": "",
                "related_tasks": [],
                "conversation_context": "",
                "previous_attempts": []
            },
            "resources": {
                "input_files": [],
                "output_files": [],
                "references": [],
                "tools_allowed": [],
                "external_apis": []
            },
            "metadata": {
                "estimated_time": 0,
                "actual_time": 0,
                "complexity": "medium",
                "tags": [],
                "notes": "",
                "created_by": "",
                "assigned_at": None,
                "completed_at": None
            }
        }

        package = TaskContextPackage.from_dict(data)

        self.assertEqual(package.task_id, "test-123")
        self.assertEqual(package.task_type, TaskType.CODE_REVIEW)
        self.assertEqual(package.priority, PriorityLevel.P1)

    def test_package_from_json(self):
        """测试从JSON创建"""
        package1 = TaskContextPackage(
            task_type=TaskType.DOC_WRITE,
            content=TaskContent(
                title="写文档",
                description="编写API文档"
            )
        )

        json_str = package1.to_json()
        package2 = TaskContextPackage.from_json(json_str)

        self.assertEqual(package1.task_id, package2.task_id)
        self.assertEqual(package1.task_type, package2.task_type)
        self.assertEqual(package1.content.title, package2.content.title)

    def test_package_from_yaml(self):
        """测试从YAML创建"""
        package1 = TaskContextPackage(
            task_type=TaskType.TEST_WRITE,
            content=TaskContent(
                title="写测试",
                description="编写单元测试"
            )
        )

        yaml_str = package1.to_yaml()
        package2 = TaskContextPackage.from_yaml(yaml_str)

        self.assertEqual(package1.task_id, package2.task_id)
        self.assertEqual(package1.task_type, package2.task_type)

    def test_package_save_and_load_json(self):
        """测试保存和加载JSON文件"""
        temp_dir = tempfile.mkdtemp()
        filepath = os.path.join(temp_dir, "task.json")

        try:
            # 创建并保存
            package1 = TaskContextPackage(
                task_type=TaskType.REFACTOR,
                content=TaskContent(
                    title="重构代码",
                    description="重构用户模块"
                )
            )
            package1.save_to_file(filepath, format="json")

            # 加载
            package2 = TaskContextPackage.load_from_file(filepath)

            self.assertEqual(package1.task_id, package2.task_id)
            self.assertEqual(package1.content.title, package2.content.title)

        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_package_save_and_load_yaml(self):
        """测试保存和加载YAML文件"""
        temp_dir = tempfile.mkdtemp()
        filepath = os.path.join(temp_dir, "task.yaml")

        try:
            # 创建并保存
            package1 = TaskContextPackage(
                task_type=TaskType.OPTIMIZATION,
                content=TaskContent(
                    title="性能优化",
                    description="优化查询性能"
                )
            )
            package1.save_to_file(filepath, format="yaml")

            # 加载
            package2 = TaskContextPackage.load_from_file(filepath)

            self.assertEqual(package1.task_id, package2.task_id)
            self.assertEqual(package1.content.title, package2.content.title)

        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_package_save_and_load_markdown(self):
        """测试保存和加载Markdown文件"""
        temp_dir = tempfile.mkdtemp()
        filepath = os.path.join(temp_dir, "task.md")

        try:
            # 创建并保存
            package1 = TaskContextPackage(
                task_type=TaskType.INTEGRATION,
                content=TaskContent(
                    title="集成测试",
                    description="集成两个模块"
                )
            )
            package1.save_to_file(filepath, format="markdown")

            # 验证文件存在
            self.assertTrue(os.path.exists(filepath))

            # 读取验证内容
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            self.assertIn("# Task:", content)
            self.assertIn("集成测试", content)

        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_package_with_optional_fields(self):
        """测试包含可选字段的包"""
        now = datetime.now()
        package = TaskContextPackage(
            task_type=TaskType.EMERGENCY,
            priority=PriorityLevel.P0,
            source=TaskSource.EVENT_TRIGGER,
            content=TaskContent(
                title="紧急修复",
                description="修复生产环境问题",
                requirements=["立即修复"],
                acceptance_criteria=["问题解决"],
                expected_output="修复补丁",
                constraints=["不能影响其他功能"]
            ),
            context=ContextInfo(
                source_agent="系统",
                target_agent="码匠",
                parent_task_id="incident_123"
            ),
            resources=ResourceInfo(
                input_files=["error.log"],
                output_files=["fix.patch"],
                tools_allowed=["git", "ssh"]
            ),
            metadata=TaskMetadata(
                estimated_time=30,
                complexity="high",
                tags=["urgent", "production"],
                notes="生产环境紧急问题",
                created_by="系统",
                assigned_at=now
            ),
            status="assigned"
        )

        data = package.to_dict()

        self.assertEqual(data['priority'], 'P0')
        self.assertEqual(len(data['content']['requirements']), 1)
        self.assertEqual(data['context']['source_agent'], '系统')
        self.assertEqual(len(data['resources']['input_files']), 1)
        self.assertEqual(len(data['metadata']['tags']), 2)
        self.assertEqual(data['status'], 'assigned')


class TestTaskTemplateLibrary(unittest.TestCase):
    """测试任务模板库"""

    def test_get_all_templates(self):
        """测试获取所有模板"""
        all_templates = TaskTemplateLibrary.list_templates()

        self.assertIn("code_review", all_templates)
        self.assertIn("bug_fix", all_templates)
        self.assertIn("feature_dev", all_templates)
        self.assertIn("research", all_templates)
        self.assertIn("doc_write", all_templates)
        self.assertIn("test_write", all_templates)
        self.assertIn("refactor", all_templates)
        self.assertIn("integration", all_templates)
        self.assertIn("optimization", all_templates)
        self.assertIn("emergency", all_templates)

    def test_get_code_review_template(self):
        """测试获取代码审查模板"""
        template = TaskTemplateLibrary.get_template(TaskType.CODE_REVIEW)

        self.assertIn('title_template', template)
        self.assertIn('description', template)
        self.assertIn('requirements', template)
        self.assertIn('acceptance_criteria', template)
        self.assertEqual(template['title_template'], "代码审查: {target}")

    def test_get_bug_fix_template(self):
        """测试获取Bug修复模板"""
        template = TaskTemplateLibrary.get_template(TaskType.BUG_FIX)

        self.assertEqual(template['title_template'], "Bug修复: {issue_title}")
        self.assertGreater(len(template['requirements']), 0)
        self.assertGreater(len(template['acceptance_criteria']), 0)

    def test_create_from_template(self):
        """测试从模板创建任务"""
        package = TaskTemplateLibrary.create_from_template(
            task_type=TaskType.CODE_REVIEW,
            title_params={"target": "PR #123"},
            priority=PriorityLevel.P1,
            source_agent="码匠",
            target_agent="蛛网"
        )

        self.assertEqual(package.task_type, TaskType.CODE_REVIEW)
        self.assertEqual(package.priority, PriorityLevel.P1)
        self.assertIn("PR #123", package.content.title)
        self.assertEqual(package.context.source_agent, "码匠")
        self.assertEqual(package.context.target_agent, "蛛网")

    def test_create_from_template_with_custom_content(self):
        """测试使用自定义内容从模板创建"""
        package = TaskTemplateLibrary.create_from_template(
            task_type=TaskType.FEATURE_DEV,
            title_params={"feature_name": "用户登录"},
            description="自定义描述",
            requirements=["自定义要求1", "自定义要求2"],
            priority=PriorityLevel.P2
        )

        self.assertEqual(package.content.description, "自定义描述")
        self.assertEqual(len(package.content.requirements), 2)
        self.assertIn("用户登录", package.content.title)


class TestConvenienceFunctions(unittest.TestCase):
    """测试便捷函数"""

    def test_create_task_basic(self):
        """测试创建基本任务"""
        task = create_task(
            task_type="code_review",
            title="审查代码",
            description="审查用户模块",
            priority="P1"
        )

        self.assertEqual(task.task_type, TaskType.CODE_REVIEW)
        self.assertEqual(task.priority, PriorityLevel.P1)
        self.assertEqual(task.content.title, "审查代码")

    def test_create_task_with_target_agent(self):
        """测试创建带目标Agent的任务"""
        task = create_task(
            task_type="bug_fix",
            title="修复登录Bug",
            description="用户无法登录",
            priority="P0",
            target_agent="码匠"
        )

        self.assertEqual(task.context.target_agent, "码匠")

    def test_create_task_with_all_options(self):
        """测试使用所有选项创建任务"""
        task = create_task(
            task_type="feature_dev",
            title="新功能",
            description="开发新API",
            priority="P2",
            target_agent="码匠",
            requirements=["需求1", "需求2"],
            acceptance_criteria=["标准1"],
            input_files=["api_spec.yaml"],
            output_files=["api.py"],
            estimated_time=120,
            tags=["backend", "api"],
            notes="重要功能"
        )

        self.assertEqual(len(task.content.requirements), 2)
        self.assertEqual(len(task.content.acceptance_criteria), 1)
        self.assertEqual(len(task.resources.input_files), 1)
        self.assertEqual(task.metadata.estimated_time, 120)
        self.assertEqual(len(task.metadata.tags), 2)


class TestEdgeCases(unittest.TestCase):
    """测试边界情况"""

    def test_empty_package(self):
        """测试空包"""
        package = TaskContextPackage()

        self.assertIsNotNone(package.task_id)
        self.assertEqual(package.version, "2.0")
        self.assertEqual(package.status, "pending")

    def test_invalid_task_type(self):
        """测试无效的任务类型"""
        # 应该回退到默认值
        task = create_task(
            task_type="invalid_type",
            title="测试",
            description="测试"
        )

        self.assertEqual(task.task_type, TaskType.FEATURE_DEV)

    def test_invalid_priority(self):
        """测试无效的优先级"""
        # 应该回退到默认值
        task = create_task(
            task_type="code_review",
            title="测试",
            description="测试",
            priority="P99"
        )

        self.assertEqual(task.priority, PriorityLevel.P2)

    def test_package_with_datetime_none(self):
        """测试日期时间为None的情况"""
        package = TaskContextPackage(
            metadata=TaskMetadata(
                assigned_at=None,
                completed_at=None
            )
        )

        data = package.to_dict()
        self.assertIsNone(data['metadata']['assigned_at'])
        self.assertIsNone(data['metadata']['completed_at'])

    def test_package_roundtrip(self):
        """测试包往返转换"""
        package1 = TaskContextPackage(
            task_type=TaskType.ANALYSIS,
            priority=PriorityLevel.P2,
            content=TaskContent(
                title="数据分析",
                description="分析用户行为",
                requirements=["收集数据", "分析数据"],
                acceptance_criteria=["生成报告"],
                expected_output="分析报告.pdf",
                constraints=["保护隐私"]
            ),
            context=ContextInfo(
                source_agent="灵感",
                target_agent="码匠",
                parent_task_id="analysis_001"
            ),
            resources=ResourceInfo(
                input_files=["data.csv"],
                output_files=["report.pdf"],
                references=["https://example.com"]
            )
        )

        # 转换为字典
        data = package1.to_dict()

        # 从字典恢复
        package2 = TaskContextPackage.from_dict(data)

        # 验证
        self.assertEqual(package1.task_id, package2.task_id)
        self.assertEqual(package1.task_type, package2.task_type)
        self.assertEqual(package1.content.title, package2.content.title)
        self.assertEqual(len(package1.content.requirements), len(package2.content.requirements))
        self.assertEqual(package1.context.source_agent, package2.context.source_agent)

    def test_long_text_fields(self):
        """测试长文本字段"""
        long_text = "A" * 10000  # 10KB文本

        package = TaskContextPackage(
            content=TaskContent(
                title="长文本测试",
                description=long_text
            )
        )

        json_str = package.to_json()
        package2 = TaskContextPackage.from_json(json_str)

        self.assertEqual(len(package2.content.description), 10000)

    def test_special_characters(self):
        """测试特殊字符"""
        special_text = "测试特殊字符: <>&\"'\\n\\t中文😊"

        package = TaskContextPackage(
            content=TaskContent(
                title="特殊字符测试",
                description=special_text
            )
        )

        json_str = package.to_json()
        package2 = TaskContextPackage.from_json(json_str)

        self.assertIn("测试特殊字符", package2.content.description)
        self.assertIn("😊", package2.content.description)

    def test_empty_lists(self):
        """测试空列表"""
        package = TaskContextPackage(
            content=TaskContent(
                title="测试",
                description="测试",
                requirements=[],
                acceptance_criteria=[]
            ),
            resources=ResourceInfo(
                input_files=[],
                output_files=[]
            )
        )

        data = package.to_dict()
        self.assertEqual(len(data['content']['requirements']), 0)
        self.assertEqual(len(data['resources']['input_files']), 0)


def run_tests():
    """运行所有测试"""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # 添加测试类
    suite.addTests(loader.loadTestsFromTestCase(TestTaskEnums))
    suite.addTests(loader.loadTestsFromTestCase(TestDataClasses))
    suite.addTests(loader.loadTestsFromTestCase(TestTaskContextPackage))
    suite.addTests(loader.loadTestsFromTestCase(TestTaskTemplateLibrary))
    suite.addTests(loader.loadTestsFromTestCase(TestConvenienceFunctions))
    suite.addTests(loader.loadTestsFromTestCase(TestEdgeCases))

    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result.wasSuccessful()


if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)
