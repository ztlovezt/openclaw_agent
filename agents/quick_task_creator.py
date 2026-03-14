#!/usr/bin/env python3
"""
快速任务创建器 - Quick Task Creator
用于演示快速创建和分配任务到子Agent
"""

import json
import uuid
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
from pathlib import Path


@dataclass
class QuickTask:
    """快速任务定义"""
    id: str
    title: str
    content: str
    agent_type: str  # zhuwang/majiang/linggan
    agent_name: str
    task_type: str
    priority: str  # P0/P1/P2/P3
    status: str  # pending/running/completed/failed
    created_at: str
    estimated_minutes: int
    urls: List[str]
    tags: List[str]
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    def to_markdown(self) -> str:
        """转换为Markdown格式的任务卡片"""
        priority_emoji = {
            "P0": "🚨", "P1": "🔴", "P2": "🟡", "P3": "🟢"
        }.get(self.priority, "⚪")
        
        status_emoji = {
            "pending": "⏳", "running": "🔄", 
            "completed": "✅", "failed": "❌"
        }.get(self.status, "⚪")
        
        return f"""## {priority_emoji} {self.title}

**任务ID**: `{self.id}`
**负责Agent**: {self.agent_name}
**任务类型**: {self.task_type}
**优先级**: {self.priority}
**状态**: {status_emoji} {self.status}
**预计耗时**: {self.estimated_minutes}分钟
**创建时间**: {self.created_at}

### 📋 任务内容
{self.content}

### 🔗 相关链接
{"\n".join(f"- {url}" for url in self.urls) if self.urls else "无"}

### 🏷️ 标签
{', '.join(f'`{tag}`' for tag in self.tags) if self.tags else '无'}

---
"""


class QuickTaskCreator:
    """快速任务创建器"""
    
    # 任务模板库
    TASK_TEMPLATES = {
        "网页分析": {
            "agent": "zhuwang",
            "agent_name": "🕸️ 蛛网",
            "task_type": "网页抓取",
            "estimated_minutes": 10,
            "tags": ["web", "analysis"]
        },
        "视频分析": {
            "agent": "zhuwang", 
            "agent_name": "🕸️ 蛛网",
            "task_type": "视频分析",
            "estimated_minutes": 15,
            "tags": ["video", "analysis"]
        },
        "脚本开发": {
            "agent": "majiang",
            "agent_name": "⚡ 码匠", 
            "task_type": "脚本开发",
            "estimated_minutes": 30,
            "tags": ["code", "script"]
        },
        "Bug修复": {
            "agent": "majiang",
            "agent_name": "⚡ 码匠",
            "task_type": "故障修复", 
            "estimated_minutes": 20,
            "tags": ["bug", "fix"]
        },
        "竞品调研": {
            "agent": "linggan",
            "agent_name": "💡 灵感",
            "task_type": "竞品调研",
            "estimated_minutes": 60,
            "tags": ["research", "competitor"]
        },
        "需求分析": {
            "agent": "linggan",
            "agent_name": "💡 灵感",
            "task_type": "需求分析",
            "estimated_minutes": 45,
            "tags": ["product", "analysis"]
        }
    }
    
    def __init__(self, tasks_file: str = "agents/tasks/quick_tasks.json"):
        self.tasks_file = Path(tasks_file)
        self.tasks_file.parent.mkdir(parents=True, exist_ok=True)
        self.tasks: List[QuickTask] = []
        self._load_tasks()
    
    def _load_tasks(self):
        """加载已有任务"""
        if self.tasks_file.exists():
            try:
                with open(self.tasks_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.tasks = [QuickTask(**t) for t in data.get("tasks", [])]
            except Exception as e:
                print(f"[QuickTask] 加载任务失败: {e}")
    
    def _save_tasks(self):
        """保存任务"""
        data = {
            "updated_at": datetime.now().isoformat(),
            "tasks": [t.to_dict() for t in self.tasks]
        }
        with open(self.tasks_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def create_task(
        self,
        title: str,
        content: str,
        template: str = None,
        agent_type: str = None,
        priority: str = "P2",
        urls: List[str] = None,
        custom_tags: List[str] = None
    ) -> QuickTask:
        """
        快速创建任务
        
        Args:
            title: 任务标题
            content: 任务内容
            template: 使用模板名称 (可选)
            agent_type: 直接指定Agent (可选)
            priority: 优先级 P0/P1/P2/P3
            urls: 相关链接列表
            custom_tags: 自定义标签
        """
        # 使用模板或默认值
        if template and template in self.TASK_TEMPLATES:
            tpl = self.TASK_TEMPLATES[template]
            agent_type = agent_type or tpl["agent"]
            agent_name = tpl["agent_name"]
            task_type = tpl["task_type"]
            estimated = tpl["estimated_minutes"]
            tags = tpl["tags"] + (custom_tags or [])
        else:
            # 自动选择Agent
            agent_type, agent_name = self._auto_select_agent(content)
            task_type = "通用任务"
            estimated = 30
            tags = custom_tags or []
        
        # 创建任务
        task = QuickTask(
            id=f"task_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:4]}",
            title=title,
            content=content,
            agent_type=agent_type,
            agent_name=agent_name,
            task_type=task_type,
            priority=priority,
            status="pending",
            created_at=datetime.now().isoformat(),
            estimated_minutes=estimated,
            urls=urls or [],
            tags=tags
        )
        
        self.tasks.append(task)
        self._save_tasks()
        
        return task
    
    def _auto_select_agent(self, content: str) -> tuple:
        """根据内容自动选择Agent"""
        content_lower = content.lower()
        
        # 蛛网关键词
        if any(kw in content_lower for kw in ["抓取", "分析", "网页", "视频", "链接", "url"]):
            return "zhuwang", "🕸️ 蛛网"
        
        # 码匠关键词
        if any(kw in content_lower for kw in ["脚本", "代码", "修复", "bug", "开发"]):
            return "majiang", "⚡ 码匠"
        
        # 灵感关键词
        if any(kw in content_lower for kw in ["调研", "分析", "需求", "产品", "竞品"]):
            return "linggan", "💡 灵感"
        
        # 默认给奇妙果仁
        return "main", "🧠 奇妙果仁"
    
    def list_tasks(self, status: str = None, agent: str = None) -> List[QuickTask]:
        """列出任务"""
        tasks = self.tasks
        
        if status:
            tasks = [t for t in tasks if t.status == status]
        
        if agent:
            tasks = [t for t in tasks if t.agent_type == agent]
        
        return sorted(tasks, key=lambda t: t.created_at, reverse=True)
    
    def get_task(self, task_id: str) -> Optional[QuickTask]:
        """获取单个任务"""
        for task in self.tasks:
            if task.id == task_id:
                return task
        return None
    
    def update_task_status(self, task_id: str, status: str) -> bool:
        """更新任务状态"""
        task = self.get_task(task_id)
        if task:
            task.status = status
            self._save_tasks()
            return True
        return False
    
    def get_stats(self) -> dict:
        """获取任务统计"""
        total = len(self.tasks)
        pending = len([t for t in self.tasks if t.status == "pending"])
        running = len([t for t in self.tasks if t.status == "running"])
        completed = len([t for t in self.tasks if t.status == "completed"])
        failed = len([t for t in self.tasks if t.status == "failed"])
        
        return {
            "total": total,
            "pending": pending,
            "running": running,
            "completed": completed,
            "failed": failed,
            "by_agent": {
                "zhuwang": len([t for t in self.tasks if t.agent_type == "zhuwang"]),
                "majiang": len([t for t in self.tasks if t.agent_type == "majiang"]),
                "linggan": len([t for t in self.tasks if t.agent_type == "linggan"]),
            }
        }


# 便捷函数
creator = QuickTaskCreator()

def quick_create(title: str, content: str, **kwargs) -> QuickTask:
    """快速创建任务"""
    return creator.create_task(title, content, **kwargs)

def list_all():
    """列出所有任务"""
    return creator.list_tasks()

def get_stats():
    """获取统计"""
    return creator.get_stats()


# 演示
if __name__ == "__main__":
    print("🚀 快速任务创建器演示\n")
    
    # 创建几个示例任务
    tasks = [
        quick_create(
            title="分析OpenClaw架构文档",
            content="读取并分析OpenClaw实战架构文档，提取关键设计点",
            template="网页分析",
            priority="P1"
        ),
        quick_create(
            title="修复健康监控Bug",
            content="修复expert_health_monitor.py中的状态更新问题",
            template="Bug修复",
            priority="P0"
        ),
        quick_create(
            title="竞品主动发现分析",
            content="分析竞品主动任务发现机制，输出融合方案",
            template="竞品调研",
            priority="P2"
        )
    ]
    
    print("✅ 已创建任务:\n")
    for task in tasks:
        print(task.to_markdown())
    
    print("\n📊 任务统计:")
    stats = get_stats()
    print(f"  总计: {stats['total']}")
    print(f"  待处理: {stats['pending']}")
    print(f"  进行中: {stats['running']}")
    print(f"  已完成: {stats['completed']}")
    print(f"\n  按Agent分布:")
    for agent, count in stats['by_agent'].items():
        print(f"    - {agent}: {count}")
