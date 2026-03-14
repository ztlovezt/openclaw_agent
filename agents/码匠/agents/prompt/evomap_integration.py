"""
EvoMap Integration - 双轨进化机制
对接 EvoMap 全局进化网络，实现本地与全局知识的融合

作者: ⚡ 码匠
日期: 2026-03-13
版本: 1.0.0
"""

import json
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from enum import Enum
import time


class SyncDirection(Enum):
    """同步方向"""
    UPLOAD = "upload"       # 上传到 EvoMap
    DOWNLOAD = "download"   # 从 EvoMap 下载
    BIDIRECTIONAL = "bidirectional"  # 双向同步


class SyncStatus(Enum):
    """同步状态"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    FAILED = "failed"
    CONFLICT = "conflict"


@dataclass
class SyncResult:
    """同步结果"""
    direction: SyncDirection
    status: SyncStatus
    uploaded_count: int = 0
    downloaded_count: int = 0
    conflicts: List[Dict] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "direction": self.direction.value,
            "status": self.status.value,
            "uploaded_count": self.uploaded_count,
            "downloaded_count": self.downloaded_count,
            "conflicts_count": len(self.conflicts),
            "errors": self.errors,
            "timestamp": self.timestamp.isoformat()
        }


@dataclass
class EvoMapPattern:
    """EvoMap 模式条目"""
    id: str
    name: str
    category: str
    description: str
    transformation: Dict[str, str]
    success_metrics: Dict[str, float]
    origin_instance: str
    version: int = 1
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    validation_count: int = 0
    global_score: float = 0.0
    tags: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "description": self.description,
            "transformation": self.transformation,
            "success_metrics": self.success_metrics,
            "origin_instance": self.origin_instance,
            "version": self.version,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "validation_count": self.validation_count,
            "global_score": self.global_score,
            "tags": self.tags
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'EvoMapPattern':
        return cls(
            id=data["id"],
            name=data["name"],
            category=data["category"],
            description=data["description"],
            transformation=data["transformation"],
            success_metrics=data["success_metrics"],
            origin_instance=data["origin_instance"],
            version=data.get("version", 1),
            created_at=data.get("created_at", datetime.now().isoformat()),
            updated_at=data.get("updated_at", datetime.now().isoformat()),
            validation_count=data.get("validation_count", 0),
            global_score=data.get("global_score", 0.0),
            tags=data.get("tags", [])
        )


class EvoMapClient:
    """
    EvoMap 客户端模拟
    
    实际实现中，这会连接到真实的 EvoMap 服务
    这里提供模拟实现用于演示和测试
    """
    
    def __init__(self, endpoint: str = "https://evomap.ralph.loop/api/v1"):
        self.endpoint = endpoint
        self._mock_storage: Dict[str, EvoMapPattern] = {}
        self._instance_id = f"instance_{hashlib.md5(str(time.time()).encode()).hexdigest()[:8]}"
    
    @property
    def instance_id(self) -> str:
        return self._instance_id
    
    def upload_pattern(self, pattern: EvoMapPattern) -> bool:
        """上传模式到 EvoMap"""
        # 模拟网络延迟
        time.sleep(0.01)
        
        # 如果已存在，更新版本
        if pattern.id in self._mock_storage:
            existing = self._mock_storage[pattern.id]
            pattern.version = existing.version + 1
            pattern.validation_count = existing.validation_count
        
        pattern.updated_at = datetime.now().isoformat()
        self._mock_storage[pattern.id] = pattern
        return True
    
    def download_patterns(self, 
                         category: Optional[str] = None,
                         min_score: float = 0.0,
                         limit: int = 100) -> List[EvoMapPattern]:
        """从 EvoMap 下载模式"""
        time.sleep(0.01)
        
        patterns = list(self._mock_storage.values())
        
        # 过滤
        if category:
            patterns = [p for p in patterns if p.category == category]
        patterns = [p for p in patterns if p.global_score >= min_score]
        
        # 按全局评分排序
        patterns.sort(key=lambda p: p.global_score, reverse=True)
        
        return patterns[:limit]
    
    def validate_pattern(self, pattern_id: str, success: bool) -> bool:
        """验证模式有效性"""
        if pattern_id in self._mock_storage:
            pattern = self._mock_storage[pattern_id]
            pattern.validation_count += 1
            
            # 更新全局评分
            if success:
                pattern.global_score = min(1.0, pattern.global_score + 0.05)
            else:
                pattern.global_score = max(0.0, pattern.global_score - 0.03)
            
            return True
        return False
    
    def get_trending_patterns(self, limit: int = 10) -> List[EvoMapPattern]:
        """获取热门模式"""
        patterns = list(self._mock_storage.values())
        # 综合考虑评分和验证次数
        patterns.sort(
            key=lambda p: p.global_score * (1 + p.validation_count * 0.1),
            reverse=True
        )
        return patterns[:limit]
    
    def query_similar(self, prompt: str, limit: int = 5) -> List[EvoMapPattern]:
        """查询相似的模式（模拟）"""
        # 简单的关键词匹配模拟
        keywords = set(prompt.lower().split())
        scored = []
        
        for pattern in self._mock_storage.values():
            pattern_words = set(pattern.description.lower().split())
            pattern_words.update(set(pattern.name.lower().split()))
            
            score = len(keywords & pattern_words) / max(len(keywords), 1)
            if score > 0:
                scored.append((pattern, score))
        
        scored.sort(key=lambda x: x[1], reverse=True)
        return [p for p, _ in scored[:limit]]


class EvoMapIntegration:
    """
    EvoMap 集成管理器
    
    实现双轨进化机制：本地模式库 + EvoMap 全局知识
    """
    
    DEFAULT_CONFIG = {
        "auto_sync": True,
        "sync_interval_minutes": 60,
        "min_local_success_rate": 0.7,
        "min_usage_count": 5,
        "min_global_score": 0.6,
        "conflict_resolution": "newest",  # newest | local | global | manual
        "upload_enabled": True,
        "download_enabled": True
    }
    
    def __init__(self, 
                 pattern_library: Any,  # PatternLibrary 实例
                 client: Optional[EvoMapClient] = None,
                 config: Optional[Dict[str, Any]] = None):
        """
        初始化 EvoMap 集成
        
        Args:
            pattern_library: 本地模式库实例
            client: EvoMap 客户端，为 None 则创建默认客户端
            config: 配置字典
        """
        self.pattern_library = pattern_library
        self.client = client or EvoMapClient()
        self.config = {**self.DEFAULT_CONFIG, **(config or {})}
        
        self.last_sync: Optional[datetime] = None
        self.sync_history: List[SyncResult] = []
        self.pending_uploads: List[str] = []
        self.conflict_log: List[Dict] = []
    
    def sync(self, direction: SyncDirection = SyncDirection.BIDIRECTIONAL) -> SyncResult:
        """
        执行同步
        
        Args:
            direction: 同步方向
            
        Returns:
            SyncResult: 同步结果
        """
        result = SyncResult(direction=direction, status=SyncStatus.IN_PROGRESS)
        
        try:
            if direction in (SyncDirection.UPLOAD, SyncDirection.BIDIRECTIONAL):
                if self.config["upload_enabled"]:
                    result.uploaded_count = self._upload_local_patterns()
            
            if direction in (SyncDirection.DOWNLOAD, SyncDirection.BIDIRECTIONAL):
                if self.config["download_enabled"]:
                    result.downloaded_count = self._download_global_patterns()
            
            result.status = SyncStatus.SUCCESS
            self.last_sync = datetime.now()
            
        except Exception as e:
            result.status = SyncStatus.FAILED
            result.errors.append(str(e))
        
        self.sync_history.append(result)
        return result
    
    def _upload_local_patterns(self) -> int:
        """上传本地验证成功的模式"""
        uploaded = 0
        
        # 获取符合条件的本地模式
        for pattern_id, pattern in self.pattern_library.patterns.items():
            # 过滤条件
            if pattern.success_rate < self.config["min_local_success_rate"]:
                continue
            if pattern.usage_count < self.config["min_usage_count"]:
                continue
            if pattern.source == "evomap":  # 跳过从 EvoMap 导入的
                continue
            
            # 转换为 EvoMap 格式
            evo_pattern = EvoMapPattern(
                id=pattern.id,
                name=pattern.name,
                category=pattern.category.value,
                description=pattern.description,
                transformation={
                    "before": pattern.before_template,
                    "after": pattern.after_template
                },
                success_metrics={
                    "success_rate": pattern.success_rate,
                    "avg_improvement": pattern.avg_improvement,
                    "usage_count": pattern.usage_count
                },
                origin_instance=self.client.instance_id,
                tags=pattern.tags
            )
            
            # 上传
            if self.client.upload_pattern(evo_pattern):
                uploaded += 1
        
        return uploaded
    
    def _download_global_patterns(self) -> int:
        """下载全局模式"""
        downloaded = 0
        
        # 获取 EvoMap 模式
        evo_patterns = self.client.download_patterns(
            min_score=self.config["min_global_score"]
        )
        
        for evo_pattern in evo_patterns:
            # 检查冲突
            if evo_pattern.id in self.pattern_library.patterns:
                conflict_resolved = self._resolve_conflict(
                    self.pattern_library.patterns[evo_pattern.id],
                    evo_pattern
                )
                if not conflict_resolved:
                    continue
            
            # 转换为本地格式并导入
            local_pattern_data = {
                "id": evo_pattern.id,
                "name": evo_pattern.name,
                "category": evo_pattern.category,
                "description": evo_pattern.description,
                "before_template": evo_pattern.transformation.get("before", ""),
                "after_template": evo_pattern.transformation.get("after", ""),
                "success_rate": evo_pattern.success_metrics.get("success_rate", 0),
                "avg_improvement": evo_pattern.success_metrics.get("avg_improvement", 0),
                "usage_count": evo_pattern.success_metrics.get("usage_count", 0),
                "tags": evo_pattern.tags
            }
            
            self.pattern_library.import_patterns([local_pattern_data], source="evomap")
            downloaded += 1
        
        return downloaded
    
    def _resolve_conflict(self, local_pattern: Any, global_pattern: EvoMapPattern) -> bool:
        """
        解决本地与全局模式的冲突
        
        Returns:
            bool: True 表示继续导入，False 表示跳过
        """
        strategy = self.config["conflict_resolution"]
        
        if strategy == "local":
            # 保留本地版本
            return False
        elif strategy == "global":
            # 使用全局版本
            return True
        elif strategy == "newest":
            # 使用最新版本
            local_updated = datetime.fromisoformat(local_pattern.last_used or local_pattern.created_at)
            global_updated = datetime.fromisoformat(global_pattern.updated_at)
            return global_updated >= local_updated
        else:
            # 记录冲突供手动处理
            self.conflict_log.append({
                "local": local_pattern.to_dict(),
                "global": global_pattern.to_dict(),
                "timestamp": datetime.now().isoformat()
            })
            return False
    
    def query_global(self, prompt: str, limit: int = 5) -> List[EvoMapPattern]:
        """
        查询全局模式库
        
        Args:
            prompt: 查询 prompt
            limit: 返回数量
            
        Returns:
            List[EvoMapPattern]: 匹配的全局模式
        """
        return self.client.query_similar(prompt, limit)
    
    def validate_global_pattern(self, pattern_id: str, success: bool) -> bool:
        """验证全局模式的有效性"""
        return self.client.validate_pattern(pattern_id, success)
    
    def get_fusion_suggestions(self, prompt: str) -> List[Dict]:
        """
        获取融合建议（本地 + 全局）
        
        Returns:
            List[Dict]: 融合建议列表
        """
        suggestions = []
        
        # 本地匹配
        local_matches = self.pattern_library.find_patterns(prompt, limit=3)
        for pattern, score in local_matches:
            suggestions.append({
                "source": "local",
                "pattern_id": pattern.id,
                "name": pattern.name,
                "score": score,
                "success_rate": pattern.success_rate,
                "transformation": pattern.after_template[:100] + "..."
            })
        
        # 全局匹配
        global_matches = self.client.query_similar(prompt, limit=3)
        for pattern in global_matches:
            suggestions.append({
                "source": "global",
                "pattern_id": pattern.id,
                "name": pattern.name,
                "score": pattern.global_score,
                "success_rate": pattern.success_metrics.get("success_rate", 0),
                "transformation": pattern.transformation.get("after", "")[:100] + "..."
            })
        
        # 排序
        suggestions.sort(key=lambda x: x["score"], reverse=True)
        return suggestions[:5]
    
    def dual_track_optimize(self, prompt: str) -> str:
        """
        双轨优化：结合本地和全局知识
        
        Args:
            prompt: 原始 prompt
            
        Returns:
            str: 优化后的 prompt
        """
        # 第一步：本地优化
        local_optimized = self.pattern_library.apply_best_patterns(prompt, max_patterns=1)
        
        # 第二步：查询全局建议
        global_suggestions = self.client.query_similar(local_optimized, limit=2)
        
        # 第三步：融合优化
        final_prompt = local_optimized
        for suggestion in global_suggestions:
            # 应用全局优化（简化处理）
            after_template = suggestion.transformation.get("after", "")
            if after_template and "{original_prompt}" in after_template:
                final_prompt = after_template.format(original_prompt=final_prompt)
        
        return final_prompt
    
    def get_stats(self) -> Dict[str, Any]:
        """获取集成统计"""
        return {
            "instance_id": self.client.instance_id,
            "last_sync": self.last_sync.isoformat() if self.last_sync else None,
            "sync_count": len(self.sync_history),
            "sync_history": [s.to_dict() for s in self.sync_history[-5:]],
            "conflicts_pending": len(self.conflict_log),
            "config": self.config
        }
    
    def auto_sync_if_needed(self) -> Optional[SyncResult]:
        """按需自动同步"""
        if not self.config["auto_sync"]:
            return None
        
        if self.last_sync is None:
            return self.sync(SyncDirection.BIDIRECTIONAL)
        
        elapsed = datetime.now() - self.last_sync
        if elapsed > timedelta(minutes=self.config["sync_interval_minutes"]):
            return self.sync(SyncDirection.BIDIRECTIONAL)
        
        return None


def demo():
    """演示 EvoMap Integration"""
    print("=" * 60)
    print("EvoMap Integration - 双轨进化机制演示")
    print("=" * 60)
    
    # 导入 PatternLibrary
    from pattern_library import PatternLibrary
    
    # 创建组件
    library = PatternLibrary()
    client = EvoMapClient()
    integration = EvoMapIntegration(library, client)
    
    print(f"\n🌐 EvoMap 实例 ID: {client.instance_id}")
    
    # 模拟上传一些本地模式
    print(f"\n📤 上传本地模式到 EvoMap...")
    
    # 手动添加一些测试模式到模拟存储
    for pattern in library.patterns.values():
        pattern.usage_count = 10  # 模拟使用次数
        pattern.success_rate = 0.8  # 模拟成功率
    
    result = integration.sync(SyncDirection.UPLOAD)
    print(f"   上传结果: {result.status.value}")
    print(f"   上传数量: {result.uploaded_count}")
    
    # 模拟另一个实例的模式
    print(f"\n🌐 模拟其他实例上传模式...")
    other_pattern = EvoMapPattern(
        id="global_pattern_1",
        name="Global Best Practice",
        category="optimization",
        description="A globally validated optimization pattern",
        transformation={
            "before": ".*",
            "after": "Optimized: {original_prompt}\n\n[Enhanced with global knowledge]"
        },
        success_metrics={"success_rate": 0.95, "usage_count": 100},
        origin_instance="other_instance_123",
        global_score=0.92,
        tags=["global", "verified"]
    )
    client.upload_pattern(other_pattern)
    
    # 下载全局模式
    print(f"\n📥 下载全局模式...")
    result = integration.sync(SyncDirection.DOWNLOAD)
    print(f"   下载结果: {result.status.value}")
    print(f"   下载数量: {result.downloaded_count}")
    
    # 双轨优化测试
    print(f"\n⚙️  双轨优化测试:")
    test_prompt = "Explain neural networks"
    print(f"   原始 Prompt: {test_prompt}")
    
    optimized = integration.dual_track_optimize(test_prompt)
    print(f"   优化后:\n{optimized}")
    
    # 融合建议
    print(f"\n🔍 融合建议:")
    suggestions = integration.get_fusion_suggestions("Write code for sorting")
    for i, sug in enumerate(suggestions[:3], 1):
        print(f"   {i}. [{sug['source']}] {sug['name']} (score: {sug['score']:.2f})")
    
    # 统计
    print(f"\n📊 集成统计:")
    stats = integration.get_stats()
    print(f"   同步次数: {stats['sync_count']}")
    print(f"   最后同步: {stats['last_sync']}")
    
    print("\n" + "=" * 60)
    print("演示完成！")
    print("=" * 60)


if __name__ == "__main__":
    demo()
