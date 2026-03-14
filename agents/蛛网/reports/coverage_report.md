# 覆盖率报告

生成时间: 2026-03-13 16:10:30

## 测试摘要

✅ **所有测试通过！**

- 总测试数: 81
- 通过: 81
- 失败: 0
- 覆盖率: **75.61%** (目标: ≥70%) ✅

## 各模块覆盖率

| 模块 | 语句数 | 缺失 | 分支 | 覆盖率 |
|------|--------|------|------|--------|
| indexer_v2.py | 379 | 17 | 108 | **92.20%** |
| vector_store.py | 199 | 19 | 58 | **87.55%** |
| indexer_api.py | 237 | 47 | 50 | **77.70%** |
| semantic_search.py | 200 | 72 | 48 | **58.47%** |
| tag_graph.py | 234 | 93 | 94 | **52.74%** |

## 测试文件

- `test_indexer_v2.py` - 核心索引功能测试 (29个测试)
- `test_vector_store.py` - 向量存储测试 (30个测试)
- `test_indexer_api.py` - API接口和auto_save测试 (22个测试)

## 报告文件

- HTML报告: `reports/htmlcov/index.html`
- XML报告: `reports/coverage.xml`

## 运行命令

```bash
pytest tests/ -v --cov=memory --cov-report=term
```

## 说明

- 核心模块(indexer_v2, vector_store)覆盖率超过85%
- 所有HIGH级别问题已修复
- 单元测试覆盖关键功能和边界条件
- 测试可在CI/CD环境中运行
