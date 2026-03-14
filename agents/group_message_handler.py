#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
群人格切换与任务转发系统

实现方案: B+A+B
- B: 显示子Agent名称
- A: 奇妙果仁在子Agent群发消息启动任务（可见）
- B: 同时通知主群和子Agent群
"""

import json
from typing import Dict, Optional, List
from dataclasses import dataclass
from datetime import datetime


@dataclass
class GroupConfig:
    """群组配置"""
    chat_id: str
    name: str
    persona: str
    emoji: str
    display_name: str  # Bot显示名称


class GroupPersonaManager:
    """群人格管理器"""
    
    # 群组配置映射
    GROUP_CONFIGS = {
        # 奇妙果仁主群
        "user:ou_9df633c624b84d8748c7f60d51ef793d": GroupConfig(
            chat_id="user:ou_9df633c624b84d8748c7f60d51ef793d",
            name="奇妙果仁主群",
            persona="奇妙果仁",
            emoji="🧠⚡",
            display_name="奇妙果仁"
        ),
        
        # 🕸️ 蛛网群
        "oc_56863bc85611b749e32cda49860879e4": GroupConfig(
            chat_id="oc_56863bc85611b749e32cda49860879e4",
            name="🕸️ 蛛网 - 信息搜集专家",
            persona="蛛网",
            emoji="🕸️",
            display_name="🕸️ 蛛网"
        ),
        
        # ⚡ 码匠群
        "oc_e16bed73d0ff895f78137df9586e14a8": GroupConfig(
            chat_id="oc_e16bed73d0ff895f78137df9586e14a8",
            name="⚡ 码匠 - 代码开发专家",
            persona="码匠",
            emoji="⚡",
            display_name="⚡ 码匠"
        ),
        
        # 💡 灵感群
        "oc_5d6a322644877afa3b1695846aca2b9b": GroupConfig(
            chat_id="oc_5d6a322644877afa3b1695846aca2b9b",
            name="💡 灵感 - 产品创意专家",
            persona="灵感",
            emoji="💡",
            display_name="💡 灵感"
        )
    }
    
    @classmethod
    def get_group_config(cls, chat_id: str) -> Optional[GroupConfig]:
        """获取群组配置"""
        return cls.GROUP_CONFIGS.get(chat_id)
    
    @classmethod
    def get_display_name(cls, chat_id: str) -> str:
        """获取Bot显示名称"""
        config = cls.GROUP_CONFIGS.get(chat_id)
        if config:
            return config.display_name
        return "奇妙果仁"
    
    @classmethod
    def get_persona(cls, chat_id: str) -> str:
        """获取人格名称"""
        config = cls.GROUP_CONFIGS.get(chat_id)
        if config:
            return config.persona
        return "奇妙果仁"
    
    @classmethod
    def get_emoji(cls, chat_id: str) -> str:
        """获取Emoji"""
        config = cls.GROUP_CONFIGS.get(chat_id)
        if config:
            return config.emoji
        return "🧠⚡"
    
    @classmethod
    def is_main_group(cls, chat_id: str) -> bool:
        """是否是主群"""
        return chat_id == "user:ou_9df633c624b84d8748c7f60d51ef793d"
    
    @classmethod
    def is_subagent_group(cls, chat_id: str) -> bool:
        """是否是子Agent群"""
        return chat_id in [
            "oc_56863bc85611b749e32cda49860879e4",
            "oc_e16bed73d0ff895f78137df9586e14a8",
            "oc_5d6a322644877afa3b1695846aca2b9b"
        ]
    
    @classmethod
    def get_target_group_for_task(cls, task_type: str) -> Optional[str]:
        """
        根据任务类型获取目标群组
        
        Returns:
            目标群ID
        """
        task_group_map = {
            "web_fetch": "oc_56863bc85611b749e32cda49860879e4",      # 蛛网
            "video_analysis": "oc_56863bc85611b749e32cda49860879e4",  # 蛛网
            "batch_fetch": "oc_56863bc85611b749e32cda49860879e4",    # 蛛网
            "code_script": "oc_e16bed73d0ff895f78137df9586e14a8",    # 码匠
            "code_review": "oc_e16bed73d0ff895f78137df9586e14a8",    # 码匠
            "bug_fix": "oc_e16bed73d0ff895f78137df9586e14a8",        # 码匠
            "requirement_analysis": "oc_5d6a322644877afa3b1695846aca2b9b",  # 灵感
            "competitor_research": "oc_5d6a322644877afa3b1695846aca2b9b",   # 灵感
            "product_idea": "oc_5d6a322644877afa3b1695846aca2b9b"          # 灵感
        }
        return task_group_map.get(task_type)


class TaskForwarder:
    """任务转发器"""
    
    @staticmethod
    def create_forward_message(
        original_message: str,
        sender: str,
        task_type: str,
        target_group: str
    ) -> str:
        """
        创建转发到子Agent群的消息
        
        Args:
            original_message: 原始消息
            sender: 发送者
            task_type: 任务类型
            target_group: 目标群组
            
        Returns:
            转发消息内容
        """
        target_config = GroupPersonaManager.get_group_config(target_group)
        target_name = target_config.name if target_config else "未知群组"
        
        forward_msg = f"""📋 **任务转发通知**

来自: {sender}
任务类型: {task_type}
目标群组: {target_name}

---

**原始消息:**
{original_message}

---

🤖 奇妙果仁已将此任务转发到对应的专业群处理。
"""
        return forward_msg
    
    @staticmethod
    def create_completion_notification(
        task_id: str,
        task_type: str,
        source_group: str,
        result_summary: str
    ) -> Dict[str, str]:
        """
        创建任务完成通知
        
        Returns:
            {"main_group": "主群通知内容", "subagent_group": "子Agent群通知内容"}
        """
        # 主群通知
        main_notification = f"""✅ **任务完成通知**

任务ID: {task_id}
任务类型: {task_type}

{result_summary}

---
_🧠⚡ 奇妙果仁_
"""
        
        # 子Agent群通知
        subagent_notification = f"""✅ **任务执行完成**

任务ID: {task_id}
状态: 已完成

{result_summary}

---
_{GroupPersonaManager.get_emoji(source_group)} {GroupPersonaManager.get_persona(source_group)}_
"""
        
        return {
            "main_group": main_notification,
            "subagent_group": subagent_notification
        }


class GroupMessageHandler:
    """群消息处理器"""
    
    def __init__(self):
        self.task_forwarder = TaskForwarder()
    
    async def handle_message(
        self,
        message: str,
        chat_id: str,
        sender: str = "彤哥",
        message_type: str = "text"
    ) -> Dict:
        """
        处理群消息
        
        Returns:
            {
                "action": "reply_directly" | "forward_to_subagent" | "handle_as_subagent",
                "content": str,
                "target_group": Optional[str],
                "forward_message": Optional[str],
                "display_name": str
            }
        """
        # 获取当前群配置
        group_config = GroupPersonaManager.get_group_config(chat_id)
        display_name = group_config.display_name if group_config else "奇妙果仁"
        
        # 判断场景
        if GroupPersonaManager.is_main_group(chat_id):
            # 主群场景 - 需要分析任务并转发
            return await self._handle_main_group(message, sender, chat_id)
        
        elif GroupPersonaManager.is_subagent_group(chat_id):
            # 子Agent群场景 - 直接以对应人格处理
            return await self._handle_subagent_group(message, sender, chat_id)
        
        else:
            # 未知群组 - 使用默认人格
            return {
                "action": "reply_directly",
                "content": message,
                "display_name": "奇妙果仁",
                "persona": "奇妙果仁"
            }
    
    async def _handle_main_group(
        self,
        message: str,
        sender: str,
        chat_id: str
    ) -> Dict:
        """处理主群消息"""
        # 这里应该调用任务路由系统分析任务类型
        # 简化版：根据关键词判断
        
        task_type = self._classify_task(message)
        target_group = GroupPersonaManager.get_target_group_for_task(task_type)
        
        if target_group:
            # 需要转发到子Agent群
            forward_msg = self.task_forwarder.create_forward_message(
                original_message=message,
                sender=sender,
                task_type=task_type,
                target_group=target_group
            )
            
            return {
                "action": "forward_to_subagent",
                "content": f"已将任务转发到专业群处理...",
                "target_group": target_group,
                "forward_message": forward_msg,
                "display_name": "奇妙果仁",
                "persona": "奇妙果仁"
            }
        else:
            # 无需转发，直接处理
            return {
                "action": "reply_directly",
                "content": message,
                "display_name": "奇妙果仁",
                "persona": "奇妙果仁"
            }
    
    async def _handle_subagent_group(
        self,
        message: str,
        sender: str,
        chat_id: str
    ) -> Dict:
        """处理子Agent群消息"""
        # 获取当前群的人格配置
        persona = GroupPersonaManager.get_persona(chat_id)
        display_name = GroupPersonaManager.get_display_name(chat_id)
        emoji = GroupPersonaManager.get_emoji(chat_id)
        
        # 以对应人格处理任务
        return {
            "action": "handle_as_subagent",
            "content": message,
            "display_name": display_name,
            "persona": persona,
            "emoji": emoji
        }
    
    def _classify_task(self, message: str) -> str:
        """
        简化版任务分类
        实际应该调用 task_router.py
        """
        message_lower = message.lower()
        
        # 代码相关
        if any(kw in message_lower for kw in ["脚本", "代码", "bug", "修复", "程序"]):
            return "code_script"
        
        # 产品相关
        if any(kw in message_lower for kw in ["竞品", "调研", "需求", "产品"]):
            return "competitor_research"
        
        # 默认：信息搜集
        return "web_fetch"


# 使用示例
async def test_handler():
    """测试处理器"""
    handler = GroupMessageHandler()
    
    # 测试场景1: 主群分发任务
    print("=" * 60)
    print("测试1: 主群分发任务")
    print("=" * 60)
    
    result = await handler.handle_message(
        message="分析这个视频 https://www.bilibili.com/video/BVxxxxx",
        chat_id="user:ou_9df633c624b84d8748c7f60d51ef793d",
        sender="彤哥"
    )
    
    print(f"动作: {result['action']}")
    print(f"显示名称: {result['display_name']}")
    print(f"目标群组: {result.get('target_group', 'N/A')}")
    print(f"转发消息:\n{result.get('forward_message', 'N/A')[:200]}...")
    
    # 测试场景2: 子Agent群直接处理
    print("\n" + "=" * 60)
    print("测试2: 子Agent群直接处理")
    print("=" * 60)
    
    result = await handler.handle_message(
        message="抓取这个网站 https://example.com",
        chat_id="oc_56863bc85611b749e32cda49860879e4",
        sender="彤哥"
    )
    
    print(f"动作: {result['action']}")
    print(f"显示名称: {result['display_name']}")
    print(f"人格: {result['persona']}")
    print(f"Emoji: {result.get('emoji', 'N/A')}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(test_handler())
