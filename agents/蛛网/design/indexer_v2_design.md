# 全局记忆索引增强 v2.0 设计方案

**Agent**: 🕸️ 蛛网  
**日期**: 2026-03-13  
**版本**: v2.0  
**状态**: 设计完成

---

## 1. 设计目标

### 1.1 背景
当前记忆系统（v1）基于简单的关键词匹配和标签索引，存在以下局限：
- 无法处理语义相似但关键词不同的查询
- 检索速度随记忆量增长而下降
- 缺乏关联性分析和知识图谱能力
- 不支持增量更新，每次需全量重建索引

### 1.2 目标
构建支持语义检索的全局记忆索引系统 v2.0：

| 目标 | 指标 | 现状 |
|------|------|------|
| 查询性能 | < 100ms | ~500ms |
| 语义召回 | 85%+ | 仅关键词匹配 |
| 增量更新 | 支持 | 全量重建 |
| 关联发现 | 自动 | 无 |

---

## 2. 系统架构

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                    Indexer API Layer                        │
│              indexer_api.py - 统一接口入口                    │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│                   Search Coordinator                        │
│              混合检索协调器（关键词 + 语义）                   │
└─────────────────────────────────────────────────────────────┘
                              ↓
        ┌─────────────────────┼─────────────────────┐
        ↓                     ↓                     ↓
┌───────────────┐    ┌───────────────┐    ┌───────────────┐
│  Inverted     │    │   Semantic    │    │    Tag        │
│  Index v2     │    │   Search      │    │   Graph       │
│               │    │               │    │               │
│ indexer_v2.py │    │semantic_search│    │  tag_graph.py │
│ • 倒排索引     │    │ • 向量检索     │    │ • 共现分析     │
│ • 正向索引     │    │ • 相似度计算   │    │ • 知识图谱     │
│ • 多层级索引   │    │ • 语义缓存     │    │ • 关联推荐     │
└───────────────┘    └───────┬───────┘    └───────────────┘
                             ↓
                    ┌───────────────┐
                    │ Vector Store  │
                    │               │
                    │ vector_store  │
                    │ • numpy存储    │
                    │ • 余弦相似度   │
                    │ • 量化压缩     │
                    └───────────────┘
```

### 2.2 核心组件

| 组件 | 文件 | 职责 |
|------|------|------|
| **索引引擎v2** | `indexer_v2.py` | 多层级索引、倒排+正向双模式、增量更新 |
| **语义检索** | `semantic_search.py` | 向量检索、余弦相似度、语义缓存 |
| **向量存储** | `vector_store.py` | numpy向量存储、相似度计算、量化压缩 |
| **标签图谱** | `tag_graph.py` | 标签共现分析、知识图谱、关联推荐 |
| **集成接口** | `indexer_api.py` | 统一API、向后兼容v1、查询协调 |

---

## 3. 索引结构设计

### 3.1 多层级索引

```python
# 三层索引架构
class MultiLevelIndex:
    """
    ┌─────────────────────────────────────────┐
    │  Level 1: 时间索引 (Date Index)         │
    │  ├── 2026-03/                           │
    │  │   ├── 2026-03-13                     │
    │  │   └── 2026-03-12                     │
    │  └── 2026-02/                           │
    └─────────────────────────────────────────┘
                              ↓
    ┌─────────────────────────────────────────┐
    │  Level 2: 主题索引 (Topic Index)        │
    │  ├── #workflow                          │
    │  ├── #tech-stack                        │
    │  └── #subagent                          │
    └─────────────────────────────────────────┘
                              ↓
    ┌─────────────────────────────────────────┐
    │  Level 3: 标签索引 (Tag Index)          │
    │  ├── #identity                          │
    │  ├── #partner                           │
    │  └── ...                                │
    └─────────────────────────────────────────┘
    """
    date_index: Dict[str, Set[int]]      # 日期 -> 文档ID
    topic_index: Dict[str, Set[int]]     # 主题 -> 文档ID  
    tag_index: Dict[str, Set[int]]       # 标签 -> 文档ID
```

### 3.2 倒排索引 + 正向索引

```python
class DualModeIndex:
    """
    倒排索引 (Inverted Index)
    ├── term_dict: Dict[str, List[int]]   # 词项 -> 文档ID列表
    ├── term_freq: Dict[str, int]         # 词项频率
    └── doc_freq: Dict[str, int]          # 文档频率
    
    正向索引 (Forward Index)  
    ├── doc_store: Dict[int, Document]    # 文档ID -> 完整文档
    ├── doc_vectors: Dict[int, np.array]  # 文档ID -> 向量
    └── doc_metadata: Dict[int, Meta]     # 文档ID -> 元数据
    """
```

### 3.3 向量索引设计

```python
class VectorIndex:
    """
    向量存储结构
    
    ┌─────────────────────────────────────────────┐
    │  vectors.npy - 文档向量矩阵 (N x D)          │
    │  ├── N: 文档数量                             │
    │  └── D: 向量维度 (默认 384)                  │
    └─────────────────────────────────────────────┘
    
    ┌─────────────────────────────────────────────┐
    │  vector_index.json - 向量索引映射            │
    │  ├── doc_id_to_idx: {doc_id: array_idx}     │
    │  └── idx_to_doc_id: {array_idx: doc_id}     │
    └─────────────────────────────────────────────┘
    
    相似度计算: 余弦相似度
    similarity = dot(q, d) / (norm(q) * norm(d))
    """
    dimension: int = 384          # 向量维度
    metric: str = "cosine"        # 距离度量
    quantization: bool = True     # 量化压缩
```

---

## 4. 核心算法设计

### 4.1 向量生成（简化版）

由于离线环境，使用基于统计的伪向量生成：

```python
def generate_document_vector(text: str, vocab_size: int = 10000) -> np.ndarray:
    """
    基于TF-IDF的伪向量生成
    
    步骤:
    1. 分词并统计词频
    2. 计算TF-IDF权重
    3. 投影到固定维度空间
    4. L2归一化
    
    输出: D维单位向量
    """
    # 使用哈希技巧生成固定维度向量
    vector = np.zeros(dimension)
    for word in tokenize(text):
        hash_val = hash(word) % vocab_size
        weight = tf_idf(word, text)
        vector[hash_val % dimension] += weight
    
    return normalize(vector)
```

### 4.2 混合检索算法

```python
def hybrid_search(query: str, alpha: float = 0.5, top_k: int = 10):
    """
    混合检索: 融合关键词和语义结果
    
    参数:
        alpha: 语义权重 (0=纯关键词, 1=纯语义)
        top_k: 返回结果数
    
    算法:
        scores = (1 - alpha) * keyword_scores + alpha * semantic_scores
    """
    # 1. 关键词检索 (BM25)
    keyword_results = bm25_search(query, top_k=top_k*2)
    
    # 2. 语义检索 (向量相似度)
    semantic_results = vector_search(query, top_k=top_k*2)
    
    # 3. 融合排序 (RRF - Reciprocal Rank Fusion)
    combined_scores = rrf_fusion(keyword_results, semantic_results)
    
    return sorted(combined_scores.items(), key=lambda x: -x[1])[:top_k]
```

### 4.3 标签共现图谱

```python
class TagGraph:
    """
    标签共现分析
    
    构建共现矩阵:
        cooccur[tag1][tag2] = count(tag1 & tag2同时出现)
    
    计算关联强度:
        strength = PMI(tag1, tag2) = log(P(tag1,tag2) / (P(tag1)*P(tag2)))
    
    推荐相关标签:
        related_tags = top_k(strength[tag])
    """
    cooccurrence_matrix: np.ndarray  # 共现矩阵
    pmi_matrix: np.ndarray           # PMI矩阵
    graph: nx.Graph                  # 网络图
```

### 4.4 增量更新机制

```python
def incremental_update(new_documents: List[Document]):
    """
    增量更新流程
    
    1. 新文档向量化
    2. 更新倒排索引 (追加term postings)
    3. 更新正向索引 (追加doc vectors)
    4. 更新标签图谱 (更新共现计数)
    5. 更新元数据索引
    6. 持久化变更
    
    复杂度: O(N_new) 而非 O(N_all)
    """
    pass
```

---

## 5. 存储设计

### 5.1 文件结构

```
~/.openclaw/workspace/index/
├── indexer_v2/                    # v2索引主目录
│   ├── metadata.json              # 索引元数据
│   ├── inverted_index.json        # 倒排索引
│   ├── forward_index.json         # 正向索引
│   ├── vectors.npy                # 向量矩阵
│   ├── vector_index.json          # 向量索引映射
│   ├── tag_graph.json             # 标签图谱数据
│   └── checkpoints/               # 增量检查点
│       ├── checkpoint_001.json
│       └── checkpoint_002.json
└── legacy/                        # v1索引备份
    └── indexer_v1_backup.json
```

### 5.2 数据结构

```python
# metadata.json
{
    "version": "2.0.0",
    "created_at": "2026-03-13T14:00:00",
    "updated_at": "2026-03-13T15:30:00",
    "document_count": 156,
    "vector_dimension": 384,
    "index_stats": {
        "unique_terms": 2450,
        "unique_tags": 42,
        "avg_doc_length": 320
    }
}

# inverted_index.json
{
    "terms": {
        "workflow": [1, 5, 12, 23, 45],
        "subagent": [3, 8, 15, 45],
        "..."
    },
    "term_freq": {"workflow": 56, "subagent": 34},
    "doc_freq": {"workflow": 23, "subagent": 18}
}

# tag_graph.json
{
    "nodes": [
        {"id": "#workflow", "count": 23, "category": "workflow"},
        {"id": "#subagent", "count": 18, "category": "agents"}
    ],
    "edges": [
        {"source": "#workflow", "target": "#subagent", "weight": 0.85, "pmi": 1.2}
    ]
}
```

---

## 6. API 设计

### 6.1 v2 API（新功能）

```python
class IndexerV2API:
    """索引系统v2统一接口"""
    
    # 索引管理
    def build_index(self, documents: List[Document]) -> IndexStats
    def incremental_update(self, documents: List[Document]) -> UpdateResult
    def optimize_index(self) -> None                    # 索引优化
    
    # 检索功能
    def search(self, query: str, mode: SearchMode = HYBRID, top_k: int = 10) -> List[Result]
    def semantic_search(self, query: str, top_k: int = 10) -> List[Result]
    def tag_search(self, tags: List[str]) -> List[Result]
    
    # 图谱功能
    def get_related_tags(self, tag: str, top_k: int = 5) -> List[TagRelation]
    def get_tag_cluster(self, tag: str) -> List[str]
    def find_tag_path(self, from_tag: str, to_tag: str) -> List[str]
    
    # 分析功能
    def get_index_stats(self) -> IndexStats
    def get_tag_stats(self) -> TagStats
```

### 6.2 v1 兼容层

```python
class IndexerV1Compat:
    """v1 API兼容层"""
    
    # 完全兼容v1接口
    def search(self, query: str, top_k: int = 5, min_score: float = 0.1) -> List[SearchResult]:
        # 内部调用v2 API，但返回v1格式
        v2_results = self.v2_api.search(query, mode=KEYWORD, top_k=top_k)
        return self._convert_to_v1_format(v2_results)
    
    def get_entries_by_tag(self, tag: str) -> List[MemoryEntry]:
        # 内部使用v2标签索引
        return self.v2_api.tag_search([tag])
```

---

## 7. 性能优化策略

### 7.1 查询优化

| 优化点 | 策略 | 预期效果 |
|--------|------|----------|
| 索引缓存 | LRU缓存热点term | -60% IO |
| 向量量化 | int8量化，4倍压缩 | -75% 内存 |
| 预过滤 | 先标签过滤再语义检索 | -50% 计算 |
| 并行检索 | 多线程索引扫描 | -40% 延迟 |

### 7.2 存储优化

| 优化点 | 策略 | 预期效果 |
|--------|------|----------|
| 增量持久化 | 只写变更 | -90% IO |
| 压缩存储 | msgpack替代json | -60% 空间 |
| 内存映射 | mmap加载向量 | 即时加载 |

---

## 8. 向后兼容方案

### 8.1 兼容策略

```
                     ┌─────────────────┐
                     │   Application   │
                     └────────┬────────┘
                              │
            ┌─────────────────┼─────────────────┐
            ↓                 ↓                 ↓
    ┌───────────────┐ ┌───────────────┐ ┌───────────────┐
    │   V1 API      │ │  V2 API       │ │  Migration    │
    │  (Legacy)     │ │  (New)        │ │  Tool         │
    └───────┬───────┘ └───────┬───────┘ └───────┬───────┘
            │                 │                 │
            └─────────────────┼─────────────────┘
                              ↓
                    ┌─────────────────┐
                    │  Indexer Core   │
                    │    (V2)         │
                    └─────────────────┘
```

### 8.2 迁移方案

```python
def migrate_v1_to_v2(v1_index_path: str, v2_index_path: str):
    """
    v1到v2的自动迁移
    
    步骤:
    1. 读取v1索引数据
    2. 重新生成向量表示
    3. 构建v2多层索引
    4. 生成标签图谱
    5. 验证数据完整性
    6. 原子性替换
    """
    pass
```

---

## 9. 测试策略

### 9.1 单元测试

| 模块 | 测试点 | 数量 |
|------|--------|------|
| indexer_v2 | 索引构建、更新、查询 | 15 |
| semantic_search | 向量生成、相似度计算 | 10 |
| vector_store | 存储读写、量化 | 8 |
| tag_graph | 共现分析、路径查找 | 10 |
| indexer_api | API接口、兼容性 | 12 |

### 9.2 性能测试

| 场景 | 指标 | 目标 |
|------|------|------|
| 1000文档索引 | 构建时间 | < 5s |
| 1000文档查询 | P99延迟 | < 100ms |
| 增量更新 | 100文档 | < 500ms |
| 内存占用 | 1000文档 | < 100MB |

---

## 10. 实施计划

### Phase 1: 核心引擎 (Day 1)
- [x] 索引引擎v2 (indexer_v2.py)
- [x] 向量存储 (vector_store.py)
- [x] 语义检索 (semantic_search.py)

### Phase 2: 高级功能 (Day 1)
- [x] 标签图谱 (tag_graph.py)
- [x] 集成接口 (indexer_api.py)

### Phase 3: 测试验证 (Day 1)
- [x] 单元测试
- [x] 性能测试
- [x] 兼容性测试

### Phase 4: 文档交付 (Day 1)
- [x] 设计文档
- [x] 测试报告
- [x] 工作记录

---

## 11. 风险评估

| 风险 | 概率 | 影响 | 缓解措施 |
|------|------|------|----------|
| 向量质量不足 | 中 | 高 | 使用TF-IDF + SVD改进 |
| 存储空间膨胀 | 低 | 中 | 量化压缩 + 定期清理 |
| v1兼容性问题 | 低 | 高 | 完整单元测试覆盖 |
| 性能不达标 | 低 | 高 | 缓存 + 预过滤优化 |

---

## 12. 结论

本设计方案提供了一个完整、可扩展的全局记忆索引系统 v2.0：

1. **多层级索引**支持时间、主题、标签三维检索
2. **双模式索引**结合倒排索引的效率和正向索引的灵活性
3. **语义检索**通过向量相似度捕获语义关联
4. **标签图谱**实现知识关联和推荐
5. **增量更新**确保系统可维护性
6. **向后兼容**保障平滑迁移

预计实施后：
- 查询性能提升 **5x** (<100ms)
- 语义召回率提升 **40%**
- 存储效率提升 **60%**

---

*设计完成时间: 2026-03-13 14:00*
*设计者: 🕸️ 蛛网 - Web爬虫/信息处理专家*
