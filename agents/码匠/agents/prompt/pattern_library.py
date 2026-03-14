"""
Pattern Library - 优化模式库
存储和复用成功的 Prompt 优化模式

作者: ⚡ 码匠
日期: 2026-03-13
版本: 1.0.0
"""

import json
import hashlib
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
from enum import Enum
import re


class PatternCategory(Enum):
    """模式类别"""
    OPTIMIZATION = "optimization"  # 优化策略
    STRUCTURE = "structure"        # 结构改进
    CONSTRAINT = "constraint"      # 约束添加
    CLARITY = "clarity"            # 清晰度提升
    EXAMPLE = "example"            # 示例添加
    FORMAT = "format"              # 格式规范


@dataclass
class OptimizationPattern:
    """
    优化模式
    
    描述一个可复用的 Prompt 优化模式
    """
    id: str
    name: str
    category: PatternCategory
    description: str
    
    # 触发条件
    trigger_keywords: List[str] = field(default_factory=list)
    trigger_patterns: List[str] = field(default_factory=list)  # 正则表达式
    trigger_check: Optional[Callable[[str], bool]] = None  # 自定义检查函数
    
    # 转换规则
    before_template: str = ""  # 匹配模板（正则）
    after_template: str = ""   # 替换模板
    transformation_func: Optional[Callable[[str], str]] = None  # 自定义转换函数
    
    # 统计数据
    success_rate: float = 0.0
    usage_count: int = 0
    avg_improvement: float = 0.0
    
    # 元数据
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    last_used: Optional[str] = None
    source: str = "local"  # local | evomap | community
    tags: List[str] = field(default_factory=list)
    
    def matches(self, prompt: str) -> float:
        """
        检查模式是否匹配给定的 prompt
        
        Returns:
            float: 匹配分数 (0-1)，0 表示不匹配
        """
        score = 0.0
        matches = 0
        
        # 关键词匹配
        if self.trigger_keywords:
            prompt_lower = prompt.lower()
            keyword_matches = sum(1 for kw in self.trigger_keywords if kw.lower() in prompt_lower)
            score += keyword_matches / len(self.trigger_keywords) * 0.4
            if keyword_matches > 0:
                matches += 1
        
        # 正则匹配
        if self.trigger_patterns:
            pattern_matches = sum(1 for pat in self.trigger_patterns if re.search(pat, prompt, re.IGNORECASE))
            score += pattern_matches / len(self.trigger_patterns) * 0.4
            if pattern_matches > 0:
                matches += 1
        
        # 自定义检查
        if self.trigger_check:
            if self.trigger_check(prompt):
                score += 0.2
                matches += 1
        
        # 如果没有触发条件，不匹配
        if matches == 0:
            return 0.0
        
        return min(score, 1.0)
    
    def apply(self, prompt: str) -> str:
        """
        应用优化模式到 prompt
        
        Args:
            prompt: 原始 prompt
            
        Returns:
            str: 优化后的 prompt
        """
        # 使用自定义转换函数
        if self.transformation_func:
            return self.transformation_func(prompt)
        
        # 使用模板替换
        if self.before_template and self.after_template:
            try:
                return re.sub(self.before_template, self.after_template, prompt, flags=re.IGNORECASE)
            except re.error:
                pass
        
        # 默认：直接追加模板
        return self.after_template.format(original_prompt=prompt)
    
    def record_success(self, improvement: float):
        """记录一次成功的应用"""
        self.usage_count += 1
        self.last_used = datetime.now().isoformat()
        # 更新平均改善率
        self.avg_improvement = (self.avg_improvement * (self.usage_count - 1) + improvement) / self.usage_count
        self.success_rate = min(1.0, self.success_rate + 0.01)
    
    def record_failure(self):
        """记录一次失败的应用"""
        self.usage_count += 1
        self.last_used = datetime.now().isoformat()
        self.success_rate = max(0.0, self.success_rate - 0.02)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于序列化）"""
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category.value,
            "description": self.description,
            "trigger_keywords": self.trigger_keywords,
            "trigger_patterns": self.trigger_patterns,
            "before_template": self.before_template,
            "after_template": self.after_template,
            "success_rate": self.success_rate,
            "usage_count": self.usage_count,
            "avg_improvement": self.avg_improvement,
            "created_at": self.created_at,
            "last_used": self.last_used,
            "source": self.source,
            "tags": self.tags
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'OptimizationPattern':
        """从字典创建模式对象"""
        return cls(
            id=data["id"],
            name=data["name"],
            category=PatternCategory(data["category"]),
            description=data["description"],
            trigger_keywords=data.get("trigger_keywords", []),
            trigger_patterns=data.get("trigger_patterns", []),
            before_template=data.get("before_template", ""),
            after_template=data.get("after_template", ""),
            success_rate=data.get("success_rate", 0.0),
            usage_count=data.get("usage_count", 0),
            avg_improvement=data.get("avg_improvement", 0.0),
            created_at=data.get("created_at", datetime.now().isoformat()),
            last_used=data.get("last_used"),
            source=data.get("source", "local"),
            tags=data.get("tags", [])
        )


class PatternLibrary:
    """
    模式库管理器
    
    存储、检索和管理优化模式
    """
    
    def __init__(self, storage_path: Optional[str] = None):
        """
        初始化模式库
        
        Args:
            storage_path: 存储文件路径，为 None 则使用内存存储
        """
        self.storage_path = storage_path
        self.patterns: Dict[str, OptimizationPattern] = {}
        self.index_by_category: Dict[PatternCategory, List[str]] = {
            cat: [] for cat in PatternCategory
        }
        self.index_by_tag: Dict[str, List[str]] = {}
        
        # 加载内置模式
        self._load_builtin_patterns()
        
        # 加载持久化数据
        if storage_path:
            self._load_from_storage()
    
    def _load_builtin_patterns(self):
        """加载内置优化模式"""
        builtins = [
            # 清晰度优化
            OptimizationPattern(
                id="clarify_vague_verbs",
                name="澄清模糊动词",
                category=PatternCategory.CLARITY,
                description="将模糊的动词替换为具体的动作描述",
                trigger_keywords=["do", "make", "handle", "process"],
                after_template="""Please {action} the following task:

{original_prompt}

Requirements:
- Be specific about each step
- Provide clear, actionable output""",
                tags=["clarity", "action"]
            ),
            
            # 结构化优化
            OptimizationPattern(
                id="add_structure_tags",
                name="添加结构标签",
                category=PatternCategory.STRUCTURE,
                description="为输出添加结构化标签",
                trigger_check=lambda p: "format" not in p.lower() and len(p.split()) > 30,
                after_template="""{original_prompt}

Please structure your response using these sections:
[ANALYSIS] - Your analysis
[OUTPUT] - Your final output
[NOTES] - Any additional notes""",
                tags=["structure", "formatting"]
            ),
            
            # 添加示例
            OptimizationPattern(
                id="add_few_shot_examples",
                name="添加少样本示例",
                category=PatternCategory.EXAMPLE,
                description="为 prompt 添加示例说明",
                trigger_keywords=["example", "like", "similar"],
                trigger_check=lambda p: "example" not in p.lower(),
                after_template="""{original_prompt}

Here are examples of expected output format:

Example 1:
Input: Sample input
Output: Expected format output

Example 2:
Input: Another sample
Output: Another expected output

Now please process the actual request above.""",
                tags=["examples", "few-shot"]
            ),
            
            # 约束优化
            OptimizationPattern(
                id="add_output_constraints",
                name="添加输出约束",
                category=PatternCategory.CONSTRAINT,
                description="添加输出长度和格式约束",
                trigger_check=lambda p: "constraint" not in p.lower() and len(p.split()) < 50,
                after_template="""{original_prompt}

Constraints:
- Keep response under 200 words
- Use bullet points for lists
- Be concise and direct""",
                tags=["constraints", "length"]
            ),
            
            # 格式优化
            OptimizationPattern(
                id="request_markdown_format",
                name="请求 Markdown 格式",
                category=PatternCategory.FORMAT,
                description="要求使用 Markdown 格式输出",
                trigger_check=lambda p: "```" not in p and "markdown" not in p.lower(),
                after_template="""{original_prompt}

Please provide your response in Markdown format with:
- Headers for sections
- Code blocks where applicable
- Bullet points for lists""",
                tags=["format", "markdown"]
            ),
            
            # 角色定义
            OptimizationPattern(
                id="add_role_context",
                name="添加角色上下文",
                category=PatternCategory.OPTIMIZATION,
                description="为任务添加角色定义",
                trigger_check=lambda p: "act as" not in p.lower() and "role" not in p.lower(),
                after_template="""You are an expert in this domain. 

Task: {original_prompt}

Please provide professional, accurate guidance.""",
                tags=["role", "context"]
            ),
            
            # 分步指令
            OptimizationPattern(
                id="step_by_step_instruction",
                name="分步指令",
                category=PatternCategory.STRUCTURE,
                description="将复杂任务分解为步骤",
                trigger_check=lambda p: len(p.split()) > 40 and "step" not in p.lower(),
                after_template="""{original_prompt}

Please approach this step by step:
1. First, analyze the requirements
2. Then, outline your approach
3. Finally, provide the detailed solution""",
                tags=["steps", "structure"]
            ),
            
            # 验证请求
            OptimizationPattern(
                id="request_self_verification",
                name="请求自我验证",
                category=PatternCategory.OPTIMIZATION,
                description="要求模型自我检查输出",
                trigger_check=lambda p: "check" not in p.lower() and "verify" not in p.lower(),
                after_template="""{original_prompt}

Before finalizing your response:
- Double-check your reasoning
- Verify all facts
- Ensure completeness""",
                tags=["verification", "quality"]
            )
        ]
        
        for pattern in builtins:
            self.add_pattern(pattern)
    
    def add_pattern(self, pattern: OptimizationPattern) -> str:
        """
        添加模式到库中
        
        Args:
            pattern: 优化模式
            
        Returns:
            str: 模式 ID
        """
        self.patterns[pattern.id] = pattern
        
        # 更新索引
        self.index_by_category[pattern.category].append(pattern.id)
        
        for tag in pattern.tags:
            if tag not in self.index_by_tag:
                self.index_by_tag[tag] = []
            self.index_by_tag[tag].append(pattern.id)
        
        return pattern.id
    
    def get_pattern(self, pattern_id: str) -> Optional[OptimizationPattern]:
        """获取指定模式"""
        return self.patterns.get(pattern_id)
    
    def find_patterns(self, prompt: str, 
                     category: Optional[PatternCategory] = None,
                     min_score: float = 0.3,
                     limit: int = 5) -> List[tuple]:
        """
        查找匹配的模式
        
        Args:
            prompt: 要匹配的 prompt
            category: 可选的类别过滤
            min_score: 最小匹配分数
            limit: 返回数量限制
            
        Returns:
            List[tuple]: [(pattern, score), ...]
        """
        matches = []
        
        # 确定搜索范围
        if category:
            pattern_ids = self.index_by_category.get(category, [])
        else:
            pattern_ids = list(self.patterns.keys())
        
        # 计算匹配分数
        for pid in pattern_ids:
            pattern = self.patterns[pid]
            score = pattern.matches(prompt)
            if score >= min_score:
                # 考虑成功率加权
                weighted_score = score * (0.5 + 0.5 * pattern.success_rate)
                matches.append((pattern, weighted_score))
        
        # 按分数排序
        matches.sort(key=lambda x: x[1], reverse=True)
        
        return matches[:limit]
    
    def apply_best_patterns(self, prompt: str, 
                           max_patterns: int = 2) -> str:
        """
        自动应用最佳匹配的模式
        
        Args:
            prompt: 原始 prompt
            max_patterns: 最多应用的模式数量
            
        Returns:
            str: 优化后的 prompt
        """
        matches = self.find_patterns(prompt, limit=max_patterns)
        
        if not matches:
            return prompt
        
        optimized = prompt
        for pattern, score in matches:
            if score >= 0.5:
                optimized = pattern.apply(optimized)
        
        return optimized
    
    def record_pattern_result(self, pattern_id: str, success: bool, improvement: float = 0.0):
        """
        记录模式应用结果
        
        Args:
            pattern_id: 模式 ID
            success: 是否成功
            improvement: 改善幅度
        """
        pattern = self.patterns.get(pattern_id)
        if pattern:
            if success:
                pattern.record_success(improvement)
            else:
                pattern.record_failure()
            
            # 持久化
            self._save_to_storage()
    
    def get_stats(self) -> Dict[str, Any]:
        """获取模式库统计信息"""
        total_patterns = len(self.patterns)
        
        category_counts = {
            cat.value: len(ids) for cat, ids in self.index_by_category.items()
        }
        
        avg_success_rate = 0.0
        total_usage = 0
        if self.patterns:
            avg_success_rate = sum(p.success_rate for p in self.patterns.values()) / total_patterns
            total_usage = sum(p.usage_count for p in self.patterns.values())
        
        return {
            "total_patterns": total_patterns,
            "by_category": category_counts,
            "avg_success_rate": round(avg_success_rate, 3),
            "total_usage": total_usage,
            "top_patterns": self._get_top_patterns(5)
        }
    
    def _get_top_patterns(self, limit: int = 5) -> List[Dict]:
        """获取使用最多的模式"""
        sorted_patterns = sorted(
            self.patterns.values(),
            key=lambda p: (p.usage_count, p.success_rate),
            reverse=True
        )
        return [
            {
                "id": p.id,
                "name": p.name,
                "usage_count": p.usage_count,
                "success_rate": round(p.success_rate, 3)
            }
            for p in sorted_patterns[:limit]
        ]
    
    def export_patterns(self, category: Optional[PatternCategory] = None) -> List[Dict]:
        """导出模式（用于同步到 EvoMap）"""
        if category:
            pattern_ids = self.index_by_category.get(category, [])
        else:
            pattern_ids = list(self.patterns.keys())
        
        return [self.patterns[pid].to_dict() for pid in pattern_ids]
    
    def import_patterns(self, patterns_data: List[Dict], source: str = "evomap"):
        """导入模式（从 EvoMap 同步）"""
        for data in patterns_data:
            pattern = OptimizationPattern.from_dict(data)
            pattern.source = source
            # 避免 ID 冲突，重新生成 ID
            if pattern.id in self.patterns:
                pattern.id = f"{pattern.id}_imported_{datetime.now().strftime('%H%M%S')}"
            self.add_pattern(pattern)
    
    def _save_to_storage(self):
        """保存到持久化存储"""
        if not self.storage_path:
            return
        
        data = {
            "patterns": [p.to_dict() for p in self.patterns.values()],
            "saved_at": datetime.now().isoformat()
        }
        
        try:
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Warning: Failed to save pattern library: {e}")
    
    def _load_from_storage(self):
        """从持久化存储加载"""
        try:
            with open(self.storage_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            for pattern_data in data.get("patterns", []):
                pattern = OptimizationPattern.from_dict(pattern_data)
                self.add_pattern(pattern)
        except FileNotFoundError:
            pass  # 文件不存在，使用默认模式
        except Exception as e:
            print(f"Warning: Failed to load pattern library: {e}")


def demo():
    """演示 Pattern Library 的使用"""
    print("=" * 60)
    print("Pattern Library - 优化模式库演示")
    print("=" * 60)
    
    # 初始化模式库
    library = PatternLibrary()
    
    print(f"\n📚 已加载 {len(library.patterns)} 个内置模式")
    
    # 显示分类统计
    stats = library.get_stats()
    print(f"\n📊 模式分类:")
    for cat, count in stats["by_category"].items():
        print(f"   • {cat}: {count} 个")
    
    # 测试模式匹配
    test_prompts = [
        "Do something with the data",
        "Explain how machine learning works",
        "Write a function to sort numbers",
        "Tell me about AI"
    ]
    
    print(f"\n🔍 模式匹配测试:")
    for prompt in test_prompts:
        print(f"\n   Prompt: '{prompt}'")
        matches = library.find_patterns(prompt, limit=2)
        for pattern, score in matches:
            print(f"   → 匹配: {pattern.name} (score: {score:.2f})")
    
    # 测试自动优化
    print(f"\n⚙️  自动优化测试:")
    test_prompt = "Make a summary of this text"
    print(f"   原始: {test_prompt}")
    
    optimized = library.apply_best_patterns(test_prompt)
    print(f"   优化后:\n{optimized}")
    
    # 显示统计
    print(f"\n📈 模式库统计:")
    stats = library.get_stats()
    print(f"   总模式数: {stats['total_patterns']}")
    print(f"   平均成功率: {stats['avg_success_rate']:.1%}")
    
    print("\n" + "=" * 60)
    print("演示完成！")
    print("=" * 60)


if __name__ == "__main__":
    demo()
