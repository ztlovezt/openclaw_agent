#!/bin/bash
# 测试运行脚本

echo "🕸️ 蛛网索引系统 - 运行单元测试"
echo "================================"

# 进入工作目录
cd "$(dirname "$0")/.."

# 检查pytest是否安装
if ! command -v pytest &> /dev/null; then
    echo "❌ pytest未安装，正在安装..."
    pip install pytest pytest-cov -q
fi

# 运行测试并生成覆盖率报告
echo ""
echo "📊 运行测试并生成覆盖率报告..."
echo ""

pytest tests/ \
    -v \
    --cov=memory \
    --cov-report=term-missing \
    --cov-report=html:reports/htmlcov \
    --cov-report=xml:reports/coverage.xml \
    --cov-fail-under=70

# 检查测试结果
if [ $? -eq 0 ]; then
    echo ""
    echo "✅ 所有测试通过！"
    echo ""
    echo "📈 覆盖率报告位置:"
    echo "   - HTML: reports/htmlcov/index.html"
    echo "   - XML: reports/coverage.xml"
    echo ""
    
    # 生成Markdown报告
    echo "# 覆盖率报告" > reports/coverage_report.md
    echo "" >> reports/coverage_report.md
    echo "生成时间: $(date '+%Y-%m-%d %H:%M:%S')" >> reports/coverage_report.md
    echo "" >> reports/coverage_report.md
    echo "## 测试摘要" >> reports/coverage_report.md
    echo "" >> reports/coverage_report.md
    
    # 运行测试并获取结果
    pytest tests/ --cov=memory --cov-report=term 2>&1 | tail -20 >> reports/coverage_report.md
    
    echo "📝 Markdown报告已生成: reports/coverage_report.md"
else
    echo ""
    echo "❌ 测试失败，请检查错误信息"
    exit 1
fi
