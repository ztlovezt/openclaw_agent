#!/usr/bin/env python3
"""
子Agent会话管理器

封装 sessions_spawn 调用，实现：
1. 子Agent会话创建
2. 任务分发与监控
3. 结果收集与汇总
"""

import json
import asyncio
from typing import List, Dict, Optional
from datetime import datetime
from dataclasses import dataclass, asdict
from task_router import AgentType, TaskType, AgentRouter


@dataclass
class SubAgentTask:
    """子Agent任务定义"""
    task_id: str
    agent_type: AgentType
    task_type: TaskType
    content: str
    urls: List[str]
    priority: str
    status: str  # pending/running/completed/failed
    result: Optional[str] = None
    error: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    
    def to_dict(self) -> Dict:
        return {
            **asdict(self),
            "agent_type": self.agent_type.value,
            "task_type": self.task_type.value,
        }


class SubAgentManager:
    """子Agent管理器"""
    
    def __init__(self):
        self.tasks: Dict[str, SubAgentTask] = {}
        self.agent_configs = self._load_agent_configs()
    
    def _load_agent_configs(self) -> Dict:
        """加载子Agent配置"""
        return {
            AgentType.ZHU_WANG: {
                "agent_id": "zhu_wang",
                "model": "kimi-coding/k2p5",
                "runtime": "subagent",
                "timeout": 300,
                "attachments": [
                    {
                        "path": "agents/蛛网/AGENTS.md",
                        "mountPath": "AGENTS.md"
                    },
                    {
                        "path": "agents/蛛网/IDENTITY.md", 
                        "mountPath": "IDENTITY.md"
                    },
                    {
                        "path": "agents/蛛网/SOUL.md",
                        "mountPath": "SOUL.md"
                    },
                    {
                        "path": "agents/蛛网/TOOLS.md",
                        "mountPath": "TOOLS.md"
                    },
                    {
                        "path": "agents/蛛网/USER.md",
                        "mountPath": "USER.md"
                    }
                ]
            },
            AgentType.MA_JIANG: {
                "agent_id": "ma_jiang",
                "model": "kimi-coding/k2p5",
                "runtime": "subagent",
                "timeout": 300,
                "attachments": [
                    {"path": "agents/码匠/AGENTS.md", "mountPath": "AGENTS.md"},
                    {"path": "agents/码匠/IDENTITY.md", "mountPath": "IDENTITY.md"},
                    {"path": "agents/码匠/SOUL.md", "mountPath": "SOUL.md"},
                    {"path": "agents/码匠/TOOLS.md", "mountPath": "TOOLS.md"},
                    {"path": "agents/码匠/USER.md", "mountPath": "USER.md"}
                ]
            },
            AgentType.LING_GAN: {
                "agent_id": "ling_gan",
                "model": "kimi-coding/k2p5",
                "runtime": "subagent",
                "timeout": 300,
                "attachments": [
                    {"path": "agents/灵感/AGENTS.md", "mountPath": "AGENTS.md"},
                    {"path": "agents/灵感/IDENTITY.md", "mountPath": "IDENTITY.md"},
                    {"path": "agents/灵感/SOUL.md", "mountPath": "SOUL.md"},
                    {"path": "agents/灵感/TOOLS.md", "mountPath": "TOOLS.md"},
                    {"path": "agents/灵感/USER.md", "mountPath": "USER.md"}
                ]
            }
        }
    
    async def spawn_agent(self, task: SubAgentTask) -> str:
        """
        创建子Agent会话并分配任务
        
        Returns:
            session_key: 子会话标识
        """
        config = self.agent_configs.get(task.agent_type)
        if not config:
            raise ValueError(f"未知的Agent类型: {task.agent_type}")
        
        # 构建任务提示词
        task_prompt = self._build_task_prompt(task)
        
        # 构建启动参数
        spawn_params = {
            "agentId": config["agent_id"],
            "task": task_prompt,
            "mode": "session",  # 持久会话
            "runtime": config["runtime"],
            "model": config["model"],
            "timeoutSeconds": config["timeout"],
            "attachments": config["attachments"],
            "label": f"{task.agent_type.value}-{task.task_id}",
            "cleanup": "keep"  # 保留会话以便查询结果
        }
        
        # 这里应该调用实际的 sessions_spawn API
        # 由于无法直接调用，返回模拟的session_key
        session_key = f"session_{task.agent_type.value}_{task.task_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        # 更新任务状态
        task.status = "running"
        task.start_time = datetime.now().isoformat()
        self.tasks[task.task_id] = task
        
        print(f"[SubAgentManager] 已创建子Agent会话: {session_key}")
        print(f"  Agent: {task.agent_type.value}")
        print(f"  任务: {task.task_type.value}")
        
        return session_key
    
    def _build_task_prompt(self, task: SubAgentTask) -> str:
        """构建任务提示词"""
        base_prompt = f"""# 任务指令

你是一个专业的{task.agent_type.value}，请根据以下要求完成任务。

## 任务详情
- 任务类型: {task.task_type.value}
- 优先级: {task.priority}
- 任务内容: {task.content}
"""
        
        if task.urls:
            base_prompt += f"\n## 相关链接\n"
            for i, url in enumerate(task.urls, 1):
                base_prompt += f"{i}. {url}\n"
        
        base_prompt += """
## 执行要求
1. 请仔细阅读你的 AGENTS.md 工作指南
2. 按照标准流程执行任务
3. 遇到问题及时汇报
4. 完成后输出结构化报告

## 输出格式
请使用以下模板输出结果：

### 执行摘要
- 状态: 成功/部分成功/失败
- 关键产出: xxx

### 详细结果
[详细内容]

### 遇到的问题
[如有]

### 下一步建议
[如有]
"""
        return base_prompt
    
    async def wait_for_result(self, task_id: str, timeout: int = 300) -> SubAgentTask:
        """
        等待子Agent任务完成
        
        实际实现中应该：
        1. 定期轮询子会话状态
        2. 或等待子会话完成通知
        3. 超时处理
        """
        # 模拟等待
        await asyncio.sleep(1)
        
        task = self.tasks.get(task_id)
        if task:
            task.status = "completed"
            task.end_time = datetime.now().isoformat()
            task.result = f"[模拟结果] {task.agent_type.value} 已完成任务"
        
        return task
    
    async def dispatch_batch(
        self, 
        message: str, 
        urls: List[str] = None
    ) -> List[SubAgentTask]:
        """
        批量分发任务
        
        例如：彤哥发送5个视频链接，创建5个并行的蛛网任务
        """
        urls = urls or []
        tasks = []
        
        # 如果有多URL，为每个URL创建独立任务
        if len(urls) > 1:
            for i, url in enumerate(urls):
                task = SubAgentTask(
                    task_id=f"batch_{i}_{datetime.now().strftime('%Y%m%d%H%M%S')}",
                    agent_type=AgentType.ZHU_WANG,
                    task_type=TaskType.WEB_FETCH,
                    content=f"分析链接内容: {url}",
                    urls=[url],
                    priority="P1",
                    status="pending"
                )
                tasks.append(task)
        else:
            # 单任务
            route_result = AgentRouter.route(message)
            task = SubAgentTask(
                task_id=f"single_{datetime.now().strftime('%Y%m%d%H%M%S')}",
                agent_type=route_result["agent_type"],
                task_type=route_result["task_type"],
                content=message,
                urls=urls or route_result["urls"],
                priority=route_result["priority"],
                status="pending"
            )
            tasks.append(task)
        
        # 并行启动所有任务
        spawn_tasks = [self.spawn_agent(task) for task in tasks]
        await asyncio.gather(*spawn_tasks, return_exceptions=True)
        
        return tasks
    
    def get_task_status(self, task_id: str) -> Optional[Dict]:
        """获取任务状态"""
        task = self.tasks.get(task_id)
        if task:
            return task.to_dict()
        return None
    
    def get_all_tasks(self) -> List[Dict]:
        """获取所有任务状态"""
        return [task.to_dict() for task in self.tasks.values()]


class ResultAggregator:
    """结果汇总器"""
    
    @staticmethod
    def aggregate(tasks: List[SubAgentTask]) -> str:
        """
        汇总多个子Agent的执行结果
        
        例如：汇总5个视频的分析报告
        """
        completed = [t for t in tasks if t.status == "completed"]
        failed = [t for t in tasks if t.status == "failed"]
        
        report = f"""# 任务执行汇总报告

## 执行概况
- 总任务数: {len(tasks)}
- 成功: {len(completed)}
- 失败: {len(failed)}

## 详细结果

"""
        
        for i, task in enumerate(tasks, 1):
            agent_name = task.agent_type.value
            status_emoji = "✅" if task.status == "completed" else "❌"
            
            report += f"""### {i}. {agent_name} - {status_emoji} {task.status}
- 任务类型: {task.task_type.value}
- 优先级: {task.priority}
- 耗时: {task.start_time} ~ {task.end_time}

**执行结果:**
{task.result or "无结果"}

---

"""
        
        if failed:
            report += """## 失败任务
"""
            for task in failed:
                report += f"- {task.agent_type.value}: {task.error}\n"
        
        report += """
## 综合建议
基于以上执行结果，建议：
1. [根据结果生成建议]
2. [下一步行动]
"""
        
        return report


# 使用示例
async def main():
    """测试用例"""
    manager = SubAgentManager()
    
    # 测试单任务
    print("=== 测试单任务 ===")
    message = "分析这个视频 https://www.bilibili.com/video/BVxxxxx"
    route_result = AgentRouter.route(message)
    
    task = SubAgentTask(
        task_id=f"test_{datetime.now().strftime('%Y%m%d%H%M%S')}",
        agent_type=route_result["agent_type"],
        task_type=route_result["task_type"],
        content=message,
        urls=route_result["urls"],
        priority=route_result["priority"],
        status="pending"
    )
    
    session_key = await manager.spawn_agent(task)
    completed_task = await manager.wait_for_result(task.task_id)
    
    print(f"\n任务完成: {completed_task.status}")
    print(f"结果: {completed_task.result}")
    
    # 测试批量任务
    print("\n=== 测试批量任务 ===")
    urls = [
        "https://www.bilibili.com/video/BV1",
        "https://www.bilibili.com/video/BV2",
        "https://www.bilibili.com/video/BV3"
    ]
    
    batch_tasks = await manager.dispatch_batch("批量分析视频", urls)
    
    # 等待所有任务完成
    await asyncio.gather(*[
        manager.wait_for_result(task.task_id) 
        for task in batch_tasks
    ])
    
    # 汇总结果
    report = ResultAggregator.aggregate(batch_tasks)
    print("\n" + report)


if __name__ == "__main__":
    asyncio.run(main())
