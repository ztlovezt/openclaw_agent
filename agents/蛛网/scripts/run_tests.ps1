# 测试运行脚本 (PowerShell)
# 蛛网索引系统 - 运行单元测试

Write-Host "🕸️ 蛛网索引系统 - 运行单元测试" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan

# 进入工作目录
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectDir = Split-Path -Parent $scriptDir
Set-Location $projectDir

# 检查pytest是否安装
try {
    $null = Get-Command pytest -ErrorAction Stop
} catch {
    Write-Host "❌ pytest未安装，正在安装..." -ForegroundColor Red
    pip install pytest pytest-cov -q
}

# 运行测试并生成覆盖率报告
Write-Host ""
Write-Host "📊 运行测试并生成覆盖率报告..." -ForegroundColor Green
Write-Host ""

# 添加当前目录到Python路径
$env:PYTHONPATH = "$projectDir;$env:PYTHONPATH"

# 运行pytest
pytest tests/ `
    -v `
    --cov=memory `
    --cov-report=term-missing `
    --cov-report=html:reports/htmlcov `
    --cov-report=xml:reports/coverage.xml `
    --cov-fail-under=70

# 检查测试结果
if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "✅ 所有测试通过！" -ForegroundColor Green
    Write-Host ""
    Write-Host "📈 覆盖率报告位置:" -ForegroundColor Cyan
    Write-Host "   - HTML: reports/htmlcov/index.html"
    Write-Host "   - XML: reports/coverage.xml"
    Write-Host ""
    
    # 生成Markdown报告
    $reportContent = @"
# 覆盖率报告

生成时间: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')

## 测试摘要

测试通过 ✅

## 覆盖率详情

请查看以下报告文件:
- HTML报告: reports/htmlcov/index.html
- XML报告: reports/coverage.xml

## 测试文件

- test_indexer_v2.py - 核心索引功能测试
- test_vector_store.py - 向量存储测试
- test_indexer_api.py - API接口和auto_save测试

## 运行命令

```bash
pytest tests/ -v --cov=memory --cov-report=term
```
"@
    
    $reportContent | Out-File -FilePath "reports/coverage_report.md" -Encoding UTF8
    
    Write-Host "📝 Markdown报告已生成: reports/coverage_report.md" -ForegroundColor Green
    
    exit 0
} else {
    Write-Host ""
    Write-Host "❌ 测试失败，请检查错误信息" -ForegroundColor Red
    exit 1
}
