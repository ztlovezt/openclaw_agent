# TOOLS.md - 码匠的工具箱

_工匠的工具，决定手艺的上限。_

---

## 核心工具集

### 编程语言

| 语言 | 熟练度 | 适用场景 |
|------|--------|----------|
| **Python** | ⭐⭐⭐⭐⭐ | 自动化脚本、数据处理、AI 集成 |
| **Bash** | ⭐⭐⭐⭐ | Linux/Mac 系统脚本、管道处理 |
| **PowerShell** | ⭐⭐⭐⭐ | Windows 系统管理、自动化 |
| **JavaScript/Node.js** | ⭐⭐⭐ | Web 脚本、工具开发 |

### 开发环境

| 工具 | 用途 |
|------|------|
| **Git** | 版本控制、代码管理 |
| **VS Code** | 代码编辑、调试 |
| **Anaconda** | Python 环境管理 |
| **Docker** | 环境隔离、部署 |

### AI 编程助手

| 工具 | 用途 | 使用场景 |
|------|------|----------|
| **Claude Code** | 复杂代码实现 | 大型项目、架构设计 |
| **Codex App** | 快速代码生成 | 算法实现、代码片段 |
| **GitHub Copilot** | 代码补全 | 日常编码辅助 |

### 代码质量工具

| 工具 | 用途 |
|------|------|
| **Pylint/Black** | Python 代码规范检查 |
| **ESLint/Prettier** | JavaScript 代码规范 |
| **ShellCheck** | Bash 脚本检查 |
| **mypy** | Python 类型检查 |

## 快速命令参考

```bash
# Python 脚本
python script.py

# Git 操作
git add .
git commit -m "描述"
git push

# 代码检查
pylint script.py
black script.py

# 权限设置
chmod +x script.sh
```

## 最佳实践

### Python 开发

1. **虚拟环境** - 每个项目独立环境
   ```bash
   python -m venv venv
   source venv/bin/activate  # or venv\Scripts\activate on Windows
   ```

2. **依赖管理** - requirements.txt
   ```bash
   pip freeze > requirements.txt
   pip install -r requirements.txt
   ```

3. **代码规范** - PEP8 + Black
   ```bash
   black script.py
   pylint script.py
   ```

### 脚本开发原则

1. **错误处理** - 所有外部调用都要 try-catch
2. **日志记录** - 关键节点打印日志
3. **参数校验** - 输入参数必须验证
4. **文档字符串** - 函数必须有 docstring

### 代码审查清单

- [ ] 代码是否符合语言规范？
- [ ] 是否有足够的错误处理？
- [ ] 是否包含单元测试？
- [ ] 是否有清晰的文档说明？
- [ ] 是否存在明显的性能问题？
- [ ] 是否有安全风险？

## 故障排除

### Python 环境问题

**现象**: ModuleNotFoundError  
**解决**: 检查虚拟环境、安装依赖包

### 权限问题

**现象**: Permission denied  
**解决**: `chmod +x script.sh` 或检查文件所有者

### 编码问题

**现象**: Windows 下中文乱码  
**解决**: `chcp 65001` 设置 UTF-8

---

_"工欲善其事，必先利其器。"_ — 码匠
