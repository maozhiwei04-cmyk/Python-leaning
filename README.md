# Python智能编程学习系统

基于 Multi-Agent 多智能体架构 + AI API 集成的 Python 智能编程学习与代码分析系统。

## 🌟 功能特性

### 🎯 核心功能
- **学习画像分析**: 智能分析用户水平、学习状态和兴趣话题
- **AI 教学助手**: 根据用户画像提供个性化知识讲解
- **代码分析检测**: 自动检测代码错误并提供优化建议
- **智能出题系统**: 根据知识点生成练习题和试卷
- **学习路径规划**: 生成个性化学习路径
- **学习建议推荐**: 综合分析后提供学习建议

### 📝 练习题功能
- 支持用户输入主题生成相关题目
- 多种题型：单选题、多选题、填空题、判断题、编程题
- 难度筛选：简单、中等、困难
- 练习历史记录与管理

### 📄 试卷生成与打分
- 自定义试卷生成（题目数量、知识点、难度）
- 实时计时功能
- 自动批改与百分制打分
- 详细答题解析

### 📊 学习画像
- 能力评估雷达图
- 技能进度追踪
- 学习趋势图表
- 成就徽章系统

### ⏱️ 学习时间记录
- 手动记录学习开始/结束时间
- 日期验证（仅允许当天及之前）
- 学习时长统计
- 学习内容备注

## 🛠️ 技术栈

- **后端**: FastAPI + Python 3.10+
- **前端**: HTML5 + CSS3 + JavaScript (原生)
- **数据库**: SQLite
- **AI 集成**: 讯飞星火 API
- **认证**: JWT Token

## 🚀 快速开始

### 环境要求
- Python 3.10+
- pip 包管理工具

### 安装依赖

```bash
cd 中国软件杯——Python学习
pip install -r requirements.txt
```

### 启动服务

```bash
python main.py
```

服务将在 http://127.0.0.1:8000 启动

### 默认用户

- 用户名: `admin`
- 密码: `123456`

## 📁 项目结构

```
中国软件杯——Python学习/
├── main.py              # 主应用入口
├── requirements.txt     # 依赖列表
├── login.html           # 登录页面
├── register.html        # 注册页面
├── learn.html           # 学习页面
├── code.html            # 代码分析页面
├── quiz.html            # 练习题页面
├── notes.html           # 学习笔记页面
├── profile.html         # 个人中心页面
└── users.db             # SQLite数据库文件
```

## 🔌 API 接口

### 用户认证
- `POST /api/register` - 用户注册
- `POST /api/login` - 用户登录
- `GET /api/me` - 获取当前用户信息

### 学习功能
- `POST /api/learn` - AI 知识讲解
- `POST /api/code/analyze` - 代码分析
- `POST /api/code/explain` - 代码解释
- `POST /api/code/run` - 代码运行

### 练习题系统
- `POST /api/quiz/generate` - 生成练习题
- `GET /api/questions/bank` - 获取题库
- `GET /api/questions/types` - 获取题型

### 试卷系统
- `POST /api/exam/generate` - 生成试卷
- `POST /api/exam/submit` - 提交试卷并打分

### 学习进度
- `GET /api/progress` - 获取学习进度
- `POST /api/progress/update` - 更新学习进度
- `GET /api/statistics` - 获取统计数据

### 学习笔记
- `GET /api/notes` - 获取笔记列表
- `POST /api/notes` - 创建笔记
- `PUT /api/notes/{note_id}` - 更新笔记
- `DELETE /api/notes/{note_id}` - 删除笔记

## 🤖 Agent 架构

| Agent | 职责 |
|-------|------|
| **ProfileAgent** | 分析用户输入，生成学习画像 |
| **TeachingAgent** | 提供 Python 知识讲解和示例代码 |
| **CodeAnalysisAgent** | 检测代码错误并提供修改建议 |
| **QuestionAgent** | 根据用户水平生成练习题 |
| **PathPlanningAgent** | 生成个性化学习路径 |
| **ReviewAgent** | 综合生成个性化学习建议 |

## 📊 学习等级体系

| 等级 | 练习数 | 知识点 | 时长(分钟) |
|------|--------|--------|------------|
| 初学者 | 0 | 0 | 0 |
| 入门 | 5 | 2 | 30 |
| 初级 | 15 | 5 | 120 |
| 中级 | 30 | 10 | 300 |
| 高级 | 60 | 15 | 600 |
| 专家 | 100 | 25 | 1200 |
| 大师 | 200 | 40 | 3000 |

## 📝 知识点分类

- **基础语法**: 变量、运算符、条件语句、循环结构
- **数据结构**: 列表、元组、字典、集合、字符串
- **函数**: 定义、参数、返回值、lambda、递归
- **面向对象**: 类、继承、封装、多态
- **文件操作**: 文件读写、路径处理、JSON处理
- **模块与包**: 模块导入、自定义模块、标准库
- **异常处理**: try-except、自定义异常
- **进阶特性**: 列表推导式、生成器、装饰器、上下文管理器

## ⚙️ 配置说明

在 `main.py` 中配置以下参数：

```python
# 讯飞星火API配置
SPARK_API_APPID = "your_app_id"
SPARK_API_SECRET = "your_secret"
SPARK_API_KEY = "your_key"
SPARK_API_PASSWORD = "your_password"

# JWT配置
SECRET_KEY = "your-secret-key-here"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
```

## 📄 许可证

MIT License

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

---

**Python智能编程学习系统** - 让学习更智能、更高效！