"""
Health Monitor Dashboard - 健康监控可视化面板
实时展示所有Agent专家的健康状态
"""

import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional


class HealthDashboard:
    """
    健康监控Dashboard
    
    功能:
    1. 实时状态展示 - 所有专家健康状态一览
    2. 趋势图表 - 24小时健康趋势
    3. 告警面板 - 最近告警信息
    4. 导出报告 - 生成健康报告
    """
    
    STATUS_ICONS = {
        "healthy": "🟢",
        "warning": "🟡",
        "critical": "🔴",
        "offline": "⚪"
    }
    
    STATUS_LABELS = {
        "healthy": "健康",
        "warning": "警告",
        "critical": "严重",
        "offline": "离线"
    }
    
    def __init__(self, state_file: str = "agents/monitoring/health_state.json"):
        self.state_file = Path(state_file)
    
    def generate_console_output(self) -> str:
        """生成控制台输出格式"""
        if not self.state_file.exists():
            return "[Dashboard] 状态文件不存在，请先启动监控"
        
        try:
            with open(self.state_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            return f"[Dashboard] 读取状态失败: {e}"
        
        lines = [
            "╔═══════════════════════════════════════════════════════════════╗",
            "║          🤖 果仁Agent专家健康监控 Dashboard                    ║",
            "╠═══════════════════════════════════════════════════════════════╣",
            f"║  更新时间: {data.get('updated_at', 'N/A'):<45} ║",
            "╠═══════════════════════════════════════════════════════════════╣",
            "║                                                               ║",
        ]
        
        experts = data.get("experts", {})
        
        if not experts:
            lines.extend([
                "║  暂无专家数据                                                  ║",
                "║                                                               ║",
            ])
        else:
            # 统计概览
            total = len(experts)
            healthy = sum(1 for e in experts.values() if e.get("status") == "healthy")
            warning = sum(1 for e in experts.values() if e.get("status") == "warning")
            critical = sum(1 for e in experts.values() if e.get("status") == "critical")
            offline = sum(1 for e in experts.values() if e.get("status") == "offline")
            
            lines.extend([
                f"║  专家总数: {total:<3}                                              ║",
                f"║  🟢 健康: {healthy:<3}  🟡 警告: {warning:<3}  🔴 严重: {critical:<3}  ⚪ 离线: {offline:<3}     ║",
                "║                                                               ║",
                "╠═══════════════════════════════════════════════════════════════╣",
                "║  专家详情                                                     ║",
                "╠═══════════════════════════════════════════════════════════════╣",
                "║                                                               ║",
            ])
            
            # 专家列表
            for expert_id, record in sorted(experts.items(), 
                                              key=lambda x: x[1].get("health_score", 0),
                                              reverse=True):
                status = record.get("status", "unknown")
                icon = self.STATUS_ICONS.get(status, "❓")
                name = record.get("expert_name", expert_id)
                score = record.get("health_score", 0)
                
                # 截断名称
                name_display = name[:12] + "..." if len(name) > 15 else name
                
                lines.append(f"║  {icon} {name_display:<15}  分数: {score:>5.1f}  状态: {self.STATUS_LABELS.get(status, status):<6}      ║")
                
                # 显示关键指标
                metrics = record.get("metrics", {})
                if metrics:
                    metric_parts = []
                    for metric_name, metric_data in metrics.items():
                        m_status = metric_data.get("status", "unknown")
                        m_icon = self.STATUS_ICONS.get(m_status, "")
                        metric_parts.append(f"{metric_name[:3]}:{m_icon}")
                    
                    if metric_parts:
                        metrics_str = " | ".join(metric_parts)
                        lines.append(f"║      指标: {metrics_str:<45} ║")
                
                lines.append("║                                                               ║")
        
        lines.extend([
            "╚═══════════════════════════════════════════════════════════════╝",
            ""
        ])
        
        return "\n".join(lines)
    
    def generate_markdown_report(self, output_file: str = None) -> str:
        """生成Markdown格式报告"""
        if not self.state_file.exists():
            return "# 健康监控报告\n\n暂无数据"
        
        try:
            with open(self.state_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            return f"# 健康监控报告\n\n读取失败: {e}"
        
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        experts = data.get("experts", {})
        
        lines = [
            "# 🤖 果仁Agent专家健康监控报告",
            "",
            f"**生成时间**: {now}",
            f"**数据来源**: `{self.state_file}`",
            "",
            "## 📊 总体概览",
            ""
        ]
        
        if experts:
            total = len(experts)
            healthy = sum(1 for e in experts.values() if e.get("status") == "healthy")
            warning = sum(1 for e in experts.values() if e.get("status") == "warning")
            critical = sum(1 for e in experts.values() if e.get("status") == "critical")
            offline = sum(1 for e in experts.values() if e.get("status") == "offline")
            
            avg_score = sum(e.get("health_score", 0) for e in experts.values()) / total if total > 0 else 0
            
            lines.extend([
                f"- **专家总数**: {total}",
                f"- **平均健康分数**: {avg_score:.1f}/100",
                "",
                "### 状态分布",
                "",
                f"| 状态 | 数量 | 占比 |",
                f"|------|------|------|",
                f"| 🟢 健康 | {healthy} | {healthy/total*100:.1f}% |",
                f"| 🟡 警告 | {warning} | {warning/total*100:.1f}% |",
                f"| 🔴 严重 | {critical} | {critical/total*100:.1f}% |",
                f"| ⚪ 离线 | {offline} | {offline/total*100:.1f}% |",
                ""
            ])
            
            # 专家详情表格
            lines.extend([
                "## 👤 专家详情",
                "",
                "| 专家 | 状态 | 分数 | 最后活跃 | 告警数 |",
                "|------|------|------|----------|--------|"
            ])
            
            for expert_id, record in sorted(experts.items(), 
                                              key=lambda x: x[1].get("health_score", 0),
                                              reverse=True):
                name = record.get("expert_name", expert_id)
                status = record.get("status", "unknown")
                score = record.get("health_score", 0)
                last_active = record.get("last_active", "N/A")
                alerts = len(record.get("alerts", []))
                
                status_emoji = self.STATUS_ICONS.get(status, "❓")
                
                lines.append(f"| {name} | {status_emoji} {status} | {score:.1f} | {last_active[:16]} | {alerts} |")
            
            lines.append("")
            
            # 详细指标
            lines.extend([
                "## 📈 详细指标",
                ""
            ])
            
            for expert_id, record in experts.items():
                name = record.get("expert_name", expert_id)
                lines.extend([
                    f"### {name}",
                    "",
                    "| 指标 | 当前值 | 状态 |",
                    "|------|--------|------|"
                ])
                
                metrics = record.get("metrics", {})
                for metric_name, metric_data in metrics.items():
                    value = metric_data.get("current_value", 0)
                    m_status = metric_data.get("status", "unknown")
                    m_icon = self.STATUS_ICONS.get(m_status, "")
                    lines.append(f"| {metric_name} | {value:.2f} | {m_icon} {m_status} |")
                
                lines.append("")
                
                # 最近告警
                alerts = record.get("alerts", [])
                if alerts:
                    lines.extend([
                        "**最近告警**:",
                        ""
                    ])
                    for alert in alerts[-3:]:  # 最近3条
                        msg = alert.get("message", "")
                        lines.append(f"- {msg}")
                    lines.append("")
        else:
            lines.append("暂无专家数据")
        
        lines.extend([
            "---",
            "",
            "_自动生成的健康监控报告_",
            ""
        ])
        
        report = "\n".join(lines)
        
        if output_file:
            Path(output_file).parent.mkdir(parents=True, exist_ok=True)
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(report)
        
        return report
    
    def get_summary(self) -> Dict:
        """获取摘要信息"""
        if not self.state_file.exists():
            return {"error": "状态文件不存在"}
        
        try:
            with open(self.state_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            return {"error": str(e)}
        
        experts = data.get("experts", {})
        total = len(experts)
        
        if total == 0:
            return {"message": "暂无专家数据"}
        
        healthy = sum(1 for e in experts.values() if e.get("status") == "healthy")
        warning = sum(1 for e in experts.values() if e.get("status") == "warning")
        critical = sum(1 for e in experts.values() if e.get("status") == "critical")
        offline = sum(1 for e in experts.values() if e.get("status") == "offline")
        
        avg_score = sum(e.get("health_score", 0) for e in experts.values()) / total
        
        # 找出分数最低的专家
        lowest_expert = min(experts.items(), key=lambda x: x[1].get("health_score", 100))
        
        return {
            "total_experts": total,
            "healthy": healthy,
            "warning": warning,
            "critical": critical,
            "offline": offline,
            "average_health_score": round(avg_score, 2),
            "lowest_health_expert": {
                "name": lowest_expert[1].get("expert_name", lowest_expert[0]),
                "score": lowest_expert[1].get("health_score", 0)
            },
            "updated_at": data.get("updated_at")
        }
    
    def display(self):
        """在控制台显示Dashboard"""
        print(self.generate_console_output())


# 便捷函数
def show_dashboard():
    """显示Dashboard"""
    dashboard = HealthDashboard()
    dashboard.display()


def generate_report(output_file: str = None) -> str:
    """生成报告"""
    dashboard = HealthDashboard()
    return dashboard.generate_markdown_report(output_file)


def get_summary() -> Dict:
    """获取摘要"""
    dashboard = HealthDashboard()
    return dashboard.get_summary()
