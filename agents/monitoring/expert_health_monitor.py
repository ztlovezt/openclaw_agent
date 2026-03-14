"""
Expert Health Monitor - 确定性监控机制
监控所有Agent专家的健康状态，确保系统可靠性

借鉴点一：确定性监控机制
"""

import json
import time
import asyncio
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, asdict
from pathlib import Path
import threading


# ============================================================================
# 常量定义
# ============================================================================

# 健康分数阈值
HEALTH_SCORE_HEALTHY_THRESHOLD = 80  # 健康阈值
HEALTH_SCORE_WARNING_THRESHOLD = 60  # 警告阈值

# 扣分系数
DEDUCTION_CRITICAL = 50  # 严重扣分
DEDUCTION_WARNING = 25   # 警告扣分
DEDUCTION_MINOR = 10     # 轻微扣分

# 离线检测阈值 (分钟)
OFFLINE_THRESHOLD_MINUTES = 1440  # 24小时无活动视为离线


class HealthStatus(Enum):
    """健康状态枚举"""
    HEALTHY = "healthy"      # 🟢 绿色 - 正常运行
    WARNING = "warning"      # 🟡 黄色 - 需要关注
    CRITICAL = "critical"    # 🔴 红色 - 立即处理
    OFFLINE = "offline"      # ⚪ 灰色 - 离线状态


class MetricType(Enum):
    """监控指标类型"""
    RESPONSE_TIME = "response_time"
    SUCCESS_RATE = "success_rate"
    ACTIVITY = "activity"
    ERROR_RATE = "error_rate"


@dataclass
class MetricThreshold:
    """指标阈值配置"""
    healthy: float
    warning: float
    critical: float
    weight: float  # 权重 0-1


@dataclass
class HealthMetric:
    """健康指标数据"""
    metric_type: MetricType
    current_value: float
    history: List[tuple]  # (timestamp, value) 列表
    threshold: MetricThreshold
    
    def evaluate(self) -> HealthStatus:
        """评估当前指标状态"""
        val = self.current_value
        if val <= self.threshold.healthy:
            return HealthStatus.HEALTHY
        elif val <= self.threshold.warning:
            return HealthStatus.WARNING
        else:
            return HealthStatus.CRITICAL


@dataclass
class ExpertHealthRecord:
    """专家健康记录"""
    expert_name: str
    expert_id: str
    status: HealthStatus
    health_score: float  # 0-100
    last_active: datetime
    metrics: Dict[MetricType, HealthMetric]
    alerts: List[dict]
    updated_at: datetime
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "expert_name": self.expert_name,
            "expert_id": self.expert_id,
            "status": self.status.value,
            "health_score": round(self.health_score, 2),
            "last_active": self.last_active.isoformat(),
            "metrics": {
                k.value: {
                    "current_value": v.current_value,
                    "status": v.evaluate().value,
                    "threshold": asdict(v.threshold)
                }
                for k, v in self.metrics.items()
            },
            "alerts": self.alerts[-5:],  # 最近5条告警
            "updated_at": self.updated_at.isoformat()
        }


class ExpertHealthMonitor:
    """
    专家健康状态监控器
    
    功能:
    1. 实时状态监控 - 每30秒检查一次
    2. 多维度健康评估 - 响应时间、成功率、活跃度、错误率
    3. 智能告警 - 状态异常自动通知
    4. 历史趋势分析 - 24小时健康趋势
    5. Dashboard可视化
    """
    
    DEFAULT_THRESHOLDS = {
        MetricType.RESPONSE_TIME: MetricThreshold(
            healthy=5.0,    # < 5s 健康
            warning=10.0,   # < 10s 警告
            critical=30.0,  # > 30s 严重
            weight=0.30
        ),
        MetricType.SUCCESS_RATE: MetricThreshold(
            healthy=95.0,   # > 95% 健康
            warning=80.0,   # > 80% 警告
            critical=50.0,  # < 50% 严重
            weight=0.40
        ),
        MetricType.ACTIVITY: MetricThreshold(
            healthy=60,     # < 60分钟 健康
            warning=240,    # < 4小时 警告
            critical=480,   # > 8小时 严重
            weight=0.20
        ),
        MetricType.ERROR_RATE: MetricThreshold(
            healthy=5.0,    # < 5% 健康
            warning=15.0,   # < 15% 警告
            critical=30.0,  # > 30% 严重
            weight=0.10
        )
    }
    
    def __init__(self, state_file: str = "agents/monitoring/health_state.json"):
        """
        初始化健康监控器

        Args:
            state_file: 状态文件路径，用于持久化保存专家健康数据

        Raises:
            OSError: 当状态文件目录无法创建时
            JSONDecodeError: 当状态文件损坏时（会被捕获并忽略）

        Side Effects:
            - 创建状态文件目录（如不存在）
            - 加载之前保存的状态
            - 初始化默认阈值配置
        """
        self.state_file = Path(state_file)
        self.state_file.parent.mkdir(parents=True, exist_ok=True)

        self.experts: Dict[str, ExpertHealthRecord] = {}
        self.thresholds: Dict[MetricType, MetricThreshold] = {}
        self.alert_handlers: List[Callable] = []

        self._monitoring = False
        self._monitor_thread: Optional[threading.Thread] = None
        self._lock = threading.RLock()

        self._load_state()
        self._init_default_thresholds()
    
    def _init_default_thresholds(self):
        """初始化默认阈值"""
        self.thresholds = self.DEFAULT_THRESHOLDS.copy()
    
    def _load_state(self):
        """
        从文件加载状态

        从持久化文件中加载专家健康记录。如果文件不存在或损坏，
        则忽略错误并使用空状态。

        Side Effects:
            - 恢复 self.experts 字典

        Note:
            损坏的文件会被捕获并记录，不会导致程序崩溃
        """
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for expert_id, record_data in data.get("experts", {}).items():
                        self.experts[expert_id] = self._deserialize_record(record_data)
            except json.JSONDecodeError as e:
                print(f"[HealthMonitor] 状态文件JSON格式错误: {e}")
                print(f"[HealthMonitor] 将使用空状态重新开始")
            except Exception as e:
                print(f"[HealthMonitor] 加载状态失败: {type(e).__name__}: {e}")
                print(f"[HealthMonitor] 将使用空状态重新开始")
    
    def _save_state(self):
        """保存状态到文件"""
        with self._lock:
            data = {
                "updated_at": datetime.now().isoformat(),
                "experts": {
                    expert_id: record.to_dict()
                    for expert_id, record in self.experts.items()
                }
            }
            try:
                with open(self.state_file, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
            except Exception as e:
                print(f"[HealthMonitor] 保存状态失败: {e}")
    
    def _deserialize_record(self, data: dict) -> ExpertHealthRecord:
        """反序列化健康记录"""
        metrics = {}
        for metric_type_str, metric_data in data.get("metrics", {}).items():
            metric_type = MetricType(metric_type_str)
            metrics[metric_type] = HealthMetric(
                metric_type=metric_type,
                current_value=metric_data["current_value"],
                history=[],
                threshold=self.DEFAULT_THRESHOLDS.get(metric_type)
            )
        
        return ExpertHealthRecord(
            expert_name=data["expert_name"],
            expert_id=data["expert_id"],
            status=HealthStatus(data["status"]),
            health_score=data["health_score"],
            last_active=datetime.fromisoformat(data["last_active"]),
            metrics=metrics,
            alerts=data.get("alerts", []),
            updated_at=datetime.fromisoformat(data["updated_at"])
        )
    
    def register_expert(self, expert_id: str, expert_name: str) -> ExpertHealthRecord:
        """
        注册新专家

        创建并初始化一个新的专家健康记录。如果专家已存在，
        则返回现有记录。

        Args:
            expert_id: 专家唯一标识符（不能为空）
            expert_name: 专家显示名称（不能为空）

        Returns:
            ExpertHealthRecord: 专家健康记录对象

        Raises:
            ValueError: 当 expert_id 或 expert_name 为空时

        Side Effects:
            - 添加到 self.experts 字典
            - 自动保存状态到文件

        Note:
            重复注册同一专家ID会返回现有记录，不会创建新记录
        """
        # 输入验证
        if not expert_id or not isinstance(expert_id, str):
            raise ValueError(f"expert_id 必须是非空字符串，收到: {type(expert_id).__name__}")
        if not expert_name or not isinstance(expert_name, str):
            raise ValueError(f"expert_name 必须是非空字符串，收到: {type(expert_name).__name__}")

        with self._lock:
            # 如果已存在，直接返回
            if expert_id in self.experts:
                return self.experts[expert_id]

            # 初始化默认指标
            metrics = {}
            for metric_type, threshold in self.DEFAULT_THRESHOLDS.items():
                metrics[metric_type] = HealthMetric(
                    metric_type=metric_type,
                    current_value=0.0,
                    history=[],
                    threshold=threshold
                )

            record = ExpertHealthRecord(
                expert_name=expert_name,
                expert_id=expert_id,
                status=HealthStatus.HEALTHY,
                health_score=100.0,
                last_active=datetime.now(),
                metrics=metrics,
                alerts=[],
                updated_at=datetime.now()
            )

            self.experts[expert_id] = record
            self._save_state()

            print(f"[HealthMonitor] 专家已注册: {expert_name} ({expert_id})")
            return record
    
    def update_metric(self, expert_id: str, metric_type: MetricType, value: float):
        """
        更新专家的指标值

        更新指定专家的某个指标值，并自动重新计算健康分数。
        如果指标值异常，会触发告警。

        Args:
            expert_id: 专家唯一标识符
            metric_type: 指标类型（响应时间、成功率等）
            value: 新的指标值

        Side Effects:
            - 更新指标的当前值
            - 记录到历史数据（最多保留100条）
            - 重新计算健康分数
            - 检查并触发告警（如需要）
            - 自动保存状态

        Note:
            - 如果专家不存在，函数静默返回
            - 历史数据自动限制为最近100条记录
            - 负值会被接受但可能影响健康分数计算
        """
        with self._lock:
            if expert_id not in self.experts:
                return
            
            record = self.experts[expert_id]
            metric = record.metrics.get(metric_type)
            if not metric:
                return
            
            # 更新当前值
            metric.current_value = value
            
            # 记录历史 (保留最近100条)
            timestamp = datetime.now()
            metric.history.append((timestamp, value))
            if len(metric.history) > 100:
                metric.history = metric.history[-100:]
            
            # 重新计算健康分数
            self._recalculate_health_score(record)
            
            # 检查是否需要告警
            self._check_alert(record, metric)
            
            record.updated_at = datetime.now()
            self._save_state()
    
    @staticmethod
    def _calculate_deduction_for_higher_is_better(value: float, threshold: MetricThreshold) -> float:
        """
        计算"越高越好"类型指标的扣分

        适用于成功率等指标，值越大越好。

        Args:
            value: 当前指标值
            threshold: 阈值配置

        Returns:
            扣分值 (0-50分)
        """
        weight = threshold.weight
        if value < threshold.critical:
            return DEDUCTION_CRITICAL * weight
        elif value < threshold.warning:
            return DEDUCTION_WARNING * weight
        elif value < threshold.healthy:
            return DEDUCTION_MINOR * weight
        return 0.0

    @staticmethod
    def _calculate_deduction_for_lower_is_better(value: float, threshold: MetricThreshold) -> float:
        """
        计算"越低越好"类型指标的扣分

        适用于响应时间、错误率等指标，值越小越好。

        Args:
            value: 当前指标值
            threshold: 阈值配置

        Returns:
            扣分值 (0-50分)
        """
        weight = threshold.weight
        if value > threshold.critical:
            return DEDUCTION_CRITICAL * weight
        elif value > threshold.warning:
            return DEDUCTION_WARNING * weight
        elif value > threshold.healthy:
            return DEDUCTION_MINOR * weight
        return 0.0

    def _calculate_metric_deduction(self, metric_type: MetricType, value: float,
                                   threshold: MetricThreshold) -> float:
        """
        计算单个指标的扣分

        根据指标类型调用相应的扣分计算函数。

        Args:
            metric_type: 指标类型
            value: 当前指标值
            threshold: 阈值配置

        Returns:
            扣分值
        """
        if metric_type == MetricType.SUCCESS_RATE:
            # 成功率越高越好
            return self._calculate_deduction_for_higher_is_better(value, threshold)
        elif metric_type in [MetricType.RESPONSE_TIME, MetricType.ACTIVITY, MetricType.ERROR_RATE]:
            # 响应时间、空闲时间、错误率越低越好
            return self._calculate_deduction_for_lower_is_better(value, threshold)
        return 0.0

    @staticmethod
    def _update_health_status(record: ExpertHealthRecord):
        """
        根据健康分数更新专家状态

        Args:
            record: 专家健康记录

        Side Effects:
            - 更新 record.status

        Status Mapping:
            - 80-100: HEALTHY (健康)
            - 60-79:  WARNING (警告)
            - 0-59:    CRITICAL (严重)
        """
        if record.health_score >= HEALTH_SCORE_HEALTHY_THRESHOLD:
            record.status = HealthStatus.HEALTHY
        elif record.health_score >= HEALTH_SCORE_WARNING_THRESHOLD:
            record.status = HealthStatus.WARNING
        else:
            record.status = HealthStatus.CRITICAL

    def _recalculate_health_score(self, record: ExpertHealthRecord):
        """
        重新计算专家健康分数

        基于多维度指标加权计算健康分数 (0-100):
        - 成功率 (权重40%): 越高越好
    - 响应时间 (权重30%): 越低越好
    - 活跃度 (权重20%): 空闲时间越低越好
    - 错误率 (权重10%): 越低越好

        Args:
            record: 专家健康记录

        Side Effects:
            - 更新 record.health_score
            - 更新 record.status

        Scoring:
            - 初始分数: 100分
            - 根据各指标扣分 (最多扣50分/指标 × 权重)
            - 最终分数限制在 0-100 范围内
        """
        total_score = 100.0

        # 遍历所有指标，计算扣分
        for metric_type, metric in record.metrics.items():
            deduction = self._calculate_metric_deduction(
                metric_type,
                metric.current_value,
                metric.threshold
            )
            total_score -= deduction

        # 限制分数范围
        record.health_score = max(0.0, min(100.0, total_score))

        # 更新健康状态
        self._update_health_status(record)
    
    def _check_alert(self, record: ExpertHealthRecord, metric: HealthMetric):
        """检查是否需要告警"""
        status = metric.evaluate()
        
        if status in [HealthStatus.WARNING, HealthStatus.CRITICAL]:
            alert = {
                "timestamp": datetime.now().isoformat(),
                "expert_id": record.expert_id,
                "expert_name": record.expert_name,
                "metric": metric.metric_type.value,
                "value": metric.current_value,
                "status": status.value,
                "message": self._generate_alert_message(record, metric, status)
            }
            
            record.alerts.append(alert)
            
            # 触发告警处理器
            for handler in self.alert_handlers:
                try:
                    handler(alert)
                except Exception as e:
                    print(f"[HealthMonitor] 告警处理器错误: {e}")
    
    def _generate_alert_message(self, record: ExpertHealthRecord, 
                                metric: HealthMetric, status: HealthStatus) -> str:
        """生成告警消息"""
        status_emoji = {
            HealthStatus.WARNING: "⚠️",
            HealthStatus.CRITICAL: "🚨"
        }
        
        metric_names = {
            MetricType.RESPONSE_TIME: "响应时间",
            MetricType.SUCCESS_RATE: "成功率",
            MetricType.ACTIVITY: "活跃度",
            MetricType.ERROR_RATE: "错误率"
        }
        
        emoji = status_emoji.get(status, "ℹ️")
        metric_name = metric_names.get(metric.metric_type, metric.metric_type.value)
        
        return f"{emoji} {record.expert_name} 的 {metric_name} 异常: {metric.current_value:.2f}"
    
    def record_activity(self, expert_id: str):
        """记录专家活动"""
        with self._lock:
            if expert_id not in self.experts:
                return
            
            record = self.experts[expert_id]
            record.last_active = datetime.now()
            
            # 更新活跃度指标 (重置为0)
            self.update_metric(expert_id, MetricType.ACTIVITY, 0.0)
    
    def record_task_completion(self, expert_id: str, success: bool, 
                               response_time: float = 0.0):
        """记录任务完成情况"""
        with self._lock:
            if expert_id not in self.experts:
                return
            
            record = self.experts[expert_id]
            
            # 更新响应时间
            if response_time > 0:
                self.update_metric(expert_id, MetricType.RESPONSE_TIME, response_time)
            
            # 更新成功率 (这里简化处理，实际需要统计一段时间内的成功率)
            # 实际应该维护一个窗口内的成功/失败计数
            current_success_rate = record.metrics[MetricType.SUCCESS_RATE].current_value
            if current_success_rate == 0:
                current_success_rate = 100.0 if success else 0.0
            else:
                # 简单的滑动平均
                current_success_rate = current_success_rate * 0.9 + (100.0 if success else 0.0) * 0.1
            
            self.update_metric(expert_id, MetricType.SUCCESS_RATE, current_success_rate)
    
    def record_error(self, expert_id: str, error_type: str = "general"):
        """记录错误"""
        with self._lock:
            if expert_id not in self.experts:
                return
            
            # 简化处理：增加错误率
            current_error_rate = self.experts[expert_id].metrics[MetricType.ERROR_RATE].current_value
            new_error_rate = min(100.0, current_error_rate * 0.9 + 10.0)  # 增加10%错误率
            self.update_metric(expert_id, MetricType.ERROR_RATE, new_error_rate)
    
    def get_health_summary(self) -> dict:
        """获取健康摘要"""
        with self._lock:
            total = len(self.experts)
            healthy = sum(1 for r in self.experts.values() if r.status == HealthStatus.HEALTHY)
            warning = sum(1 for r in self.experts.values() if r.status == HealthStatus.WARNING)
            critical = sum(1 for r in self.experts.values() if r.status == HealthStatus.CRITICAL)
            offline = sum(1 for r in self.experts.values() if r.status == HealthStatus.OFFLINE)
            
            avg_score = sum(r.health_score for r in self.experts.values()) / total if total > 0 else 0
            
            return {
                "timestamp": datetime.now().isoformat(),
                "total_experts": total,
                "healthy": healthy,
                "warning": warning,
                "critical": critical,
                "offline": offline,
                "average_health_score": round(avg_score, 2),
                "overall_status": "healthy" if critical == 0 and warning <= total * 0.2 else "warning"
            }
    
    def get_expert_status(self, expert_id: str) -> Optional[ExpertHealthRecord]:
        """获取单个专家状态"""
        with self._lock:
            return self.experts.get(expert_id)
    
    def get_all_experts_status(self) -> Dict[str, ExpertHealthRecord]:
        """获取所有专家状态"""
        with self._lock:
            return self.experts.copy()
    
    def on_alert(self, handler: Callable):
        """注册告警处理器"""
        self.alert_handlers.append(handler)
    
    def start_monitoring(self, interval: int = 30):
        """启动监控循环"""
        if self._monitoring:
            return
        
        self._monitoring = True
        
        def monitor_loop():
            while self._monitoring:
                try:
                    self._check_all_experts()
                    time.sleep(interval)
                except Exception as e:
                    print(f"[HealthMonitor] 监控循环错误: {e}")
                    time.sleep(interval)
        
        self._monitor_thread = threading.Thread(target=monitor_loop, daemon=True)
        self._monitor_thread.start()
        print(f"[HealthMonitor] 监控已启动，检查间隔: {interval}s")
    
    def stop_monitoring(self):
        """停止监控"""
        self._monitoring = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=5)
        print("[HealthMonitor] 监控已停止")
    
    def _check_all_experts(self):
        """
        检查所有专家状态

        定期更新所有专家的活跃度，并检测长时间无活动的专家。

        Side Effects:
            - 更新每个专家的活跃度指标
            - 将超时未活动的专家标记为离线状态
        """
        with self._lock:
            now = datetime.now()
            for expert_id, record in self.experts.items():
                # 更新活跃度 (空闲时间，单位：分钟)
                idle_minutes = (now - record.last_active).total_seconds() / 60
                self.update_metric(expert_id, MetricType.ACTIVITY, idle_minutes)

                # 检查是否离线 (超过阈值时间无活动)
                if idle_minutes > OFFLINE_THRESHOLD_MINUTES:
                    record.status = HealthStatus.OFFLINE


# 单例模式
_health_monitor: Optional[ExpertHealthMonitor] = None


def get_health_monitor() -> ExpertHealthMonitor:
    """获取健康监控器实例"""
    global _health_monitor
    if _health_monitor is None:
        _health_monitor = ExpertHealthMonitor()
    return _health_monitor


# 便捷函数
def register_expert(expert_id: str, expert_name: str) -> ExpertHealthRecord:
    """注册专家"""
    return get_health_monitor().register_expert(expert_id, expert_name)


def record_activity(expert_id: str):
    """记录活动"""
    get_health_monitor().record_activity(expert_id)


def record_task(expert_id: str, success: bool, response_time: float = 0.0):
    """记录任务"""
    get_health_monitor().record_task_completion(expert_id, success, response_time)


def get_status(expert_id: str = None) -> dict:
    """获取状态"""
    monitor = get_health_monitor()
    if expert_id:
        record = monitor.get_expert_status(expert_id)
        return record.to_dict() if record else None
    return monitor.get_health_summary()
