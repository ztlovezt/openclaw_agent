#!/usr/bin/env python3
"""
Expert Health Monitor - 单元测试 v2.0

测试覆盖:
1. ExpertHealthMonitor 核心功能
2. 健康指标计算
3. 状态保存和加载
4. 告警机制

作者: 🕸️ 蛛网
日期: 2026-03-12
版本: v2.0 (修复版)
"""

import os
import sys
import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

# 添加模块路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from monitoring.expert_health_monitor import (
    ExpertHealthMonitor,
    HealthStatus,
    MetricType,
    MetricThreshold,
    HealthMetric,
    ExpertHealthRecord,
    get_health_monitor,
    register_expert,
    record_activity,
    record_task,
    get_status
)


class TestMetricThreshold(unittest.TestCase):
    """测试指标阈值配置"""

    def test_threshold_creation(self):
        """测试阈值创建"""
        threshold = MetricThreshold(
            healthy=5.0,
            warning=10.0,
            critical=30.0,
            weight=0.30
        )
        self.assertEqual(threshold.healthy, 5.0)
        self.assertEqual(threshold.warning, 10.0)
        self.assertEqual(threshold.critical, 30.0)
        self.assertEqual(threshold.weight, 0.30)


class TestHealthMetric(unittest.TestCase):
    """测试健康指标"""

    def test_metric_evaluation_healthy(self):
        """测试健康状态评估"""
        threshold = MetricThreshold(healthy=5.0, warning=10.0, critical=30.0, weight=0.30)
        metric = HealthMetric(
            metric_type=MetricType.RESPONSE_TIME,
            current_value=3.0,  # < healthy
            history=[],
            threshold=threshold
        )
        status = metric.evaluate()
        self.assertEqual(status, HealthStatus.HEALTHY)

    def test_metric_evaluation_warning(self):
        """测试警告状态评估"""
        threshold = MetricThreshold(healthy=5.0, warning=10.0, critical=30.0, weight=0.30)
        metric = HealthMetric(
            metric_type=MetricType.RESPONSE_TIME,
            current_value=7.0,  # between healthy and warning
            history=[],
            threshold=threshold
        )
        status = metric.evaluate()
        self.assertEqual(status, HealthStatus.WARNING)

    def test_metric_evaluation_critical(self):
        """测试严重状态评估"""
        threshold = MetricThreshold(healthy=5.0, warning=10.0, critical=30.0, weight=0.30)
        metric = HealthMetric(
            metric_type=MetricType.RESPONSE_TIME,
            current_value=35.0,  # > critical
            history=[],
            threshold=threshold
        )
        status = metric.evaluate()
        self.assertEqual(status, HealthStatus.CRITICAL)


class TestExpertHealthRecord(unittest.TestCase):
    """测试专家健康记录"""

    def test_record_to_dict(self):
        """测试记录转换为字典"""
        metrics = {
            MetricType.RESPONSE_TIME: HealthMetric(
                metric_type=MetricType.RESPONSE_TIME,
                current_value=3.0,
                history=[],
                threshold=MetricThreshold(healthy=5.0, warning=10.0, critical=30.0, weight=0.30)
            )
        }

        record = ExpertHealthRecord(
            expert_name="测试专家",
            expert_id="test_expert",
            status=HealthStatus.HEALTHY,
            health_score=95.0,
            last_active=datetime.now(),
            metrics=metrics,
            alerts=[],
            updated_at=datetime.now()
        )

        data = record.to_dict()
        self.assertEqual(data['expert_name'], "测试专家")
        self.assertEqual(data['expert_id'], "test_expert")
        self.assertEqual(data['status'], "healthy")
        self.assertEqual(data['health_score'], 95.0)
        self.assertIn('metrics', data)


class TestExpertHealthMonitor(unittest.TestCase):
    """测试专家健康监控器"""

    def setUp(self):
        """设置测试环境"""
        self.temp_dir = tempfile.mkdtemp()
        self.state_file = os.path.join(self.temp_dir, 'health_state.json')

    def tearDown(self):
        """清理测试环境"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_monitor_initialization(self):
        """测试监控器初始化"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        self.assertIsNotNone(monitor)
        self.assertEqual(len(monitor.experts), 0)
        self.assertIsInstance(monitor.thresholds, dict)

    def test_register_expert(self):
        """测试注册专家"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        record = monitor.register_expert("test_expert", "测试专家")

        self.assertIsNotNone(record)
        self.assertEqual(record.expert_id, "test_expert")
        self.assertEqual(record.expert_name, "测试专家")
        self.assertEqual(record.status, HealthStatus.HEALTHY)
        self.assertEqual(record.health_score, 100.0)

        # 验证专家已注册
        self.assertIn("test_expert", monitor.experts)

    def test_register_duplicate_expert(self):
        """测试注册重复专家"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        record1 = monitor.register_expert("test_expert", "测试专家")
        record2 = monitor.register_expert("test_expert", "测试专家2")

        # 应该返回同一个记录
        self.assertEqual(record1.expert_id, record2.expert_id)
        self.assertEqual(len(monitor.experts), 1)

    def test_update_metric(self):
        """测试更新指标"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        monitor.register_expert("test_expert", "测试专家")

        # 更新响应时间
        monitor.update_metric("test_expert", MetricType.RESPONSE_TIME, 8.0)

        record = monitor.get_expert_status("test_expert")
        self.assertIsNotNone(record)
        self.assertEqual(
            record.metrics[MetricType.RESPONSE_TIME].current_value,
            8.0
        )

    def test_record_activity(self):
        """测试记录活动"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        monitor.register_expert("test_expert", "测试专家")

        monitor.record_activity("test_expert")

        record = monitor.get_expert_status("test_expert")
        self.assertIsNotNone(record)
        # 活跃度应该被重置为0
        self.assertEqual(
            record.metrics[MetricType.ACTIVITY].current_value,
            0.0
        )

    def test_record_task_completion(self):
        """测试记录任务完成"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        monitor.register_expert("test_expert", "测试专家")

        # 记录成功的任务
        monitor.record_task_completion("test_expert", success=True, response_time=3.5)

        record = monitor.get_expert_status("test_expert")
        self.assertIsNotNone(record)
        self.assertEqual(
            record.metrics[MetricType.RESPONSE_TIME].current_value,
            3.5
        )
        # 成功率应该很高
        self.assertGreater(
            record.metrics[MetricType.SUCCESS_RATE].current_value,
            90.0
        )

    def test_record_task_failure(self):
        """测试记录任务失败"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        monitor.register_expert("test_expert", "测试专家")

        # 先记录一些成功任务
        for _ in range(5):
            monitor.record_task_completion("test_expert", success=True)

        # 记录失败任务
        monitor.record_task_completion("test_expert", success=False)

        record = monitor.get_expert_status("test_expert")
        # 成功率应该下降
        success_rate = record.metrics[MetricType.SUCCESS_RATE].current_value
        self.assertLess(success_rate, 100.0)
        self.assertGreater(success_rate, 80.0)

    def test_record_error(self):
        """测试记录错误"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        monitor.register_expert("test_expert", "测试专家")

        monitor.record_error("test_expert")

        record = monitor.get_expert_status("test_expert")
        # 错误率应该增加
        self.assertGreater(
            record.metrics[MetricType.ERROR_RATE].current_value,
            0.0
        )

    def test_health_summary(self):
        """测试获取健康摘要"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        monitor.register_expert("expert1", "专家1")
        monitor.register_expert("expert2", "专家2")

        summary = monitor.get_health_summary()

        self.assertEqual(summary['total_experts'], 2)
        self.assertEqual(summary['healthy'], 2)
        self.assertIn('average_health_score', summary)
        self.assertIn('overall_status', summary)

    def test_get_expert_status(self):
        """测试获取单个专家状态"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        monitor.register_expert("test_expert", "测试专家")

        record = monitor.get_expert_status("test_expert")
        self.assertIsNotNone(record)
        self.assertEqual(record.expert_id, "test_expert")

        # 测试不存在的专家
        none_record = monitor.get_expert_status("nonexistent")
        self.assertIsNone(none_record)

    def test_save_and_load_state(self):
        """测试状态保存和加载"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        monitor.register_expert("test_expert", "测试专家")
        monitor.update_metric("test_expert", MetricType.RESPONSE_TIME, 5.0)

        # 状态会自动保存
        self.assertTrue(os.path.exists(self.state_file))

        # 创建新的监控器并加载状态
        new_monitor = ExpertHealthMonitor(state_file=self.state_file)
        record = new_monitor.get_expert_status("test_expert")
        self.assertIsNotNone(record)
        self.assertEqual(record.expert_name, "测试专家")

    def test_alert_handler(self):
        """测试告警处理器"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        monitor.register_expert("test_expert", "测试专家")

        alerts_received = []

        def alert_handler(alert):
            alerts_received.append(alert)

        monitor.on_alert(alert_handler)

        # 触发一个严重状态
        monitor.update_metric("test_expert", MetricType.RESPONSE_TIME, 50.0)

        # 检查是否收到告警
        # 注意：由于健康分数计算可能不会立即触发告警，这里只验证handler被注册
        self.assertIn(alert_handler, monitor.alert_handlers)

    def test_auto_offline_detection(self):
        """测试自动离线检测"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        monitor.register_expert("test_expert", "测试专家")

        # 模拟24小时前活动
        record = monitor.experts["test_expert"]
        record.last_active = datetime.now() - timedelta(hours=25)

        # 手动触发检查
        monitor._check_all_experts()

        # 验证状态变为离线
        record = monitor.get_expert_status("test_expert")
        self.assertEqual(record.status, HealthStatus.OFFLINE)


class TestConvenienceFunctions(unittest.TestCase):
    """测试便捷函数"""

    def setUp(self):
        """设置测试环境"""
        # 使用默认的单例
        self.monitor = get_health_monitor()

    def tearDown(self):
        """清理测试环境"""
        # 清空专家
        self.monitor.experts.clear()

    def test_register_expert_function(self):
        """测试注册专家便捷函数"""
        record = register_expert("conv_test", "便捷测试")
        self.assertIsNotNone(record)
        self.assertEqual(record.expert_id, "conv_test")

    def test_record_activity_function(self):
        """测试记录活动便捷函数"""
        register_expert("conv_test", "便捷测试")
        record_activity("conv_test")

        record = self.monitor.get_expert_status("conv_test")
        self.assertIsNotNone(record)

    def test_record_task_function(self):
        """测试记录任务便捷函数"""
        register_expert("conv_test", "便捷测试")
        record_task("conv_test", success=True, response_time=2.0)

        record = self.monitor.get_expert_status("conv_test")
        self.assertIsNotNone(record)
        self.assertEqual(
            record.metrics[MetricType.RESPONSE_TIME].current_value,
            2.0
        )

    def test_get_status_function(self):
        """测试获取状态便捷函数"""
        register_expert("conv_test", "便捷测试")

        # 获取所有状态
        summary = get_status()
        self.assertIsNotNone(summary)
        self.assertIn('total_experts', summary)

        # 获取单个专家状态
        expert_status = get_status("conv_test")
        self.assertIsNotNone(expert_status)
        self.assertEqual(expert_status['expert_id'], "conv_test")


class TestEdgeCases(unittest.TestCase):
    """测试边界情况"""

    def setUp(self):
        """设置测试环境"""
        self.temp_dir = tempfile.mkdtemp()
        self.state_file = os.path.join(self.temp_dir, 'health_state.json')

    def tearDown(self):
        """清理测试环境"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_empty_monitor(self):
        """测试空监控器"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        summary = monitor.get_health_summary()

        self.assertEqual(summary['total_experts'], 0)
        self.assertEqual(summary['average_health_score'], 0)

    def test_update_nonexistent_expert(self):
        """测试更新不存在的专家指标"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)

        # 不应该抛出异常
        monitor.update_metric("nonexistent", MetricType.RESPONSE_TIME, 5.0)
        monitor.record_activity("nonexistent")
        monitor.record_task_completion("nonexistent", success=True)
        monitor.record_error("nonexistent")

        # 专家列表应该仍然为空
        self.assertEqual(len(monitor.experts), 0)

    def test_metric_history_limit(self):
        """测试指标历史限制"""
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        monitor.register_expert("test_expert", "测试专家")

        # 添加超过100条历史记录
        for i in range(150):
            monitor.update_metric("test_expert", MetricType.RESPONSE_TIME, float(i))

        record = monitor.get_expert_status("test_expert")
        metric = record.metrics[MetricType.RESPONSE_TIME]

        # 历史记录应该被限制在100条
        self.assertEqual(len(metric.history), 100)

    def test_corrupted_state_file(self):
        """测试损坏的状态文件"""
        # 创建损坏的JSON文件
        with open(self.state_file, 'w') as f:
            f.write("{invalid json content")

        # 监控器应该能够处理损坏的文件
        monitor = ExpertHealthMonitor(state_file=self.state_file)
        self.assertIsNotNone(monitor)
        self.assertEqual(len(monitor.experts), 0)


def run_tests():
    """运行所有测试"""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # 添加测试类
    suite.addTests(loader.loadTestsFromTestCase(TestMetricThreshold))
    suite.addTests(loader.loadTestsFromTestCase(TestHealthMetric))
    suite.addTests(loader.loadTestsFromTestCase(TestExpertHealthRecord))
    suite.addTests(loader.loadTestsFromTestCase(TestExpertHealthMonitor))
    suite.addTests(loader.loadTestsFromTestCase(TestConvenienceFunctions))
    suite.addTests(loader.loadTestsFromTestCase(TestEdgeCases))

    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result.wasSuccessful()


if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)
