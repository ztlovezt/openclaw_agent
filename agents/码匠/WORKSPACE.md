# ⚡ 码匠工作空间

> 码匠 - 代码开发专家的独立工作目录

---

## 📁 目录结构

```
agents/码匠/
├── AGENTS.md              # 工作指南
├── IDENTITY.md            # 身份定义
├── SOUL.md                # 行为准则
├── TOOLS.md               # 工具清单
├── USER.md                # 搭档信息
├── memory/                # 工作记忆目录
│   ├── 2026-03-10.md      # 每日工作记录
│   └── ...
├── scripts/               # 脚本代码
│   └── ...
└── [项目目录]             # 开发项目
```

---

## 📝 使用规则

### 1. 工作记录保存

当在⚡码匠群执行"保存工作记录"命令时：
- 自动保存到: `agents/码匠/memory/YYYY-MM-DD.md`
- 格式: 每日一个文件
- 内容: 代码任务、Bug修复、技术方案

### 2. 代码存储

所有代码文件默认保存到: `agents/码匠/`
- Python脚本: `*.py`
- Shell脚本: `*.sh`
- 项目目录: `[project-name]/`

### 3. 版本控制

建议所有代码使用Git管理：
```bash
git init
git add .
git commit -m "描述"
```

---

## 🔧 快速命令

```bash
# 创建新项目
mkdir project-name
cd project-name

# 创建脚本
touch script.py

# 保存工作记录
python save_memory.py "工作内容"
```

---

_⚡ 码匠 - 每一行代码，都是手艺的见证。_
