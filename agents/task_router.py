#!/usr/bin/env python3
"""
任务分发系统 - 奇妙果仁子Agent调度中心

负责：
1. 任务识别与分类
2. 子Agent选择与分发
3. 结果汇总与报告
"""

import re
import json
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from enum import Enum


class AgentType(Enum):
    """子Agent类型"""
    ZHU_WANG = "蛛网"      # 🕸️ Web爬虫专家
    MA_JIANG = "码匠"      # ⚡ 代码专家
    LING_GAN = "灵感"      # 💡 产品专家
    UNKNOWN = "unknown"


class TaskType(Enum):
    """任务类型"""
    WEB_FETCH = "网页抓取"           # 网页内容提取
    VIDEO_ANALYSIS = "视频分析"       # 视频转录分析
    BATCH_FETCH = "批量抓取"          # 多链接批量处理
    CODE_SCRIPT = "脚本开发"          # 自动化脚本编写
    CODE_REVIEW = "代码审查"          # 代码质量检查
    BUG_FIX = "故障修复"              # Bug诊断修复
    REQUIREMENT_ANALYSIS = "需求分析" # 产品需求分析
    COMPETITOR_RESEARCH = "竞品调研"  # 竞品分析
    PRODUCT_IDEA = "产品创意"         # 产品概念设计
    UNKNOWN = "未知类型"


@dataclass
class Task:
    """任务定义"""
    id: str
    content: str
    task_type: TaskType
    agent_type: AgentType
    urls: List[str]
    priority: str  # P0/P1/P2
    estimated_time: str  # 预计耗时
    context: Dict  # 额外上下文


class TaskClassifier:
    """任务识别与分类器"""
    
    # 关键词映射表
    KEYWORD_MAP = {
        # 蛛网 - Web爬虫专家
        AgentType.ZHU_WANG: {
            "keywords": [
                "抓取", "分析", "网页", "链接", "URL", "文章", "视频",
                "下载", "提取", "内容", "信息", "搜索", "调研",
                "公众号", "B站", "YouTube", "小红书", "Twitter",
                "转录", "字幕", "批量"
            ],
            "patterns": [
                r"https?://\S+",  # URL 链接
                r"分析.*(文章|视频|网页)",
                r"抓取.*(链接|内容)",
                r"(B站|bilibili|YouTube|公众号).*分析",
            ]
        },
        # 码匠 - 代码专家
        AgentType.MA_JIANG: {
            "keywords": [
                "脚本", "代码", "程序", "编写", "开发", "修复", "调试",
                "Bug", "报错", "错误", "异常", "优化", "重构",
                "Python", "Bash", "PowerShell", "Git", "审查",
                "自动化", "工具", "性能", "问题"
            ],
            "patterns": [
                r"写.*(脚本|代码|程序)",
                r"修复.*(Bug|错误|问题)",
                r"(审查|检查).*代码",
                r"优化.*(性能|代码)",
            ]
        },
        # 灵感 - 产品专家
        AgentType.LING_GAN: {
            "keywords": [
                "需求", "产品", "分析", "调研", "竞品", "用户",
                "痛点", "场景", "方案", "建议", "策略", "设计",
                "可行性", "值得", "怎么做", "增长", "定位"
            ],
            "patterns": [
                r"(需求|产品).*分析",
                r"竞品.*(调研|分析)",
                r"(值得|可以).*做",
                r"怎么.*(增长|推广)",
                r"用户.*(痛点|需求)",
            ]
        }
    }
    
    @classmethod
    def classify(cls, message: str) -> Tuple[AgentType, TaskType, float]:
        """
        分类任务
        
        Returns:
            (AgentType, TaskType, confidence_score)
        """
        message_lower = message.lower()
        scores = {}
        
        # 计算每个Agent的匹配分数
        for agent_type, config in cls.KEYWORD_MAP.items():
            score = 0
            
            # 关键词匹配
            for keyword in config["keywords"]:
                if keyword.lower() in message_lower:
                    score += 1
            
            # 正则模式匹配
            for pattern in config["patterns"]:
                if re.search(pattern, message, re.IGNORECASE):
                    score += 2
            
            scores[agent_type] = score
        
        # 找出最高分
        best_agent = max(scores, key=scores.get)
        confidence = scores[best_agent] / max(sum(scores.values()), 1)
        
        # 判断任务类型
        task_type = cls._determine_task_type(message, best_agent)
        
        return best_agent, task_type, confidence
    
    @classmethod
    def _determine_task_type(cls, message: str, agent_type: AgentType) -> TaskType:
        """确定具体任务类型"""
        message_lower = message.lower()
        
        if agent_type == AgentType.ZHU_WANG:
            if "批量" in message or len(re.findall(r"https?://", message)) > 1:
                return TaskType.BATCH_FETCH
            elif any(word in message_lower for word in ["视频", "b站", "youtube", "转录"]):
                return TaskType.VIDEO_ANALYSIS
            else:
                return TaskType.WEB_FETCH
                
        elif agent_type == AgentType.MA_JIANG:
            if any(word in message_lower for word in ["修复", "bug", "错误", "报错"]):
                return TaskType.BUG_FIX
            elif any(word in message_lower for word in ["审查", "检查", "review"]):
                return TaskType.CODE_REVIEW
            else:
                return TaskType.CODE_SCRIPT
                
        elif agent_type == AgentType.LING_GAN:
            if any(word in message_lower for word in ["竞品", "对手", "对比"]):
                return TaskType.COMPETITOR_RESEARCH
            elif any(word in message_lower for word in ["需求", "痛点", "用户"]):
                return TaskType.REQUIREMENT_ANALYSIS
            else:
                return TaskType.PRODUCT_IDEA
        
        return TaskType.UNKNOWN
    
    @classmethod
    def extract_urls(cls, message: str) -> List[str]:
        """提取消息中的URL"""
        url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
        return re.findall(url_pattern, message)
    
    @classmethod
    def determine_priority(cls, message: str) -> str:
        """确定任务优先级"""
        if any(word in message for word in ["紧急", "URGENT", "P0"]):
            return "P0"
        elif any(word in message for word in ["重要", "优先", "P1"]):
            return "P1"
        else:
            return "P2"


class AgentRouter:
    """Agent路由分发器"""
    
    AGENT_CONFIG = {
        AgentType.ZHU_WANG: {
            "name": "🕸️ 蛛网",
            "description": "Web爬虫专家 - 擅长网页抓取、视频转录、信息搜集",
            "skills": ["网页抓取", "视频分析", "批量处理", "数据提取"],
            "max_parallel": 5,  # 最大并行任务数
        },
        AgentType.MA_JIANG: {
            "name": "⚡ 码匠", 
            "description": "代码专家 - 擅长脚本开发、代码审查、故障修复",
            "skills": ["脚本编写", "代码审查", "Bug修复", "性能优化"],
            "max_parallel": 3,
        },
        AgentType.LING_GAN: {
            "name": "💡 灵感",
            "description": "产品专家 - 擅长需求分析、竞品调研、产品创意",
            "skills": ["需求分析", "竞品调研", "产品策略", "增长建议"],
            "max_parallel": 2,
        }
    }
    
    @classmethod
    def route(cls, message: str, context: Dict = None) -> Dict:
        """
        路由任务到合适的Agent
        
        Returns:
            {
                "agent_type": AgentType,
                "task_type": TaskType,
                "confidence": float,
                "urls": List[str],
                "priority": str,
                "recommendation": str,
                "agent_config": Dict
            }
        """
        # 分类任务
        agent_type, task_type, confidence = TaskClassifier.classify(message)
        
        # 提取URL
        urls = TaskClassifier.extract_urls(message)
        
        # 确定优先级
        priority = TaskClassifier.determine_priority(message)
        
        # 生成建议
        recommendation = cls._generate_recommendation(
            agent_type, task_type, confidence, urls
        )
        
        return {
            "agent_type": agent_type,
            "task_type": task_type,
            "confidence": confidence,
            "urls": urls,
            "priority": priority,
            "recommendation": recommendation,
            "agent_config": cls.AGENT_CONFIG.get(agent_type, {}),
            "original_message": message,
            "context": context or {}
        }
    
    @classmethod
    def _generate_recommendation(
        cls, 
        agent_type: AgentType, 
        task_type: TaskType, 
        confidence: float,
        urls: List[str]
    ) -> str:
        """生成路由建议"""
        agent_name = cls.AGENT_CONFIG.get(agent_type, {}).get("name", "未知")
        
        if confidence < 0.3:
            return f"置信度较低({confidence:.1%})，建议由奇妙果仁直接处理或进一步明确需求"
        
        if urls:
            return f"已识别 {len(urls)} 个链接，建议由 {agent_name} 处理 {task_type.value} 任务"
        
        return f"建议由 {agent_name} 处理 {task_type.value} 任务"


# 使用示例
if __name__ == "__main__":
    # 测试任务分类
    test_messages = [
        "分析这个视频 https://www.bilibili.com/video/BVxxxxx",
        "写一个批量重命名脚本",
        "帮我调研竞品怎么做的",
        "抓取这5个链接的内容 [URL1] [URL2]",
        "修复这个报错：IndexError: list index out of range",
    ]
    
    for msg in test_messages:
        result = AgentRouter.route(msg)
        print(f"\n消息: {msg[:50]}...")
        print(f"  推荐Agent: {result['agent_config'].get('name', '未知')}")
        print(f"  任务类型: {result['task_type'].value}")
        print(f"  置信度: {result['confidence']:.1%}")
        print(f"  URL数量: {len(result['urls'])}")
        print(f"  建议: {result['recommendation']}")
