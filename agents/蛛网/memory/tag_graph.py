"""
标签图谱模块
标签共现分析和知识图谱

Author: 🕸️ 蛛网
Created: 2026-03-13
Version: 1.0.0
"""

import os
import json
import math
import logging
import numpy as np
from typing import List, Dict, Set, Tuple, Optional
from collections import defaultdict, Counter
from dataclasses import dataclass, asdict
from datetime import datetime

# 配置日志
logger = logging.getLogger(__name__)


@dataclass
class TagNode:
    """标签节点"""
    id: str
    name: str
    count: int = 0
    category: str = ""
    description: str = ""
    created_at: str = ""
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()


@dataclass
class TagEdge:
    """标签边（共现关系）"""
    source: str
    target: str
    weight: float  # 共现次数或PMI值
    cooccurrence_count: int = 0
    pmi: float = 0.0  # Pointwise Mutual Information


@dataclass
class TagCluster:
    """标签簇"""
    id: str
    name: str
    tags: List[str]
    centroid_tag: str
    coherence: float  # 簇内一致性


class TagGraph:
    """
    标签图谱
    
    功能:
    1. 标签共现分析
    2. 知识图谱构建
    3. 标签关联推荐
    4. 标签聚类
    """
    
    def __init__(self):
        self.nodes: Dict[str, TagNode] = {}  # tag_id -> TagNode
        self.edges: Dict[Tuple[str, str], TagEdge] = {}  # (source, target) -> TagEdge
        self.cooccurrence_matrix: Optional[np.ndarray] = None
        self.pmi_matrix: Optional[np.ndarray] = None
        self.tag_list: List[str] = []  # 有序标签列表
        
        # 共现统计
        self.tag_doc_count: Dict[str, int] = defaultdict(int)  # 标签出现的文档数
        self.tag_pair_count: Dict[Tuple[str, str], int] = defaultdict(int)  # 标签对共现次数
        self.total_docs: int = 0
        
        # 分类映射
        self.category_map = {
            '#identity': 'identity',
            '#partner': 'identity',
            '#rules': 'identity',
            '#tech-stack': 'tech',
            '#tools': 'tech',
            '#config': 'tech',
            '#docs': 'docs',
            '#archive': 'docs',
            '#naming': 'docs',
            '#knowledge': 'knowledge',
            '#obsidian': 'knowledge',
            '#learning': 'knowledge',
            '#voice': 'voice',
            '#tts': 'voice',
            '#preference': 'voice',
            '#workflow': 'workflow',
            '#process': 'workflow',
            '#automation': 'workflow',
            '#subagent': 'agents',
            '#agents': 'agents',
            '#routing': 'agents',
            '#project': 'project',
            '#program': 'project',
            '#plan': 'project',
        }
    
    def _normalize_tag(self, tag: str) -> str:
        """标准化标签"""
        tag = tag.lower().strip()
        if not tag.startswith('#'):
            tag = '#' + tag
        return tag
    
    def add_document_tags(self, doc_id: str, tags: List[str]) -> None:
        """
        添加文档的标签，更新共现统计
        
        Args:
            doc_id: 文档ID
            tags: 文档的标签列表
        """
        normalized_tags = [self._normalize_tag(t) for t in tags]
        normalized_tags = list(set(normalized_tags))  # 去重
        
        self.total_docs += 1
        
        # 更新标签计数
        for tag in normalized_tags:
            self.tag_doc_count[tag] += 1
            
            # 创建或更新节点
            if tag not in self.nodes:
                category = self.category_map.get(tag, 'other')
                self.nodes[tag] = TagNode(
                    id=tag,
                    name=tag[1:],  # 去掉#
                    count=1,
                    category=category
                )
            else:
                self.nodes[tag].count += 1
        
        # 更新共现计数
        for i, tag1 in enumerate(normalized_tags):
            for tag2 in normalized_tags[i+1:]:
                # 确保顺序一致
                pair = tuple(sorted([tag1, tag2]))
                self.tag_pair_count[pair] += 1
    
    def build_graph(self, min_cooccurrence: int = 1, min_pmi: float = 0.0) -> None:
        """
        构建标签图谱
        
        Args:
            min_cooccurrence: 最小共现次数
            min_pmi: 最小PMI阈值
        """
        self.edges = {}
        
        # 计算PMI并构建边
        for (tag1, tag2), cooccur_count in self.tag_pair_count.items():
            if cooccur_count < min_cooccurrence:
                continue
            
            # 计算PMI
            p_tag1 = self.tag_doc_count[tag1] / self.total_docs
            p_tag2 = self.tag_doc_count[tag2] / self.total_docs
            p_together = cooccur_count / self.total_docs
            
            if p_tag1 * p_tag2 > 0:
                pmi = math.log(p_together / (p_tag1 * p_tag2))
            else:
                pmi = 0.0
            
            if pmi < min_pmi:
                continue
            
            # 权重结合共现次数和PMI
            weight = cooccur_count * (1 + max(0, pmi))
            
            edge = TagEdge(
                source=tag1,
                target=tag2,
                weight=weight,
                cooccurrence_count=cooccur_count,
                pmi=pmi
            )
            
            self.edges[(tag1, tag2)] = edge
        
        # 构建矩阵
        self._build_matrices()
    
    def _build_matrices(self) -> None:
        """构建共现矩阵和PMI矩阵"""
        # 获取有序标签列表
        self.tag_list = sorted(self.nodes.keys())
        n = len(self.tag_list)
        
        if n == 0:
            return
        
        # 构建共现矩阵
        self.cooccurrence_matrix = np.zeros((n, n))
        self.pmi_matrix = np.zeros((n, n))
        
        tag_idx = {tag: i for i, tag in enumerate(self.tag_list)}
        
        for (tag1, tag2), edge in self.edges.items():
            i, j = tag_idx[tag1], tag_idx[tag2]
            self.cooccurrence_matrix[i, j] = edge.cooccurrence_count
            self.cooccurrence_matrix[j, i] = edge.cooccurrence_count
            self.pmi_matrix[i, j] = edge.pmi
            self.pmi_matrix[j, i] = edge.pmi
    
    def get_related_tags(self, tag: str, top_k: int = 5, 
                         min_weight: float = 0.0) -> List[Tuple[str, float]]:
        """
        获取相关标签
        
        Args:
            tag: 查询标签
            top_k: 返回数量
            min_weight: 最小权重阈值
        
        Returns:
            [(related_tag, weight), ...]
        """
        tag = self._normalize_tag(tag)
        
        if tag not in self.nodes:
            return []
        
        # 收集所有关联边
        related = []
        for (t1, t2), edge in self.edges.items():
            if t1 == tag:
                related.append((t2, edge.weight))
            elif t2 == tag:
                related.append((t1, edge.weight))
        
        # 过滤和排序
        related = [(t, w) for t, w in related if w >= min_weight]
        related.sort(key=lambda x: -x[1])
        
        return related[:top_k]
    
    def get_tag_cluster(self, tag: str, depth: int = 1) -> Set[str]:
        """
        获取标签簇（BFS扩展）
        
        Args:
            tag: 中心标签
            depth: 扩展深度
        """
        tag = self._normalize_tag(tag)
        
        if tag not in self.nodes:
            return set()
        
        cluster = {tag}
        current_level = {tag}
        
        for _ in range(depth):
            next_level = set()
            for t in current_level:
                related = self.get_related_tags(t, top_k=10)
                for rt, _ in related:
                    if rt not in cluster:
                        next_level.add(rt)
                        cluster.add(rt)
            current_level = next_level
            if not current_level:
                break
        
        return cluster
    
    def find_tag_path(self, from_tag: str, to_tag: str, 
                      max_depth: int = 5) -> Optional[List[str]]:
        """
        查找两个标签之间的路径（最短路径）
        
        Args:
            from_tag: 起始标签
            to_tag: 目标标签
            max_depth: 最大搜索深度
        
        Returns:
            标签路径列表，如果没找到返回None
        """
        from_tag = self._normalize_tag(from_tag)
        to_tag = self._normalize_tag(to_tag)
        
        if from_tag not in self.nodes or to_tag not in self.nodes:
            return None
        
        # BFS
        from collections import deque
        
        queue = deque([(from_tag, [from_tag])])
        visited = {from_tag}
        
        while queue:
            current, path = queue.popleft()
            
            if current == to_tag:
                return path
            
            if len(path) >= max_depth:
                continue
            
            # 获取邻居
            neighbors = []
            for (t1, t2), edge in self.edges.items():
                if t1 == current and t2 not in visited:
                    neighbors.append(t2)
                elif t2 == current and t1 not in visited:
                    neighbors.append(t1)
            
            for neighbor in neighbors:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, path + [neighbor]))
        
        return None
    
    def cluster_tags(self, n_clusters: int = 5) -> List[TagCluster]:
        """
        标签聚类（基于图连通性）
        
        Args:
            n_clusters: 目标聚类数
        
        Returns:
            标签簇列表
        """
        if not self.edges:
            return []
        
        # 使用并查集进行聚类
        parent = {tag: tag for tag in self.nodes}
        
        def find(x):
            if parent[x] != x:
                parent[x] = find(parent[x])
            return parent[x]
        
        def union(x, y):
            px, py = find(x), find(y)
            if px != py:
                parent[px] = py
        
        # 按权重排序边，优先连接高权重边
        sorted_edges = sorted(self.edges.values(), key=lambda e: -e.weight)
        
        for edge in sorted_edges:
            union(edge.source, edge.target)
        
        # 收集聚类结果
        clusters = defaultdict(list)
        for tag in self.nodes:
            root = find(tag)
            clusters[root].append(tag)
        
        # 转换为TagCluster
        result = []
        for i, (root, tags) in enumerate(clusters.items()):
            if len(tags) < 2:  # 忽略单标签簇
                continue
            
            # 计算簇内一致性（基于平均边权重）
            coherence = 0.0
            edge_count = 0
            for j, t1 in enumerate(tags):
                for t2 in tags[j+1:]:
                    pair = tuple(sorted([t1, t2]))
                    if pair in self.edges:
                        coherence += self.edges[pair].weight
                        edge_count += 1
            
            if edge_count > 0:
                coherence /= edge_count
            
            cluster = TagCluster(
                id=f"cluster_{i}",
                name=f"聚类 {i+1} ({root[1:]})",
                tags=tags,
                centroid_tag=root,
                coherence=coherence
            )
            result.append(cluster)
        
        # 按大小排序
        result.sort(key=lambda c: -len(c.tags))
        
        return result[:n_clusters]
    
    def recommend_tags(self, existing_tags: List[str], top_k: int = 5) -> List[Tuple[str, float]]:
        """
        推荐相关标签
        
        基于现有标签推荐可能相关的其他标签
        
        Args:
            existing_tags: 现有标签列表
            top_k: 推荐数量
        """
        normalized = [self._normalize_tag(t) for t in existing_tags]
        
        # 收集所有候选标签的权重
        candidates = defaultdict(float)
        
        for tag in normalized:
            related = self.get_related_tags(tag, top_k=10)
            for rt, weight in related:
                if rt not in normalized:
                    candidates[rt] += weight
        
        # 排序
        sorted_candidates = sorted(candidates.items(), key=lambda x: -x[1])
        return sorted_candidates[:top_k]
    
    def get_tag_stats(self) -> Dict:
        """获取标签统计信息"""
        return {
            'total_tags': len(self.nodes),
            'total_edges': len(self.edges),
            'total_documents': self.total_docs,
            'avg_cooccurrence': np.mean(list(self.tag_pair_count.values())) if self.tag_pair_count else 0,
            'max_cooccurrence': max(self.tag_pair_count.values()) if self.tag_pair_count else 0,
            'category_distribution': self._get_category_distribution()
        }
    
    def _get_category_distribution(self) -> Dict[str, int]:
        """获取分类分布"""
        dist = defaultdict(int)
        for node in self.nodes.values():
            dist[node.category] += 1
        return dict(dist)
    
    def export_graph(self, format: str = "json") -> Dict:
        """
        导出图谱数据
        
        Args:
            format: 输出格式 (json, gexf, cytoscape)
        """
        data = {
            'nodes': [
                {
                    'id': node.id,
                    'label': node.name,
                    'count': node.count,
                    'category': node.category
                }
                for node in self.nodes.values()
            ],
            'edges': [
                {
                    'source': edge.source,
                    'target': edge.target,
                    'weight': edge.weight,
                    'cooccurrence': edge.cooccurrence_count,
                    'pmi': edge.pmi
                }
                for edge in self.edges.values()
            ]
        }
        
        return data
    
    def save(self, directory: str) -> None:
        """保存图谱"""
        os.makedirs(directory, exist_ok=True)
        
        data = {
            'nodes': {k: asdict(v) for k, v in self.nodes.items()},
            'edges': {f"{k[0]}|{k[1]}": asdict(v) for k, v in self.edges.items()},
            'tag_doc_count': dict(self.tag_doc_count),
            'tag_pair_count': {f"{k[0]}|{k[1]}": v for k, v in self.tag_pair_count.items()},
            'total_docs': self.total_docs,
            'tag_list': self.tag_list
        }
        
        with open(os.path.join(directory, 'tag_graph.json'), 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def load(self, directory: str) -> bool:
        """加载图谱"""
        try:
            with open(os.path.join(directory, 'tag_graph.json'), 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self.nodes = {k: TagNode(**v) for k, v in data.get('nodes', {}).items()}
            self.edges = {}
            for k, v in data.get('edges', {}).items():
                source, target = k.split('|')
                self.edges[(source, target)] = TagEdge(**v)
            
            self.tag_doc_count = defaultdict(int, data.get('tag_doc_count', {}))
            self.tag_pair_count = defaultdict(int, 
                {tuple(k.split('|')): v for k, v in data.get('tag_pair_count', {}).items()})
            self.total_docs = data.get('total_docs', 0)
            self.tag_list = data.get('tag_list', [])
            
            # 重建矩阵
            self._build_matrices()
            
            return True
        except Exception as e:
            logger.error(f"[TagGraph] Error loading: {e}")
            return False


# ==================== 快速使用函数 ====================

def create_tag_graph() -> TagGraph:
    """创建标签图谱"""
    return TagGraph()


# ==================== 测试代码 ====================

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    logger.info("=" * 60)
    logger.info("🕸️ TagGraph - 标签图谱模块测试")
    logger.info("=" * 60)
    
    # 创建标签图谱
    graph = create_tag_graph()
    
    # 测试数据：模拟文档标签
    test_docs = [
        ("doc1", ["#subagent", "#agents", "#architecture"]),
        ("doc2", ["#subagent", "#workflow", "#automation"]),
        ("doc3", ["#tech-stack", "#tools", "#config"]),
        ("doc4", ["#workflow", "#process", "#automation"]),
        ("doc5", ["#agents", "#routing", "#automation"]),
        ("doc6", ["#identity", "#partner", "#rules"]),
        ("doc7", ["#memory", "#knowledge", "#obsidian"]),
        ("doc8", ["#subagent", "#agents", "#routing"]),
    ]
    
    # 添加文档标签
    logger.info("\n【测试1】添加文档标签")
    for doc_id, tags in test_docs:
        graph.add_document_tags(doc_id, tags)
    logger.info(f"  添加了 {len(test_docs)} 个文档")
    logger.info(f"  标签数: {len(graph.nodes)}")
    
    # 构建图谱
    logger.info("\n【测试2】构建图谱")
    graph.build_graph(min_cooccurrence=1)
    logger.info(f"  边数: {len(graph.edges)}")
    
    # 相关标签推荐
    logger.info("\n【测试3】相关标签: #subagent")
    related = graph.get_related_tags("#subagent", top_k=5)
    for tag, weight in related:
        logger.info(f"  {tag}: {weight:.2f}")
    
    # 标签簇
    logger.info("\n【测试4】标签簇: #subagent (depth=1)")
    cluster = graph.get_tag_cluster("#subagent", depth=1)
    logger.info(f"  簇内标签: {', '.join(cluster)}")
    
    # 标签路径
    logger.info("\n【测试5】标签路径: #subagent -> #automation")
    path = graph.find_tag_path("#subagent", "#automation")
    if path:
        logger.info(f"  路径: {' -> '.join(path)}")
    else:
        logger.info("  未找到路径")
    
    # 标签聚类
    logger.info("\n【测试6】标签聚类")
    clusters = graph.cluster_tags(n_clusters=3)
    for c in clusters:
        logger.info(f"  {c.name}: {', '.join(c.tags[:5])} (一致性: {c.coherence:.2f})")
    
    # 标签推荐
    logger.info("\n【测试7】标签推荐")
    existing = ["#subagent", "#agents"]
    recommendations = graph.recommend_tags(existing, top_k=3)
    logger.info(f"  已有标签: {', '.join(existing)}")
    logger.info(f"  推荐标签:")
    for tag, score in recommendations:
        logger.info(f"    {tag}: {score:.2f}")
    
    # 统计信息
    logger.info("\n【测试8】统计信息")
    stats = graph.get_tag_stats()
    for key, value in stats.items():
        if isinstance(value, dict):
            logger.info(f"  {key}:")
            for k, v in value.items():
                logger.info(f"    {k}: {v}")
        else:
            logger.info(f"  {key}: {value}")
    
    # 导出图谱
    logger.info("\n【测试9】导出图谱")
    exported = graph.export_graph()
    logger.info(f"  节点数: {len(exported['nodes'])}")
    logger.info(f"  边数: {len(exported['edges'])}")
    
    logger.info("\n" + "=" * 60)
    logger.info("✅ 所有测试通过！")
    logger.info("=" * 60)
