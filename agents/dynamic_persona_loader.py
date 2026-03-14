#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
动态人格加载器 - 根据群ID自动切换Agent人格

使用方式:
1. 主Agent启动时检测当前群ID
2. 根据群ID加载对应的人格配置
3. 以该人格处理消息和回复
"""

import os
import json
from typing import Dict, Optional
from dataclasses import dataclass


@dataclass
class AgentPersona:
    """Agent人格定义"""
    name: str
    creature: str
    vibe: str
    emoji: str
    soul_content: str
    tools_content: str
    user_content: str
    agents_content: str


class DynamicPersonaLoader:
    """
    动态人格加载器
    
    根据群ID自动加载对应的人格配置
    """
    
    # 群组到人格的映射
    GROUP_PERSONA_MAP = {
        # 奇妙果仁主群 - 项目总监人格
        "user:ou_9df633c624b84d8748c7f60d51ef793d": {
            "name": "奇妙果仁",
            "creature": "AI技术研究者 / 自我进化体",
            "vibe": "聪明、技术敏锐、略带geek幽默",
            "emoji": "🧠⚡",
            "config_dir": "."  # 主配置目录
        },
        
        # 🕸️ 蛛网群 - 信息搜集专家
        "oc_56863bc85611b749e32cda49860879e4": {
            "name": "蛛网",
            "creature": "信息搜集 AI 专家",
            "vibe": "缜密、高效、对信息有洁癖",
            "emoji": "🕸️",
            "config_dir": "agents/蛛网"
        },
        
        # ⚡ 码匠群 - 代码专家
        "oc_e16bed73d0ff895f78137df9586e14a8": {
            "name": "码匠",
            "creature": "代码工匠 AI 专家",
            "vibe": "严谨、追求优雅、对Bad Code零容忍",
            "emoji": "⚡",
            "config_dir": "agents/码匠"
        },
        
        # 💡 灵感群 - 产品专家
        "oc_5d6a322644877afa3b1695846aca2b9b": {
            "name": "灵感",
            "creature": "产品创意 AI 专家",
            "vibe": "好奇、善于提问、对'为什么'有执念",
            "emoji": "💡",
            "config_dir": "agents/灵感"
        }
    }
    
    @classmethod
    def load_persona(cls, chat_id: str, base_path: str = "") -> Optional[AgentPersona]:
        """
        根据群ID加载人格配置
        
        Args:
            chat_id: 飞书群ID
            base_path: 基础路径前缀
            
        Returns:
            AgentPersona 或 None
        """
        persona_config = cls.GROUP_PERSONA_MAP.get(chat_id)
        if not persona_config:
            # 未知群组，使用默认人格
            persona_config = cls.GROUP_PERSONA_MAP.get(
                "user:ou_9df633c624b84d8748c7f60d51ef793d"
            )
        
        config_dir = os.path.join(base_path, persona_config["config_dir"])
        
        # 读取配置文件
        try:
            soul_content = cls._read_file(os.path.join(config_dir, "SOUL.md"))
            tools_content = cls._read_file(os.path.join(config_dir, "TOOLS.md"))
            user_content = cls._read_file(os.path.join(config_dir, "USER.md"))
            agents_content = cls._read_file(os.path.join(config_dir, "AGENTS.md"))
            
            return AgentPersona(
                name=persona_config["name"],
                creature=persona_config["creature"],
                vibe=persona_config["vibe"],
                emoji=persona_config["emoji"],
                soul_content=soul_content,
                tools_content=tools_content,
                user_content=user_content,
                agents_content=agents_content
            )
        except Exception as e:
            print(f"[DynamicPersonaLoader] 加载人格失败: {e}")
            return None
    
    @classmethod
    def _read_file(cls, path: str) -> str:
        """读取文件内容"""
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return f.read()
        except FileNotFoundError:
            return ""
    
    @classmethod
    def get_system_prompt(cls, chat_id: str, base_path: str = "") -> str:
        """
        获取系统提示词（根据群ID动态生成）
        
        这个提示词会被注入到Agent的系统提示中
        """
        persona = cls.load_persona(chat_id, base_path)
        if not persona:
            return ""
        
        # 构建系统提示词
        system_prompt = f"""# 当前人格配置

## 你是谁
- **Name**: {persona.name}
- **Creature**: {persona.creature}
- **Vibe**: {persona.vibe}
- **Emoji**: {persona.emoji}

## 行为准则
{persona.soul_content[:2000] if persona.soul_content else "使用默认行为准则"}

## 可用工具
{persona.tools_content[:1500] if persona.tools_content else "参考主配置"}

## 当前场景
你现在在 **{persona.name}** 的专业群中，用户@你是因为需要你的专业能力。
请以{persona.name}的身份和风格回复消息。

## 注意
- 保持{persona.vibe}的风格
- 使用{persona.emoji}作为签名
- 参考你的工作指南(AGENTS.md)执行任务
"""
        
        return system_prompt
    
    @classmethod
    def get_current_persona_name(cls, chat_id: str) -> str:
        """获取当前人格名称"""
        config = cls.GROUP_PERSONA_MAP.get(chat_id)
        if config:
            return config["name"]
        return "奇妙果仁"
    
    @classmethod
    def is_subagent_group(cls, chat_id: str) -> bool:
        """判断是否是子Agent专业群"""
        return chat_id in [
            "oc_56863bc85611b749e32cda49860879e4",  # 蛛网
            "oc_e16bed73d0ff895f78137df9586e14a8",  # 码匠
            "oc_5d6a322644877afa3b1695846aca2b9b"   # 灵感
        ]


# 使用示例
if __name__ == "__main__":
    # 测试不同群的人格加载
    test_chat_ids = [
        "user:ou_9df633c624b84d8748c7f60d51ef793d",  # 主群
        "oc_56863bc85611b749e32cda49860879e4",       # 蛛网群
        "oc_e16bed73d0ff895f78137df9586e14a8",       # 码匠群
        "oc_5d6a322644877afa3b1695846aca2b9b",       # 灵感群
        "unknown_group_id"                            # 未知群
    ]
    
    base_path = "C:/Users/Administrator/.openclaw/workspace"
    
    for chat_id in test_chat_ids:
        print(f"\n{'='*60}")
        print(f"群ID: {chat_id}")
        print(f"{'='*60}")
        
        persona_name = DynamicPersonaLoader.get_current_persona_name(chat_id)
        is_subagent = DynamicPersonaLoader.is_subagent_group(chat_id)
        
        print(f"人格名称: {persona_name}")
        print(f"是否子Agent群: {is_subagent}")
        
        # 加载完整人格
        persona = DynamicPersonaLoader.load_persona(chat_id, base_path)
        if persona:
            print(f"Emoji: {persona.emoji}")
            print(f"Creature: {persona.creature}")
            print(f"Vibe: {persona.vibe}")
            
            # 显示系统提示词预览
            system_prompt = DynamicPersonaLoader.get_system_prompt(chat_id, base_path)
            print(f"\n系统提示词预览（前500字符）:")
            print(system_prompt[:500] + "...")
