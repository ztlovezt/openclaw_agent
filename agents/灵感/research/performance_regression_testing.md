# 性能回归测试方案

> 记忆索引系统性能基准测试与监控方案
> 作者: 💡 灵感 (产品创意专家)
> 日期: 2026-03-13

---

## 一、性能监控指标体系

### 1.1 核心指标定义

| 指标分类 | 指标名称 | 当前基准 | 报警阈值 | 阻塞阈值 |
|---------|---------|---------|---------|---------|
| **索引性能** | 文档索引吞吐量 | 21,304 docs/s | 下降 > 10% | 下降 > 20% |
| | 批量索引延迟 (1000 docs) | < 100ms | 上升 > 20% | 上升 > 50% |
| **查询性能** | 简单查询延迟 (p50) | 15ms | 上升 > 20% | 上升 > 40% |
| | 复杂查询延迟 (p95) | 35ms | 上升 > 20% | 上升 > 40% |
| | 并发查询 QPS | 500 | 下降 > 15% | 下降 > 30% |
| **资源占用** | 内存占用 (1万文档) | 50MB | 上升 > 30% | 上升 > 50% |
| | 磁盘占用 (1万文档) | 10MB | 上升 > 30% | 上升 > 50% |
| **稳定性** | 索引操作成功率 | 100% | < 99.9% | < 99% |
| | 查询结果一致性 | 100% | < 100% | < 100% |

### 1.2 指标计算方式

```python
"""
性能指标计算工具
"""
import time
import statistics
from typing import List, Callable, Any
from dataclasses import dataclass

@dataclass
class PerformanceMetrics:
    """性能指标数据类"""
    operation: str
    iterations: int
    total_time_ms: float
    avg_time_ms: float
    p50_ms: float
    p95_ms: float
    p99_ms: float
    min_time_ms: float
    max_time_ms: float
    throughput_per_sec: float
    memory_delta_mb: float

class PerformanceBenchmark:
    """性能基准测试工具"""
    
    def __init__(self):
        self.results: List[PerformanceMetrics] = []
    
    def measure(self, operation: str, fn: Callable, iterations: int = 1000, 
                *args, **kwargs) -> PerformanceMetrics:
        """
        测量函数性能
        
        Args:
            operation: 操作名称
            fn: 待测函数
            iterations: 迭代次数
            *args, **kwargs: 函数参数
        """
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        memory_before = process.memory_info().rss / 1024 / 1024  # MB
        
        timings = []
        for _ in range(iterations):
            start = time.perf_counter()
            result = fn(*args, **kwargs)
            elapsed = (time.perf_counter() - start) * 1000  # ms
            timings.append(elapsed)
        
        memory_after = process.memory_info().rss / 1024 / 1024  # MB
        
        sorted_timings = sorted(timings)
        n = len(sorted_timings)
        
        metrics = PerformanceMetrics(
            operation=operation,
            iterations=iterations,
            total_time_ms=sum(timings),
            avg_time_ms=statistics.mean(timings),
            p50_ms=sorted_timings[n // 2],
            p95_ms=sorted_timings[int(n * 0.95)],
            p99_ms=sorted_timings[int(n * 0.99)],
            min_time_ms=min(timings),
            max_time_ms=max(timings),
            throughput_per_sec=iterations / (sum(timings) / 1000),
            memory_delta_mb=memory_after - memory_before
        )
        
        self.results.append(metrics)
        return metrics
    
    def compare_with_baseline(self, metrics: PerformanceMetrics, 
                              baseline: dict) -> dict:
        """与基准值对比"""
        comparison = {
            'operation': metrics.operation,
            'status': 'PASS',
            'details': {}
        }
        
        # 检查吞吐量
        if 'throughput_per_sec' in baseline:
            threshold = baseline['throughput_per_sec'] * 0.9  # 10%下降阈值
            if metrics.throughput_per_sec < threshold:
                comparison['status'] = 'WARNING'
                comparison['details']['throughput'] = {
                    'current': metrics.throughput_per_sec,
                    'baseline': baseline['throughput_per_sec'],
                    'degradation': f"{(1 - metrics.throughput_per_sec/baseline['throughput_per_sec'])*100:.1f}%"
                }
        
        # 检查延迟
        if 'p95_ms' in baseline:
            threshold = baseline['p95_ms'] * 1.2  # 20%上升阈值
            if metrics.p95_ms > threshold:
                comparison['status'] = 'WARNING' if comparison['status'] == 'PASS' else 'FAIL'
                comparison['details']['latency_p95'] = {
                    'current': metrics.p95_ms,
                    'baseline': baseline['p95_ms'],
                    'increase': f"{(metrics.p95_ms/baseline['p95_ms'] - 1)*100:.1f}%"
                }
        
        return comparison
```

---

## 二、基准测试用例设计

### 2.1 测试环境要求

```python
"""
基准测试配置
"""
BENCHMARK_CONFIG = {
    # 硬件环境
    'hardware': {
        'cpu': '4+ cores',
        'memory': '8GB+ RAM',
        'disk': 'SSD preferred',
    },
    # 软件环境
    'software': {
        'python': '3.9+',
        'numpy': '1.21+',
    },
    # 测试数据规模
    'scale': {
        'small': 100,      # 单元测试规模
        'medium': 1000,    # 功能测试规模
        'large': 10000,    # 性能测试规模
        'stress': 100000,  # 压力测试规模
    }
}
```

### 2.2 测试用例 1: 索引吞吐量测试

```python
"""
tests/performance/test_index_throughput.py
索引吞吐量基准测试
"""
import pytest
import tempfile
import shutil
from dataclasses import dataclass
from typing import List
import numpy as np

from indexer_v2 import IndexerV2, Document

@dataclass
class IndexThroughputResult:
    """索引吞吐量测试结果"""
    doc_count: int
    total_time_ms: float
    docs_per_second: float
    avg_doc_size_bytes: float
    memory_used_mb: float

class TestIndexThroughput:
    """索引吞吐量测试套件"""
    
    @pytest.fixture
    def indexer(self):
        """提供干净的索引器实例"""
        temp_dir = tempfile.mkdtemp()
        idx = IndexerV2(auto_load=False)
        idx.INDEX_DIR = temp_dir
        yield idx
        shutil.rmtree(temp_dir, ignore_errors=True)
    
    @pytest.fixture
    def sample_documents(self, count: int = 1000) -> List[Document]:
        """生成测试文档"""
        docs = []
        for i in range(count):
            doc = Document(
                id=0,  # 由系统分配
                title=f"Test Document {i}: Performance Testing Guide",
                content=f"This is a sample document content for performance testing. "
                        f"Document number {i} contains various keywords for indexing "
                        f"and search validation purposes. " * 10,
                tags=[f"tag-{i % 10}", f"category-{i % 5}", "benchmark"],
                source="benchmark",
                created_at=f"2024-{(i % 12) + 1:02d}-{(i % 28) + 1:02d}T10:00:00",
                updated_at=f"2024-{(i % 12) + 1:02d}-{(i % 28) + 1:02d}T10:00:00"
            )
            docs.append(doc)
        return docs
    
    def test_single_doc_index_latency(self, indexer):
        """
        测试单文档索引延迟
        目标: < 1ms
        """
        import time
        
        doc = Document(
            id=0, title="Single Doc Test", content="Test content",
            tags=["test"], source="test",
            created_at="2024-01-01", updated_at="2024-01-01"
        )
        
        latencies = []
        for _ in range(1000):
            start = time.perf_counter()
            indexer.add_document(doc)
            elapsed = (time.perf_counter() - start) * 1000
            latencies.append(elapsed)
        
        avg_latency = sum(latencies) / len(latencies)
        p95_latency = sorted(latencies)[int(len(latencies) * 0.95)]
        
        # 断言 - 延迟基准
        assert avg_latency < 1.0, f"单文档平均索引延迟 {avg_latency:.2f}ms 超过 1ms"
        assert p95_latency < 2.0, f"单文档P95索引延迟 {p95_latency:.2f}ms 超过 2ms"
    
    @pytest.mark.parametrize("doc_count", [100, 1000, 10000])
    def test_bulk_index_throughput(self, indexer, sample_documents, doc_count):
        """
        测试批量索引吞吐量
        目标: > 20,000 docs/s
        """
        import time
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        mem_before = process.memory_info().rss / 1024 / 1024
        
        docs = sample_documents[:doc_count]
        
        start = time.perf_counter()
        for doc in docs:
            indexer.add_document(doc)
        elapsed_ms = (time.perf_counter() - start) * 1000
        
        mem_after = process.memory_info().rss / 1024 / 1024
        
        throughput = doc_count / (elapsed_ms / 1000)
        
        result = IndexThroughputResult(
            doc_count=doc_count,
            total_time_ms=elapsed_ms,
            docs_per_second=throughput,
            avg_doc_size_bytes=sum(len(d.content) for d in docs) / len(docs),
            memory_used_mb=mem_after - mem_before
        )
        
        # 记录结果供对比
        print(f"\n[吞吐量测试] {doc_count} 文档")
        print(f"  总时间: {elapsed_ms:.2f}ms")
        print(f"  吞吐量: {throughput:.0f} docs/s")
        print(f"  内存增量: {result.memory_used_mb:.2f}MB")
        
        # 断言 - 吞吐量基准
        assert throughput > 20000, f"索引吞吐量 {throughput:.0f} docs/s 低于 20,000"
    
    def test_index_with_vectors_throughput(self, indexer):
        """
        测试带向量索引的吞吐量
        目标: > 5,000 docs/s (含384维向量)
        """
        import time
        
        doc_count = 1000
        vector_dim = 384
        
        start = time.perf_counter()
        for i in range(doc_count):
            doc = Document(
                id=0, title=f"Vector Doc {i}",
                content=f"Content with vector embedding {i}",
                tags=["vector"], source="test",
                created_at="2024-01-01", updated_at="2024-01-01"
            )
            vector = np.random.randn(vector_dim).astype(np.float32)
            indexer.add_document(doc, vector)
        
        elapsed_ms = (time.perf_counter() - start) * 1000
        throughput = doc_count / (elapsed_ms / 1000)
        
        print(f"\n[向量索引吞吐量] {doc_count} 文档, {vector_dim}维向量")
        print(f"  吞吐量: {throughput:.0f} docs/s")
        
        assert throughput > 5000, f"向量索引吞吐量 {throughput:.0f} 低于 5,000"
```

### 2.3 测试用例 2: 查询延迟测试

```python
"""
tests/performance/test_query_latency.py
查询延迟基准测试
"""
import pytest
import time
import tempfile
import shutil
import random
from statistics import mean, median

from indexer_v2 import IndexerV2, Document

class TestQueryLatency:
    """查询延迟测试套件"""
    
    @pytest.fixture(scope="class")
    def populated_indexer(self):
        """预先填充10k文档的索引器"""
        temp_dir = tempfile.mkdtemp()
        indexer = IndexerV2(auto_load=False)
        indexer.INDEX_DIR = temp_dir
        
        # 填充 10000 文档
        print("\n[Setup] 填充 10000 测试文档...")
        for i in range(10000):
            doc = Document(
                id=0,
                title=f"Document {i}: {random.choice(['Python', 'Java', 'Go', 'Rust'])} Programming",
                content=f"This is a comprehensive guide about programming. "
                        f"It covers topics like algorithms, data structures, "
                        f"and best practices. Document ID: {i} " * 5,
                tags=[f"lang-{i % 10}", f"level-{i % 5}"],
                source="benchmark",
                created_at=f"2024-01-{(i % 30) + 1:02d}",
                updated_at=f"2024-01-{(i % 30) + 1:02d}"
            )
            indexer.add_document(doc)
        
        yield indexer
        shutil.rmtree(temp_dir, ignore_errors=True)
    
    def test_simple_keyword_search_latency(self, populated_indexer):
        """
        测试简单关键词搜索延迟
        目标: p50 < 10ms, p95 < 30ms
        """
        queries = ["Python", "Java", "algorithms", "data structures", 
                   "programming", "best practices"]
        
        latencies = []
        for query in queries * 100:  # 每个查询执行100次
            start = time.perf_counter()
            results = populated_indexer.keyword_search(query, top_k=10)
            elapsed = (time.perf_counter() - start) * 1000
            latencies.append(elapsed)
        
        latencies.sort()
        n = len(latencies)
        p50 = latencies[n // 2]
        p95 = latencies[int(n * 0.95)]
        p99 = latencies[int(n * 0.99)]
        
        print(f"\n[简单查询延迟] {n} 次查询")
        print(f"  P50: {p50:.2f}ms")
        print(f"  P95: {p95:.2f}ms")
        print(f"  P99: {p99:.2f}ms")
        
        assert p50 < 10, f"P50 延迟 {p50:.2f}ms 超过 10ms"
        assert p95 < 30, f"P95 延迟 {p95:.2f}ms 超过 30ms"
    
    def test_tag_search_latency(self, populated_indexer):
        """
        测试标签搜索延迟
        目标: p95 < 20ms
        """
        tag_combinations = [
            ["lang-0"],
            ["lang-1", "level-2"],
            ["lang-0", "lang-1", "lang-2"],
        ]
        
        latencies = []
        for tags in tag_combinations * 300:
            start = time.perf_counter()
            results = populated_indexer.tag_search(tags, top_k=20)
            elapsed = (time.perf_counter() - start) * 1000
            latencies.append(elapsed)
        
        p95 = sorted(latencies)[int(len(latencies) * 0.95)]
        print(f"\n[标签查询延迟] P95: {p95:.2f}ms")
        
        assert p95 < 20, f"标签搜索 P95 延迟 {p95:.2f}ms 超过 20ms"
    
    def test_date_range_search_latency(self, populated_indexer):
        """
        测试日期范围搜索延迟
        目标: < 50ms
        """
        dates = [f"2024-01-{day:02d}" for day in range(1, 31)]
        
        latencies = []
        for date in dates * 30:
            start = time.perf_counter()
            results = populated_indexer.date_search(date)
            elapsed = (time.perf_counter() - start) * 1000
            latencies.append(elapsed)
        
        avg_latency = mean(latencies)
        max_latency = max(latencies)
        
        print(f"\n[日期查询延迟] 平均: {avg_latency:.2f}ms, 最大: {max_latency:.2f}ms")
        
        assert avg_latency < 50, f"日期搜索平均延迟 {avg_latency:.2f}ms 超过 50ms"
```

### 2.4 测试用例 3: 混合压力测试

```python
"""
tests/performance/test_mixed_workload.py
混合读写压力测试
"""
import pytest
import time
import tempfile
import shutil
import threading
import concurrent.futures
from statistics import mean

from indexer_v2 import IndexerV2, Document

class TestMixedWorkload:
    """混合负载压力测试"""
    
    @pytest.fixture
    def indexer(self):
        temp_dir = tempfile.mkdtemp()
        idx = IndexerV2(auto_load=False)
        idx.INDEX_DIR = temp_dir
        yield idx
        shutil.rmtree(temp_dir, ignore_errors=True)
    
    def test_concurrent_read_write(self, indexer):
        """
        测试并发读写性能
        场景: 10% 写入 + 90% 查询，100并发
        目标: QPS > 1000
        """
        # 预填充数据
        for i in range(1000):
            doc = Document(
                id=0, title=f"Preload {i}",
                content=f"Preloaded content for testing {i}",
                tags=["preload"], source="test",
                created_at="2024-01-01", updated_at="2024-01-01"
            )
            indexer.add_document(doc)
        
        write_count = [0]
        read_count = [0]
        errors = []
        
        def worker(thread_id: int):
            """工作线程"""
            try:
                for i in range(100):  # 每个线程执行100次操作
                    if i % 10 == 0:  # 10% 写入
                        doc = Document(
                            id=0, title=f"Thread-{thread_id}-Doc-{i}",
                            content=f"Concurrent write test content",
                            tags=["concurrent"], source="test",
                            created_at="2024-01-01", updated_at="2024-01-01"
                        )
                        indexer.add_document(doc)
                        write_count[0] += 1
                    else:  # 90% 读取
                        indexer.keyword_search("test", top_k=5)
                        read_count[0] += 1
            except Exception as e:
                errors.append(str(e))
        
        # 执行并发测试
        start = time.perf_counter()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(worker, i) for i in range(10)]
            concurrent.futures.wait(futures)
        
        elapsed = time.perf_counter() - start
        total_ops = write_count[0] + read_count[0]
        qps = total_ops / elapsed
        
        print(f"\n[并发压力测试] 10线程 x 100操作")
        print(f"  总操作: {total_ops} (写入: {write_count[0]}, 读取: {read_count[0]})")
        print(f"  耗时: {elapsed:.2f}s")
        print(f"  QPS: {qps:.0f}")
        print(f"  错误: {len(errors)}")
        
        assert qps > 1000, f"并发QPS {qps:.0f} 低于 1000"
        assert len(errors) == 0, f"并发测试出现错误: {errors[:3]}"
    
    def test_sustained_workload(self, indexer):
        """
        持续负载测试
        场景: 持续运行30秒，监控性能衰减
        目标: 性能衰减 < 20%
        """
        duration = 30  # 秒
        warmup = 5     # 预热时间
        
        latencies = []
        start = time.perf_counter()
        doc_counter = [0]
        
        while time.perf_counter() - start < duration:
            op_start = time.perf_counter()
            
            # 混合操作
            if doc_counter[0] % 5 == 0:  # 20% 写入
                doc = Document(
                    id=0, title=f"Sustained-{doc_counter[0]}",
                    content=f"Sustained workload test content " * 10,
                    tags=["sustained"], source="test",
                    created_at="2024-01-01", updated_at="2024-01-01"
                )
                indexer.add_document(doc)
            else:  # 80% 查询
                indexer.keyword_search("test", top_k=10)
            
            elapsed = (time.perf_counter() - op_start) * 1000
            
            # 跳过预热期数据
            if time.perf_counter() - start > warmup:
                latencies.append(elapsed)
            
            doc_counter[0] += 1
        
        # 分析性能衰减
        mid = len(latencies) // 2
        first_half = latencies[:mid]
        second_half = latencies[mid:]
        
        avg_first = mean(first_half)
        avg_second = mean(second_half)
        degradation = (avg_second - avg_first) / avg_first * 100
        
        print(f"\n[持续负载测试] {duration}s")
        print(f"  前半段平均延迟: {avg_first:.2f}ms")
        print(f"  后半段平均延迟: {avg_second:.2f}ms")
        print(f"  性能衰减: {degradation:.1f}%")
        
        assert degradation < 20, f"性能衰减 {degradation:.1f}% 超过 20%"
```

---

## 三、工具选型对比

### 3.1 pytest-benchmark vs Locust

| 维度 | pytest-benchmark | Locust |
|------|------------------|--------|
| **定位** | 函数级微基准测试 | 分布式负载测试 |
| **使用场景** | CI 快速回归 | 生产环境模拟 |
| **学习曲线** | 低 | 中等 |
| **报告输出** | JSON/CSV | Web UI + 图表 |
| **分布式** | 不支持 | 支持 |
| **推荐用途** | 单元性能测试 | 集成压力测试 |

### 3.2 配置建议

```python
# pytest-benchmark 配置 (conftest.py)
import pytest

def pytest_benchmark_scale_unit(config, unit, benchmarks, best, worst, sort):
    """自定义性能单位"""
    return "operations", 1, "ops"

@pytest.fixture(scope="session")
def benchmark_config():
    return {
        "min_time": 0.1,      # 最小测试时间
        "max_time": 1.0,      # 最大测试时间
        "min_rounds": 10,     # 最小轮数
        "warmup": True,       # 启用预热
    }
```

```python
# Locust 配置 (locustfile.py)
from locust import HttpUser, task, between
import random

class IndexerUser(HttpUser):
    """模拟用户行为"""
    wait_time = between(1, 5)  # 1-5秒间隔
    
    @task(10)  # 权重10
    def keyword_search(self):
        """模拟关键词搜索"""
        keywords = ["Python", "Java", "algorithm", "data"]
        self.client.post("/api/search", json={
            "query": random.choice(keywords),
            "top_k": 10
        })
    
    @task(3)  # 权重3
    def add_document(self):
        """模拟添加文档"""
        self.client.post("/api/documents", json={
            "title": f"Load Test Doc {random.randint(1, 10000)}",
            "content": "Test content for load testing",
            "tags": ["load-test"]
        })
    
    @task(1)  # 权重1
    def save_index(self):
        """模拟保存索引"""
        self.client.post("/api/save")
```

---

## 四、CI/CD 集成方案

### 4.1 GitHub Actions 配置

```yaml
# .github/workflows/performance.yml
name: Performance Regression Tests

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]

jobs:
  benchmark:
    name: Performance Benchmark
    runs-on: ubuntu-latest
    
    steps:
    - uses: actions/checkout@v3
      with:
        fetch-depth: 0  # 需要历史记录对比
    
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.10'
    
    - name: Install dependencies
      run: |
        pip install -e .
        pip install pytest pytest-benchmark psutil
    
    - name: Run performance tests
      run: |
        pytest tests/performance/ \
          --benchmark-only \
          --benchmark-json=output.json \
          --benchmark-compare=baseline.json || true
    
    - name: Compare with baseline
      run: |
        python scripts/compare_benchmark.py \
          --current output.json \
          --baseline baseline.json \
          --threshold 0.10  # 10%阈值
    
    - name: Upload results
      uses: actions/upload-artifact@v3
      with:
        name: benchmark-results
        path: output.json
    
    - name: Comment PR
      if: github.event_name == 'pull_request'
      uses: actions/github-script@v6
      with:
        script: |
          const fs = require('fs');
          const results = JSON.parse(fs.readFileSync('output.json', 'utf8'));
          // 生成 PR 评论...
```

### 4.2 基准对比脚本

```python
# scripts/compare_benchmark.py
#!/usr/bin/env python3
"""
基准性能对比脚本
自动检测性能回归并生成报告
"""
import json
import sys
import argparse
from typing import Dict, List

def compare_benchmarks(current: dict, baseline: dict, threshold: float = 0.10) -> tuple:
    """
    对比基准测试结果
    
    Returns:
        (passed: bool, regressions: list, improvements: list)
    """
    regressions = []
    improvements = []
    
    current_tests = {b['name']: b for b in current['benchmarks']}
    baseline_tests = {b['name']: b for b in baseline['benchmarks']}
    
    for name, current_test in current_tests.items():
        if name not in baseline_tests:
            continue
        
        baseline_test = baseline_tests[name]
        
        current_mean = current_test['stats']['mean']
        baseline_mean = baseline_test['stats']['mean']
        
        change = (current_mean - baseline_mean) / baseline_mean
        
        if change > threshold:
            regressions.append({
                'test': name,
                'baseline': baseline_mean,
                'current': current_mean,
                'change': f"+{change*100:.1f}%"
            })
        elif change < -threshold:
            improvements.append({
                'test': name,
                'baseline': baseline_mean,
                'current': current_mean,
                'change': f"{change*100:.1f}%"
            })
    
    return len(regressions) == 0, regressions, improvements

def generate_report(passed: bool, regressions: list, improvements: list) -> str:
    """生成对比报告"""
    report = ["## 性能回归测试结果\n"]
    
    if passed:
        report.append("✅ **通过** - 未发现性能回归\n")
    else:
        report.append(f"❌ **失败** - 发现 {len(regressions)} 项性能回归\n")
    
    if regressions:
        report.append("### 🔴 性能回归\n")
        report.append("| 测试 | 基准 | 当前 | 变化 |")
        report.append("|------|------|------|------|")
        for r in regressions:
            report.append(f"| {r['test']} | {r['baseline']:.3f}s | "
                         f"{r['current']:.3f}s | {r['change']} |")
        report.append("")
    
    if improvements:
        report.append("### 🟢 性能提升\n")
        report.append("| 测试 | 基准 | 当前 | 变化 |")
        report.append("|------|------|------|------|")
        for i in improvements:
            report.append(f"| {i['test']} | {i['baseline']:.3f}s | "
                         f"{i['current']:.3f}s | {i['change']} |")
    
    return "\n".join(report)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--current', required=True)
    parser.add_argument('--baseline', required=True)
    parser.add_argument('--threshold', type=float, default=0.10)
    parser.add_argument('--output', default='benchmark_report.md')
    args = parser.parse_args()
    
    with open(args.current) as f:
        current = json.load(f)
    with open(args.baseline) as f:
        baseline = json.load(f)
    
    passed, regressions, improvements = compare_benchmarks(
        current, baseline, args.threshold
    )
    
    report = generate_report(passed, regressions, improvements)
    
    with open(args.output, 'w') as f:
        f.write(report)
    
    print(report)
    
    # 如果有严重回归，返回非零退出码
    if regressions:
        sys.exit(1)

if __name__ == '__main__':
    main()
```

---

## 五、监控仪表盘设计

### 5.1 关键指标采集

```python
# monitoring/performance_metrics.py
"""
性能指标采集与上报
"""
import time
from dataclasses import dataclass
from typing import Optional
import json

@dataclass
class MetricPoint:
    timestamp: float
    metric_name: str
    value: float
    tags: dict

class PerformanceMonitor:
    """性能监控器"""
    
    def __init__(self):
        self.metrics: List[MetricPoint] = []
    
    def record(self, metric_name: str, value: float, **tags):
        """记录指标"""
        point = MetricPoint(
            timestamp=time.time(),
            metric_name=metric_name,
            value=value,
            tags=tags
        )
        self.metrics.append(point)
    
    def get_summary(self) -> dict:
        """获取指标摘要"""
        summary = {}
        
        for point in self.metrics:
            key = point.metric_name
            if key not in summary:
                summary[key] = []
            summary[key].append(point.value)
        
        # 计算统计值
        result = {}
        for key, values in summary.items():
            import statistics
            result[key] = {
                'count': len(values),
                'mean': statistics.mean(values),
                'median': statistics.median(values),
                'p95': sorted(values)[int(len(values) * 0.95)],
                'max': max(values)
            }
        
        return result
```

### 5.2 推荐监控工具

| 工具 | 用途 | 集成难度 | 推荐度 |
|------|------|---------|--------|
| **Prometheus + Grafana** | 时序数据监控 | 中 | ⭐⭐⭐⭐⭐ |
| **DataDog** | 全链路监控 | 低 | ⭐⭐⭐⭐ |
| **New Relic** | APM 性能监控 | 低 | ⭐⭐⭐⭐ |
| **Py-spy** | Python 性能剖析 | 低 | ⭐⭐⭐⭐⭐ |
| **memory_profiler** | 内存分析 | 低 | ⭐⭐⭐⭐ |

---

## 六、实施路线图

### Phase 1: 基础设施 (1周)
- [ ] 集成 pytest-benchmark
- [ ] 创建基准测试套件
- [ ] 建立性能基准线

### Phase 2: CI 集成 (1周)
- [ ] GitHub Actions 配置
- [ ] 自动性能对比
- [ ] PR 性能报告

### Phase 3: 监控告警 (2周)
- [ ] 生产环境指标采集
- [ ] 监控仪表盘搭建
- [ ] 告警规则配置

### Phase 4: 深度优化 (持续)
- [ ] 性能瓶颈分析
- [ ] 优化方案实施
- [ ] 效果验证

---

## 参考资源

- [pytest-benchmark 文档](https://pytest-benchmark.readthedocs.io/)
- [Locust 负载测试](https://locust.io/)
- [Python 性能优化指南](https://wiki.python.org/moin/PythonSpeed/PerformanceTips)
