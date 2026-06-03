# Python 智能编程学习系统

基于 FastAPI + Multi-Agent 多智能体架构 + DeepSeek AI 的 Python 智能编程学习平台。

## 功能特性

### AI 学习助手
- **对话学习**: AI 根据用户水平提供个性化 Python 知识讲解，支持代码块渲染和快捷提问
- **代码分析**: 代码纠错、运行（子进程沙箱执行，5 秒超时保护）、解释说明
- **代码生成**: 输入需求描述，AI 生成 Python 代码

### 练习题系统
- 输入任意知识点，AI 自动生成对应题目
- 支持 5 种题型：单选题、多选题、填空题、判断题、编程题
- 难度筛选：简单 / 中等 / 困难
- 题量可选：5 / 10 / 15 / 20 题
- 提交后自动批改，显示正确率并提供逐题解析
- 编程题支持在线运行代码
- 答题进度自动保存（30 秒间隔 + 页面离开时）

### 错题本
- 答错的题目自动收录，按知识点分组展示
- 支持标记"已复习"和删除操作
- 重新练习错题

### 学习笔记
- 创建、编辑、删除学习笔记
- 按时间排序，方便回顾

### 个人中心（用户画像）
- **学习仪表盘**: 已做题目、正确率、学习天数、连续打卡
- **常用练习**: 显示练习最多的知识点标签
- **薄弱环节**: 显示掌握度最低的知识点
- **学习趋势**: 本周每日学习时长柱状图
- **学习建议**: AI 分析弱点后生成的个性化建议
- **学习时间记录**: 手动开始/停止计时，自动累积

### 主题切换
- 5 套主题：暗色（默认）、亮色、柔和蓝、柔和绿、柔和粉
- 全局生效，刷新/重开保持

### 成就与等级
- 7 级学习等级：初学者 → 入门 → 初级 → 中级 → 高级 → 专家 → 大师
- 基于完成题目数、掌握知识点数、学习时长综合评定

## 技术栈

| 层次 | 技术 |
|------|------|
| 后端框架 | FastAPI (Python 3.10+) |
| 前端 | HTML5 + CSS3 + 原生 JavaScript |
| 数据库 | SQLite |
| AI API | DeepSeek Chat API |
| 认证 | JWT (HS256, 30 分钟过期) |
| 密码加密 | passlib (sha256_crypt) |
| 代码执行 | subprocess 子进程隔离沙箱 |

## 快速开始

### 环境要求

- Python 3.10+
- pip

### 安装依赖

```bash
pip install fastapi uvicorn pydantic python-jose passlib python-multipart httpx
```

### 启动服务

```bash
python main.py
```

访问 **http://127.0.0.1:8000/login**

### 默认账户

- 用户名：`admin`
- 密码：`123456`

首次启动自动创建数据库和默认用户。

## 项目结构

```
├── main.py              # FastAPI 后端（路由、数据库、AI Agent、配置）
├── shared.css           # 全局样式（5 套主题、侧边栏、按钮、动画、响应式）
├── shared.js            # 全局脚本（认证、主题切换、导航、用户信息）
├── login.html           # 登录页
├── register.html        # 注册页
├── learn.html           # AI 对话学习页
├── code.html            # 代码分析与运行页
├── quiz.html            # 练习题与错题本页
├── notes.html           # 学习笔记页
├── profile.html         # 个人中心/用户画像页
└── users.db             # SQLite 数据库（自动生成）
```

## 数据库表

| 表名 | 用途 |
|------|------|
| users | 用户账户、密码、学习等级、统计数据 |
| knowledge_points | 预置知识点（8 分类 32 个主题） |
| learning_progress | 用户各知识点掌握进度 |
| learning_records | AI 学习交互记录 |
| code_submissions | 代码提交与运行记录 |
| learning_notes | 用户笔记 |
| wrong_answers | 错题本 |
| question_history | 题目生成历史 |
| user_answers | 答题自动保存 |
| daily_learning_time | 每日学习时长 |
| achievements | 成就徽章 |

## API 端点

### 认证
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/register` | 用户注册 |
| POST | `/api/login` | 用户登录 |
| GET | `/api/me` | 获取当前用户信息 |

### AI 学习
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/learn` | AI 知识讲解 |
| GET | `/api/analyze` | 代码分析 |
| POST | `/api/code/explain` | 代码解释 |
| POST | `/api/code/run` | 在线运行 Python 代码 |

### 练习题
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/quiz/generate` | AI 生成练习题 |
| GET | `/api/questions/bank` | 获取题库 |
| GET | `/api/questions/history` | 题目生成历史 |
| GET | `/api/questions/history/{id}` | 加载历史题目 |
| DELETE | `/api/questions/history/{id}` | 删除历史记录 |

### 错题本
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/wrong-answers` | 获取错题列表 |
| POST | `/api/wrong-answers/add` | 批量添加错题 |
| PUT | `/api/wrong-answers/review/{id}` | 标记已复习 |
| DELETE | `/api/wrong-answers/{id}` | 删除错题 |

### 进度与统计
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/progress` | 获取学习进度 |
| POST | `/api/progress/update` | 更新学习进度 |
| GET | `/api/statistics` | 获取统计数据 |
| GET | `/api/profile/full` | 完整个人画像数据 |
| GET | `/api/learning/suggestions` | 学习建议 |

### 学习笔记
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/notes` | 获取笔记列表 |
| POST | `/api/notes` | 创建笔记 |
| PUT | `/api/notes/{id}` | 更新笔记 |
| DELETE | `/api/notes/{id}` | 删除笔记 |

### 其他
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/knowledge/categories` | 知识点分类 |
| GET | `/api/knowledge/topics` | 知识点列表 |
| GET/POST | `/api/learning-time` | 学习时间记录 |
| GET/POST | `/api/user/answers` | 答题自动保存 |
| GET | `/api/recommend` | 学习推荐 |
| GET | `/api/videos` | 视频课程 |

## Multi-Agent 架构

| Agent | 职责 |
|-------|------|
| ProfileAgent | 分析用户输入，生成学习画像 |
| TeachingAgent | 个性化 Python 知识讲解与示例 |
| CodeAnalysisAgent | 代码错误检测与修复建议 |
| QuestionAgent | 根据知识点生成练习题 |
| PathPlanningAgent | 生成 15 阶段个性化学习路径 |
| ReviewAgent | 综合分析生成学习建议 |

工作流：ProfileAgent → [TeachingAgent + QuestionAgent + PathPlanningAgent] → ReviewAgent

## 学习等级

| 等级 | 所需题目数 | 所需知识点 | 所需时长(分钟) |
|------|-----------|-----------|---------------|
| 初学者 | 0 | 0 | 0 |
| 入门 | 5 | 2 | 30 |
| 初级 | 15 | 5 | 120 |
| 中级 | 30 | 10 | 300 |
| 高级 | 60 | 15 | 600 |
| 专家 | 100 | 25 | 1200 |
| 大师 | 200 | 40 | 3000 |

## 知识点分类

- **基础语法**: 变量与数据类型、运算符、输入与输出
- **数据结构**: 列表、字典、字符串操作
- **函数**: 函数定义与调用、函数参数、lambda 表达式
- **面向对象**: 类与对象、继承与多态、属性装饰器
- **文件操作**: 文件读写、JSON 处理
- **模块与包**: 模块导入、标准库 os/sys/datetime
- **异常处理**: try-except、自定义异常
- **进阶特性**: 列表推导式、生成器、装饰器
