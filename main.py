"""
Python智能编程学习与代码分析系统
===========================
基于Multi-Agent多智能体架构 + AI API集成

架构说明：
- ProfileAgent: 学习画像Agent - 分析用户输入，生成学习画像
- TeachingAgent: 教学Agent - 提供Python知识讲解
- CodeAnalysisAgent: 代码分析Agent - 检测代码错误
- QuestionAgent: 出题Agent - 生成练习题
- PathPlanningAgent: 路径规划Agent - 生成学习路径
- ReviewAgent: 建议Agent - 综合生成学习建议
- AgentCoordinator: Agent协作调度器 - 协调各Agent工作
"""

from fastapi import FastAPI, Query, Depends, HTTPException, status
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from passlib.context import CryptContext
from jose import JWTError, jwt
import re
import os
import httpx
import asyncio
import json
import sqlite3
import uuid

# FastAPI应用
app = FastAPI(title="Python智能编程学习系统 - Multi-Agent + AI", version="3.0.0")

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# =============================================================================
# 配置
# =============================================================================
SECRET_KEY = "your-secret-key-here-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# DeepSeek API配置
DEEPSEEK_API_KEY = "sk-3045acb9b09749b48cef5e1fb8915c68"
DEEPSEEK_API_URL = "https://api.deepseek.com/chat/completions"
DEEPSEEK_MODEL = "deepseek-chat"

# 密码加密（使用sha256避免bcrypt兼容性问题）
pwd_context = CryptContext(schemes=["sha256_crypt"], deprecated="auto")
security = HTTPBearer()

# =============================================================================
# 学习等级配置
# =============================================================================
LEARNING_LEVELS = [
    {"level": "初学者", "exercises_required": 0, "topics_required": 0, "time_required": 0},
    {"level": "入门", "exercises_required": 5, "topics_required": 2, "time_required": 30},
    {"level": "初级", "exercises_required": 15, "topics_required": 5, "time_required": 120},
    {"level": "中级", "exercises_required": 30, "topics_required": 10, "time_required": 300},
    {"level": "高级", "exercises_required": 60, "topics_required": 15, "time_required": 600},
    {"level": "专家", "exercises_required": 100, "topics_required": 25, "time_required": 1200},
    {"level": "大师", "exercises_required": 200, "topics_required": 40, "time_required": 3000}
]

# 题型配置
QUESTION_TYPES = {
    "single_choice": {
        "name": "单选题",
        "description": "从多个选项中选择一个正确答案",
        "template": {"question": "", "options": [], "answer": "", "analysis": ""}
    },
    "multiple_choice": {
        "name": "多选题",
        "description": "从多个选项中选择多个正确答案",
        "template": {"question": "", "options": [], "answers": [], "analysis": ""}
    },
    "fill_blank": {
        "name": "填空题",
        "description": "填写正确的答案",
        "template": {"question": "", "blanks": [], "answers": [], "analysis": ""}
    },
    "true_false": {
        "name": "判断题",
        "description": "判断对错",
        "template": {"question": "", "answer": True, "analysis": ""}
    },
    "coding": {
        "name": "编程题",
        "description": "编写代码实现功能",
        "template": {"question": "", "code_template": "", "answer": "", "analysis": ""}
    }
}

# 预置题库
QUESTION_BANK = [
    # 基础语法 - 单选题
    {
        "type": "single_choice",
        "topic": "变量与数据类型",
        "difficulty": "初级",
        "question": "Python中，以下哪个不是有效的变量名？",
        "options": ["my_var", "1var", "_var", "var1"],
        "answer": "1var",
        "analysis": "变量名不能以数字开头。Python变量名规则：只能包含字母、数字和下划线，不能以数字开头，不能是Python关键字。"
    },
    {
        "type": "single_choice",
        "topic": "运算符",
        "difficulty": "初级",
        "question": "表达式 3 ** 2 的结果是？",
        "options": ["5", "9", "6", "8"],
        "answer": "9",
        "analysis": "** 是Python中的幂运算符，3 ** 2 表示3的2次方，结果是9。"
    },
    {
        "type": "single_choice",
        "topic": "条件语句",
        "difficulty": "初级",
        "question": "以下哪个表达式的值为True？",
        "options": ["3 > 5", "2 == '2'", "10 <= 10", "None == False"],
        "answer": "10 <= 10",
        "analysis": "10 <= 10 表示10小于等于10，这是成立的，所以返回True。"
    },
    {
        "type": "single_choice",
        "topic": "for循环",
        "difficulty": "初级",
        "question": "for i in range(3): print(i) 会输出什么？",
        "options": ["0 1 2", "1 2 3", "0 1", "1 2"],
        "answer": "0 1 2",
        "analysis": "range(3)生成从0开始的整数序列，不包含3，所以输出0、1、2。"
    },
    {
        "type": "single_choice",
        "topic": "列表",
        "difficulty": "初级",
        "question": "列表 [1, 2, 3][-1] 的结果是？",
        "options": ["1", "2", "3", "报错"],
        "answer": "3",
        "analysis": "-1表示列表的最后一个元素，所以结果是3。"
    },
    # 填空题
    {
        "type": "fill_blank",
        "topic": "变量与数据类型",
        "difficulty": "初级",
        "question": "Python中，使用____关键字定义变量。",
        "blanks": ["____"],
        "answers": ["不需要/None"],
        "analysis": "Python是动态类型语言，不需要使用关键字来定义变量，直接赋值即可。"
    },
    {
        "type": "fill_blank",
        "topic": "运算符",
        "difficulty": "初级",
        "question": "表达式 10 // 3 的结果是____。",
        "blanks": ["____"],
        "answers": ["3"],
        "analysis": "// 是整数除法运算符，10 // 3 = 3（向下取整）。"
    },
    {
        "type": "fill_blank",
        "topic": "条件语句",
        "difficulty": "初级",
        "question": "if语句后面需要使用____符号结尾。",
        "blanks": ["____"],
        "answers": [":"],
        "analysis": "在Python中，if、elif、else、for、while、def、class等语句后面必须使用冒号(:)结尾。"
    },
    # 判断题
    {
        "type": "true_false",
        "topic": "变量与数据类型",
        "difficulty": "初级",
        "question": "Python中，变量的类型是固定的，一旦定义就不能改变。",
        "answer": False,
        "analysis": "Python是动态类型语言，变量的类型可以随时改变。例如：x = 1; x = 'hello' 是合法的。"
    },
    {
        "type": "true_false",
        "topic": "for循环",
        "difficulty": "初级",
        "question": "for循环只能遍历数字序列。",
        "answer": False,
        "analysis": "for循环可以遍历任何可迭代对象，包括列表、元组、字符串、字典等。"
    },
    {
        "type": "true_false",
        "topic": "列表",
        "difficulty": "初级",
        "question": "列表是可变的，可以修改其中的元素。",
        "answer": True,
        "analysis": "列表是可变序列，可以通过索引修改、添加或删除元素。"
    },
    # 多选题
    {
        "type": "multiple_choice",
        "topic": "数据类型",
        "difficulty": "初级",
        "question": "以下哪些是Python的基本数据类型？",
        "options": ["int", "list", "function", "str", "class"],
        "answers": ["int", "str"],
        "analysis": "int（整数）和str（字符串）是Python的基本数据类型。list是容器类型，function和class是更复杂的对象类型。"
    },
    {
        "type": "multiple_choice",
        "topic": "循环",
        "difficulty": "初级",
        "question": "以下哪些可以用来跳出循环？",
        "options": ["break", "continue", "return", "exit", "pass"],
        "answers": ["break", "return"],
        "analysis": "break用于跳出当前循环，return用于从函数返回（也会跳出循环）。continue只是跳过当前迭代，pass是占位符，exit会退出程序。"
    },
    # 编程题
    {
        "type": "coding",
        "topic": "for循环",
        "difficulty": "初级",
        "question": "编写代码，计算列表 [1, 2, 3, 4, 5] 中所有元素的和。",
        "code_template": "# 请在此编写代码\nnumbers = [1, 2, 3, 4, 5]\ntotal = ____\nfor num in numbers:\n    ____\nprint(total)",
        "answer": "# 计算列表元素的和\nnumbers = [1, 2, 3, 4, 5]\ntotal = 0\nfor num in numbers:\n    total += num\nprint(total)",
        "analysis": "初始化total为0，然后用for循环遍历列表中的每个元素，将其累加到total中。"
    },
    {
        "type": "coding",
        "topic": "条件语句",
        "difficulty": "初级",
        "question": "编写代码，判断一个数是正数、负数还是零。",
        "code_template": "# 请在此编写代码\nnum = float(input('请输入一个数：'))\nif ____:\n    print('正数')\nelif ____:\n    print('负数')\nelse:\n    print('零')",
        "answer": "# 判断数的正负\nnum = float(input('请输入一个数：'))\nif num > 0:\n    print('正数')\nelif num < 0:\n    print('负数')\nelse:\n    print('零')",
        "analysis": "使用if-elif-else语句判断num的值，大于0是正数，小于0是负数，否则是零。"
    },
    {
        "type": "coding",
        "topic": "列表",
        "difficulty": "初级",
        "question": "编写代码，找出列表中的最大值。",
        "code_template": "# 请在此编写代码\nnumbers = [5, 2, 9, 1, 5, 6]\nmax_num = ____\nfor num in numbers:\n    if ____:\n        max_num = num\nprint(max_num)",
        "answer": "# 找出列表中的最大值\nnumbers = [5, 2, 9, 1, 5, 6]\nmax_num = numbers[0]\nfor num in numbers:\n    if num > max_num:\n        max_num = num\nprint(max_num)",
        "analysis": "初始化max_num为列表的第一个元素，然后遍历列表，遇到更大的数就更新max_num。"
    }
]

def calculate_learning_level(exercises: int, topics: int, practice_time: int) -> str:
    """根据练习数、掌握知识点数和练习时长计算学习等级"""
    for level_config in reversed(LEARNING_LEVELS):
        if (exercises >= level_config["exercises_required"] and 
            topics >= level_config["topics_required"] and 
            practice_time >= level_config["time_required"]):
            return level_config["level"]
    return "初学者"

# =============================================================================
# 数据库初始化
# =============================================================================
def init_db():
    """初始化SQLite数据库"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    # 用户表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            hashed_password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP,
            learning_level TEXT DEFAULT '初学者',
            total_practice_time INTEGER DEFAULT 0,
            completed_exercises INTEGER DEFAULT 0
        )
    ''')
    
    # 学习记录表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS learning_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            topic TEXT NOT NULL,
            content TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # 代码提交记录表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS code_submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            code TEXT NOT NULL,
            result TEXT,
            is_correct BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # 学习进度表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS learning_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            topic TEXT NOT NULL,
            status TEXT DEFAULT '未学习',  -- 未学习、学习中、已掌握
            progress INTEGER DEFAULT 0,     -- 0-100
            last_studied TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # 学习笔记表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS learning_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            topic TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # 学习成就表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS achievements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            achievement_name TEXT NOT NULL,
            description TEXT,
            icon TEXT,
            unlocked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # 知识点分类表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS knowledge_points (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,      -- 基础语法、数据结构、函数、面向对象等
            topic TEXT NOT NULL,
            difficulty TEXT DEFAULT '初级',  -- 初级、中级、高级
            description TEXT,
            prerequisites TEXT,          -- 前置知识点，用逗号分隔
            estimated_time INTEGER       -- 预计学习时间（分钟）
        )
    ''')
    
    # 错题本表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS wrong_answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            topic TEXT NOT NULL,
            question TEXT NOT NULL,
            options TEXT,
            correct_answer TEXT NOT NULL,
            user_answer TEXT NOT NULL,
            analysis TEXT,
            question_type TEXT NOT NULL DEFAULT 'single_choice',
            is_reviewed BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # 题目历史记录表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS question_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            topic TEXT NOT NULL,
            questions_data TEXT NOT NULL,
            question_types TEXT,
            difficulty TEXT DEFAULT 'all',
            count INTEGER DEFAULT 10,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # 做题进度自动保存表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            topic TEXT NOT NULL,
            question_index INTEGER NOT NULL,
            answer TEXT,
            is_correct BOOLEAN DEFAULT FALSE,
            question_data TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, topic, question_index),
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # 每日学习时间表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS daily_learning_time (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            duration_minutes INTEGER DEFAULT 0,
            note TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, date),
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # 添加初始admin用户（如果不存在）
    cursor.execute("SELECT id FROM users WHERE username = 'admin'")
    if not cursor.fetchone():
        admin_password_hash = pwd_context.hash('123456')
        cursor.execute('''
            INSERT INTO users (username, email, hashed_password, learning_level)
            VALUES (?, ?, ?, ?)
        ''', ('admin', 'admin@example.com', admin_password_hash, '中级'))
        print("Admin user created (username: admin, password: 123456)")
    
    # 添加初始知识点数据（如果不存在）
    cursor.execute("SELECT COUNT(*) FROM knowledge_points")
    if cursor.fetchone()[0] == 0:
        knowledge_points_data = [
            # 基础语法
            ('基础语法', '变量与数据类型', '初级', 'Python中的变量定义和常见数据类型', '', 30),
            ('基础语法', '运算符', '初级', '算术、比较、逻辑运算符的使用', '变量与数据类型', 20),
            ('基础语法', '条件语句', '初级', 'if-elif-else条件判断', '运算符', 30),
            ('基础语法', 'for循环', '初级', 'for循环的基本用法', '条件语句', 30),
            ('基础语法', 'while循环', '初级', 'while循环的基本用法', 'for循环', 30),
            ('基础语法', '循环控制', '初级', 'break和continue语句', 'for循环', 20),
            # 数据结构
            ('数据结构', '列表', '初级', '列表的创建、访问和操作', '基础语法', 40),
            ('数据结构', '元组', '初级', '元组的特性和使用场景', '列表', 20),
            ('数据结构', '字典', '中级', '字典的创建、访问和操作', '列表', 40),
            ('数据结构', '集合', '中级', '集合的特性和常用操作', '列表', 30),
            ('数据结构', '字符串操作', '初级', '字符串的常用方法', '基础语法', 40),
            # 函数
            ('函数', '函数定义与调用', '初级', '如何定义和调用函数', '基础语法', 30),
            ('函数', '函数参数', '中级', '参数传递、默认参数、可变参数', '函数定义与调用', 40),
            ('函数', '返回值', '初级', '函数返回值的使用', '函数定义与调用', 20),
            ('函数', 'lambda函数', '中级', '匿名函数的使用', '函数定义与调用', 20),
            ('函数', '递归函数', '高级', '递归的概念和应用', '函数定义与调用', 40),
            # 面向对象
            ('面向对象', '类与对象', '中级', '类的定义和对象实例化', '函数', 40),
            ('面向对象', '继承', '中级', '类的继承机制', '类与对象', 40),
            ('面向对象', '封装', '中级', '访问控制和封装原则', '类与对象', 30),
            ('面向对象', '多态', '高级', '方法重写和多态性', '继承', 40),
            # 文件操作
            ('文件操作', '文件读写', '中级', '文本文件的读写操作', '基础语法', 40),
            ('文件操作', '文件路径', '中级', 'os模块和路径处理', '文件读写', 30),
            ('文件操作', 'JSON处理', '中级', 'JSON数据的读写', '文件读写', 30),
            # 模块与包
            ('模块与包', '模块导入', '初级', 'import语句的使用', '函数', 20),
            ('模块与包', '自定义模块', '中级', '创建和使用自定义模块', '模块导入', 30),
            ('模块与包', '标准库', '中级', '常用标准库的使用', '模块导入', 60),
            # 异常处理
            ('异常处理', 'try-except', '中级', '异常捕获和处理', '基础语法', 30),
            ('异常处理', '自定义异常', '高级', '创建和抛出自定义异常', 'try-except', 30),
            # 进阶特性
            ('进阶特性', '列表推导式', '中级', '简洁的列表生成方式', '列表', 30),
            ('进阶特性', '生成器', '高级', '生成器表达式和yield', '列表推导式', 40),
            ('进阶特性', '装饰器', '高级', '函数装饰器的使用和创建', '函数', 60),
            ('进阶特性', '上下文管理器', '高级', 'with语句和上下文管理器', '类与对象', 40),
        ]
        cursor.executemany('''
            INSERT INTO knowledge_points (category, topic, difficulty, description, prerequisites, estimated_time)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', knowledge_points_data)
        print("Initial knowledge points data added")
    
    conn.commit()
    conn.close()

init_db()

# =============================================================================
# 数据模型
# =============================================================================

class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: str
    password: str = Field(..., min_length=6)

class UserLogin(BaseModel):
    username: str
    password: str

class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    learning_level: str
    total_practice_time: int
    completed_exercises: int

class Token(BaseModel):
    access_token: str
    token_type: str

class UserInput(BaseModel):
    text: str

class CodeInput(BaseModel):
    code: str

class AgentResponse(BaseModel):
    agent_name: str
    result: Any
    status: str

# =============================================================================
# 认证相关函数
# =============================================================================

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()
    conn.close()
    
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    
    return {
        "id": user[0],
        "username": user[1],
        "email": user[2],
        "created_at": user[4],
        "last_login": user[5],
        "learning_level": user[6],
        "total_practice_time": user[7],
        "completed_exercises": user[8]
    }

# =============================================================================
# AI API调用函数
# =============================================================================

import hashlib
import hmac
import base64
import time
from email.utils import formatdate

async def call_deepseek_api(prompt: str, system_prompt: str = "", temperature: float = 0.7) -> str:
    """调用DeepSeek API - OpenAI兼容接口"""
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}"
    }

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    data = {
        "model": DEEPSEEK_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": 4096
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            print(f"正在调用DeepSeek API...")
            response = await client.post(DEEPSEEK_API_URL, headers=headers, json=data)
            print(f"HTTP状态码: {response.status_code}")
            if response.status_code != 200:
                print(f"响应内容: {response.text[:300]}")
            response.raise_for_status()
            result = response.json()
            print(f"DeepSeek API响应成功!")
            if "choices" in result and len(result["choices"]) > 0:
                content = result["choices"][0]["message"]["content"]
                print(f"提取到内容: {content[:80]}...")
                return content
            print(f"未找到choices字段或为空，结果: {result}")
            return ""
    except Exception as e:
        print(f"DeepSeek API调用失败: {e}")
        return ""

# =============================================================================
# Agent基类定义
# =============================================================================

class BaseAgent:
    """Agent基类，所有Agent都继承自此类"""

    def __init__(self, name: str):
        self.name = name
        self.description = ""

    async def process(self, input_data: Any) -> Any:
        """处理输入，返回结果"""
        raise NotImplementedError("子类必须实现process方法")

    def get_info(self) -> Dict:
        """获取Agent信息"""
        return {
            "name": self.name,
            "description": self.description
        }

# =============================================================================
# 1. Profile Agent - 学习画像Agent
# =============================================================================

class ProfileAgent(BaseAgent):
    """
    Profile Agent - 学习画像Agent
    职责：分析用户输入的自然语言，判断用户水平、检测学习话题
    输入：用户文本（如：我不会for循环）
    输出：学习画像字典
    """

    def __init__(self):
        super().__init__("ProfileAgent")
        self.description = "分析用户输入，生成学习画像（水平、话题、状态）"

    async def process(self, text: str) -> Dict:
        """处理用户输入，分析学习画像"""
        system_prompt = """你是一个专业的Python学习分析专家。请分析用户输入，判断：
1. 用户水平（初学者/初级/中级/高级）
2. 学习话题（for循环、函数、类等）
3. 学习状态（学习中/解决问题/练习中）
4. 问题类型（知识学习/问题调试/技能练习）

请以JSON格式返回：
{
    "用户水平": "初学者/初级/中级/高级",
    "检测到的话题": ["话题1", "话题2"],
    "学习状态": "学习中/解决问题/练习中",
    "问题类型": "知识学习/问题调试/技能练习",
    "分析理由": "简要说明分析依据"
}"""
        
        ai_response = await call_deepseek_api(text, system_prompt)
        
        try:
            # 尝试解析JSON
            json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
            if json_match:
                ai_result = json.loads(json_match.group())
            else:
                ai_result = {}
        except:
            ai_result = {}
        
        # 构建完整画像
        profile = {
            "用户输入": text,
            "用户水平": ai_result.get("用户水平", "初学者"),
            "检测到的话题": ai_result.get("检测到的话题", ["Python基础"]),
            "学习状态": ai_result.get("学习状态", "学习中"),
            "问题类型": ai_result.get("问题类型", "知识学习"),
            "分析理由": ai_result.get("分析理由", "")
        }
        
        print(f"ProfileAgent: 用户输入='{text}'")
        print(f"ProfileAgent: AI原始响应='{ai_response[:100]}...'")
        print(f"ProfileAgent: 识别到的话题={profile['检测到的话题']}")
        
        return profile

# =============================================================================
# 2. Teaching Agent - 教学Agent
# =============================================================================

class TeachingAgent(BaseAgent):
    """
    Teaching Agent - 教学Agent
    职责：根据用户画像提供Python知识讲解和示例代码
    输入：Profile Agent输出的学习画像
    输出：知识讲解内容
    """

    def __init__(self):
        super().__init__("TeachingAgent")
        self.description = "提供Python知识讲解和示例代码"

    async def process(self, profile: Dict) -> str:
        """根据学习画像生成教学内容"""
        topic = profile.get("检测到的话题", ["Python基础"])[0]
        level = profile.get("用户水平", "初学者")
        user_input = profile.get("用户输入", "")
        
        print(f"TeachingAgent: 收到profile，用户输入='{user_input}'")
        print(f"TeachingAgent: 识别到的topic={topic}, level={level}")
        
        system_prompt = f"""你是一个专业的Python教师。请针对"{topic}"这个知识点，为{level}水平的学习者提供：
1. 知识点概念解释（通俗易懂）
2. 语法详解（如果适用）
3. 3-5个由浅入深的示例代码
4. 常见错误和注意事项
5. 实际应用场景

请用中文回答，格式清晰，代码要有详细注释。"""
        
        prompt = f"用户问题：{user_input}\n用户想学习：{topic}\n用户水平：{level}\n请提供完整的知识讲解。"
        
        print(f"TeachingAgent: 开始调用AI，prompt={prompt[:50]}...")
        content = await call_deepseek_api(prompt, system_prompt)
        print(f"TeachingAgent: AI返回内容长度={len(content) if content else 0}")
        print(f"TeachingAgent: AI返回内容预览='{content[:100]}...'")
        
        if not content:
            # 备用内容
            print(f"TeachingAgent: AI返回为空，使用备用内容")
            content = self._get_fallback_content(topic)
        
        return content
    
    def _get_fallback_content(self, topic: str) -> str:
        """备用教学内容"""
        return f"""
【{topic}知识讲解】

📌 基本概念：
{topic}是Python编程中的重要概念。

📌 示例代码：
```python
# 基础示例
print("Hello, {topic}!")
```

📌 注意事项：
• 注意语法规范
• 多动手实践
• 遇到问题多思考

由于AI服务暂时不可用，显示的是基础内容。请稍后重试获取更详细的讲解。
"""

# =============================================================================
# 3. Code Analysis Agent - 代码分析Agent
# =============================================================================

class CodeAnalysisAgent(BaseAgent):
    """
    Code Analysis Agent - 代码分析Agent
    职责：检测Python代码中的错误并提供修改建议
    输入：Python代码字符串
    输出：错误列表和建议
    """

    def __init__(self):
        super().__init__("CodeAnalysisAgent")
        self.description = "检测代码错误并提供修改建议"

    async def process(self, code: str) -> Dict:
        """分析代码，检测错误"""
        # 先用规则检测
        rule_errors = self._rule_based_analysis(code)
        
        # 再用AI分析
        system_prompt = """你是一个Python代码审查专家。请分析以下代码：
1. 找出所有语法错误
2. 找出逻辑错误
3. 找出代码风格问题
4. 提供优化建议
5. 给出修改后的正确代码

请以JSON格式返回：
{
    "错误列表": [
        {"类型": "语法/逻辑/风格", "行号": "行号或N/A", "描述": "错误说明", "严重程度": "高/中/低"}
    ],
    "修改建议": ["建议1", "建议2"],
    "优化后代码": "完整的优化代码"
}"""
        
        ai_response = await call_deepseek_api(f"请分析这段Python代码：\n\n```python\n{code}\n```", system_prompt)
        
        try:
            json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
            if json_match:
                ai_result = json.loads(json_match.group())
            else:
                ai_result = {}
        except:
            ai_result = {}
        
        # 合并规则检测和AI分析的结果
        errors = ai_result.get("错误列表", [])
        
        # 总是添加规则检测的结果（优先级最高）
        if rule_errors:
            rule_based_errors = [{"类型": "规则检测", "描述": e, "严重程度": "高"} for e in rule_errors]
            errors = rule_based_errors + errors
        
        suggestions = ai_result.get("修改建议", [])
        if not suggestions:
            suggestions = ["请检查代码语法", "参考Python官方文档"]
        
        return {
            "错误列表": errors,
            "修改建议": suggestions,
            "优化后代码": ai_result.get("优化后代码", ""),
            "错误数量": len(errors)
        }
    
    def _rule_based_analysis(self, code: str) -> List[str]:
        """基于规则的代码分析"""
        errors = []
        lines = code.split('\n')
        
        # 检测缺少冒号
        keywords = ['if', 'elif', 'else', 'for', 'while', 'def', 'class', 'try', 'except']
        for i, line in enumerate(lines, 1):
            stripped = line.strip()
            for kw in keywords:
                if stripped.startswith(kw) and not stripped.rstrip().endswith(':'):
                    if ':' not in stripped:
                        errors.append(f"第{i}行: '{kw}'语句后缺少冒号(:)")
        
        # 检测括号匹配
        open_brackets = code.count('(') - code.count(')')
        if open_brackets != 0:
            errors.append(f"括号不匹配: 缺少{abs(open_brackets)}个{')' if open_brackets > 0 else '('}")
        
        # 检测引号匹配
        single_quotes = code.count("'") % 2
        double_quotes = code.count('"') % 2
        if single_quotes != 0:
            errors.append("单引号不匹配")
        if double_quotes != 0:
            errors.append("双引号不匹配")
        
        # 检测占位符 ____
        for i, line in enumerate(lines, 1):
            if '____' in line:
                errors.append(f"第{i}行: 存在未完成的占位符'____'，请填写正确的代码")
        
        # 检测不完整的赋值语句
        for i, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped.startswith('=') or stripped.endswith('='):
                errors.append(f"第{i}行: 赋值语句不完整")
            if '=' in stripped and '____' in stripped:
                errors.append(f"第{i}行: 赋值语句包含占位符，需要填写具体的值")
        
        # 检测不完整的表达式（如 total ____）
        for i, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped.endswith('____'):
                errors.append(f"第{i}行: 表达式不完整，'{stripped}'需要补充完整")
        
        # 检测未完成的变量引用
        for i, line in enumerate(lines, 1):
            stripped = line.strip()
            parts = stripped.split()
            for part in parts:
                if part == '____':
                    errors.append(f"第{i}行: 存在未定义的占位符'____'")
        
        return errors

# =============================================================================
# 4. Question Agent - 出题Agent
# =============================================================================

class QuestionAgent(BaseAgent):
    """
    Question Agent - 出题Agent
    职责：根据用户水平生成不同难度的Python练习题
    输入：Profile Agent输出的学习画像
    输出：练习题列表
    """

    # 本地题库 - 用于快速响应
    local_questions = {
        "Python基础": [
            {
                "题号": 1,
                "题目": "以下哪个是Python中正确的变量命名？",
                "类型": "single_choice",
                "选项": ["1name", "my-name", "my_name", "my name"],
                "答案": "选项C",
                "难度": "简单",
                "解析": "Python变量名不能以数字开头，不能包含连字符，可以包含下划线。"
            },
            {
                "题号": 2,
                "题目": "在Python中，使用______关键字来声明变量。",
                "类型": "fill_blank",
                "答案": "不需要关键字",
                "难度": "简单",
                "解析": "Python是动态类型语言，不需要声明关键字，直接赋值即可创建变量。"
            },
            {
                "题号": 3,
                "题目": "编写代码输出'Hello World'",
                "类型": "coding",
                "要求": "输出Hello World",
                "提示": "使用print函数",
                "代码模板": "# 在此编写代码\nprint(____)",
                "参考答案": "print('Hello World')",
                "难度": "简单"
            }
        ],
        "列表操作": [
            {
                "题号": 1,
                "题目": "Python列表的索引从哪个数字开始？",
                "类型": "single_choice",
                "选项": ["1", "0", "-1", "任意"],
                "答案": "选项B",
                "难度": "简单",
                "解析": "Python列表和大多数编程语言一样，索引从0开始。"
            },
            {
                "题号": 2,
                "题目": "要在列表末尾添加元素，应该使用______方法。",
                "类型": "fill_blank",
                "答案": "append",
                "难度": "简单",
                "解析": "append()方法用于在列表末尾添加元素。"
            },
            {
                "题号": 3,
                "题目": "编写代码创建一个列表并计算列表长度",
                "类型": "coding",
                "要求": "创建列表并输出其长度",
                "提示": "使用len()函数",
                "代码模板": "# 创建列表\nmy_list = [1, 2, 3, 4, 5]\n# 计算长度\nlength = ____\nprint(length)",
                "参考答案": "my_list = [1, 2, 3, 4, 5]\nlength = len(my_list)\nprint(length)"
            }
        ],
        "条件语句": [
            {
                "题号": 1,
                "题目": "Python中if语句的正确语法是？",
                "类型": "single_choice",
                "选项": ["if x > 0:", "if (x > 0)", "if x > 0", "if x > 0 then"],
                "答案": "选项A",
                "难度": "简单",
                "解析": "Python中if语句以冒号结尾，条件不需要括号。"
            },
            {
                "题号": 2,
                "题目": "elif是______的缩写。",
                "类型": "fill_blank",
                "答案": "else if",
                "难度": "简单",
                "解析": "elif是else if的简写形式，用于多个条件判断。"
            },
            {
                "题号": 3,
                "题目": "编写代码判断数字的正负",
                "类型": "coding",
                "要求": "判断变量x的值并输出结果",
                "提示": "使用if-elif-else结构",
                "代码模板": "x = 5\nif ____:\n    print('正数')\nelif x == 0:\n    print('零')\nelse:\n    print('负数')",
                "参考答案": "x = 5\nif x > 0:\n    print('正数')\nelif x == 0:\n    print('零')\nelse:\n    print('负数')",
                "难度": "简单"
            }
        ],
        "循环语句": [
            {
                "题号": 1,
                "题目": "以下哪种循环适合遍历列表？",
                "类型": "single_choice",
                "选项": ["while循环", "for循环", "do-while循环", "repeat循环"],
                "答案": "选项B",
                "难度": "简单",
                "解析": "for循环最适合遍历序列类型，如列表、字符串等。"
            },
            {
                "题号": 2,
                "题目": "break语句的作用是______。",
                "类型": "fill_blank",
                "答案": "跳出循环",
                "难度": "简单",
                "解析": "break用于立即终止循环。"
            },
            {
                "题号": 3,
                "题目": "编写代码使用for循环输出1到10",
                "类型": "coding",
                "要求": "输出1到10的数字",
                "提示": "使用range函数",
                "代码模板": "for i in ____:\n    print(i)",
                "参考答案": "for i in range(1, 11):\n    print(i)",
                "难度": "简单"
            }
        ],
        "函数": [
            {
                "题号": 1,
                "题目": "定义函数使用哪个关键字？",
                "类型": "single_choice",
                "选项": ["function", "def", "func", "define"],
                "答案": "选项B",
                "难度": "简单",
                "解析": "def是define的缩写，用于定义函数。"
            },
            {
                "题号": 2,
                "题目": "函数返回值使用______语句。",
                "类型": "fill_blank",
                "答案": "return",
                "难度": "简单",
                "解析": "return语句用于从函数返回值。"
            },
            {
                "题号": 3,
                "题目": "编写一个计算平方的函数",
                "类型": "coding",
                "要求": "定义函数计算并返回参数的平方",
                "提示": "使用def定义函数",
                "代码模板": "def square(x):\n    ____\n\nprint(square(5))",
                "参考答案": "def square(x):\n    return x * x\n\nprint(square(5))",
                "难度": "简单"
            }
        ],
        "类与对象": [
            {
                "题号": 1,
                "题目": "定义类使用哪个关键字？",
                "类型": "single_choice",
                "选项": ["class", "object", "def", "type"],
                "答案": "选项A",
                "难度": "简单",
                "解析": "class关键字用于定义类。"
            },
            {
                "题号": 2,
                "题目": "类的初始化方法是______。",
                "类型": "fill_blank",
                "答案": "__init__",
                "难度": "简单",
                "解析": "__init__是类的构造方法，用于初始化对象。"
            },
            {
                "题号": 3,
                "题目": "编写一个简单的类",
                "类型": "coding",
                "要求": "定义一个Person类，包含name属性和greet方法",
                "提示": "使用self访问实例属性",
                "代码模板": "class Person:\n    def ____(self, name):\n        self.name = name\n    \n    def greet(self):\n        print(f'Hello, {self.name}')\n\np = Person('Alice')\np.greet()",
                "参考答案": "class Person:\n    def __init__(self, name):\n        self.name = name\n    \n    def greet(self):\n        print(f'Hello, {self.name}')\n\np = Person('Alice')\np.greet()",
                "难度": "简单"
            }
        ]
    }

    def __init__(self):
        super().__init__("QuestionAgent")
        self.description = "根据用户水平生成练习题"

    async def process(self, profile: Dict) -> List[Dict]:
        """生成练习题 - 优先使用本地题库以提高响应速度"""
        topic = profile.get("检测到的话题", ["Python基础"])[0]
        level = profile.get("用户水平", "初学者")
        
        # 根据传入的topic查找相关题目
        import random
        
        # 先尝试找到匹配的主题
        matched_topics = []
        for key in self.local_questions.keys():
            if key in topic or topic in key:
                matched_topics.append(key)
        
        # 如果找到匹配的主题，从匹配的主题中随机选择
        if matched_topics:
            selected_topic = random.choice(matched_topics)
        else:
            # 如果没有匹配，随机选择一个主题
            selected_topic = random.choice(list(self.local_questions.keys()))
        
        return self.local_questions[selected_topic]

# =============================================================================
# 5. Path Planning Agent - 学习路径Agent
# =============================================================================

class PathPlanningAgent(BaseAgent):
    """
    Path Planning Agent - 学习路径Agent
    职责：生成个性化的Python学习路径
    输入：Profile Agent输出的学习画像
    输出：学习路径列表
    """

    def __init__(self):
        super().__init__("PathPlanningAgent")
        self.description = "生成个性化学习路径"

    async def process(self, profile: Dict) -> List[Dict]:
        """生成学习路径"""
        topic = profile.get("检测到的话题", ["Python基础"])[0]
        level = profile.get("用户水平", "初学者")
        
        system_prompt = f"""你是一个Python学习路径规划专家。请为{level}水平的学习者，基于当前学习的"{topic}"，生成一个15阶段的学习路径。

要求：
1. 从基础到进阶循序渐进
2. 每个阶段要有明确的学习目标
3. 每个阶段要有推荐的学习资源
4. 每个阶段要有预计学习时间
5. 根据用户当前话题调整路径重点

请以JSON格式返回：
{{
    "学习路径": [
        {{
            "阶段": 1,
            "主题": "阶段主题",
            "目标": "学习目标",
            "内容": "详细内容",
            "资源": ["资源1", "资源2"],
            "预计时间": "X小时",
            "状态": "已完成/进行中/未开始"
        }}
    ]
}}"""
        
        prompt = f"用户当前水平：{level}，正在学习：{topic}。请生成个性化学习路径。"
        
        ai_response = await call_deepseek_api(prompt, system_prompt)
        
        try:
            json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
            if json_match:
                ai_result = json.loads(json_match.group())
                path = ai_result.get("学习路径", [])
            else:
                path = []
        except:
            path = []
        
        # 如果AI生成失败，使用备用路径
        if not path:
            path = self._get_fallback_path(topic, level)
        
        return path
    
    def _get_fallback_path(self, topic: str, level: str) -> List[Dict]:
        """备用学习路径"""
        base_path = [
            {"阶段": 1, "主题": "Python基础语法", "目标": "掌握变量、数据类型、运算符", "内容": "变量定义、基本数据类型、运算符使用", "资源": ["Python官方文档", "菜鸟教程"], "预计时间": "3小时", "状态": "已完成"},
            {"阶段": 2, "主题": "输入输出与字符串", "目标": "掌握print、input和字符串操作", "内容": "print函数、input函数、字符串方法", "资源": ["Python字符串教程"], "预计时间": "2小时", "状态": "已完成"},
            {"阶段": 3, "主题": "条件判断", "目标": "掌握if-elif-else语句", "内容": "条件表达式、逻辑运算符、嵌套条件", "资源": ["条件判断教程"], "预计时间": "3小时", "状态": "已完成"},
            {"阶段": 4, "主题": "循环结构", "目标": "掌握for和while循环", "内容": "for循环、while循环、循环控制", "资源": ["循环教程"], "预计时间": "4小时", "状态": "进行中"},
            {"阶段": 5, "主题": "列表和元组", "目标": "掌握序列类型操作", "内容": "列表操作、元组特性、序列方法", "资源": ["列表教程"], "预计时间": "4小时", "状态": "未开始"},
            {"阶段": 6, "主题": "字典和集合", "目标": "掌握映射和集合类型", "内容": "字典操作、集合运算、哈希表原理", "资源": ["字典教程"], "预计时间": "3小时", "状态": "未开始"},
            {"阶段": 7, "主题": "函数基础", "目标": "掌握函数定义和调用", "内容": "函数定义、参数传递、返回值", "资源": ["函数教程"], "预计时间": "4小时", "状态": "未开始"},
            {"阶段": 8, "主题": "函数进阶", "目标": "掌握高级函数特性", "内容": "默认参数、可变参数、lambda表达式", "资源": ["高级函数教程"], "预计时间": "3小时", "状态": "未开始"},
            {"阶段": 9, "主题": "模块和包", "目标": "掌握模块化编程", "内容": "模块导入、包管理、标准库使用", "资源": ["模块教程"], "预计时间": "3小时", "状态": "未开始"},
            {"阶段": 10, "主题": "文件操作", "目标": "掌握文件读写", "内容": "文件打开、读写操作、上下文管理器", "资源": ["文件操作教程"], "预计时间": "3小时", "状态": "未开始"},
            {"阶段": 11, "主题": "异常处理", "目标": "掌握错误处理机制", "内容": "try-except、自定义异常、调试技巧", "资源": ["异常处理教程"], "预计时间": "3小时", "状态": "未开始"},
            {"阶段": 12, "主题": "面向对象基础", "目标": "掌握类和对象", "内容": "类定义、对象创建、属性和方法", "资源": ["面向对象教程"], "预计时间": "5小时", "状态": "未开始"},
            {"阶段": 13, "主题": "面向对象进阶", "目标": "掌握继承和多态", "内容": "继承机制、方法重写、多态性", "资源": ["继承多态教程"], "预计时间": "4小时", "状态": "未开始"},
            {"阶段": 14, "主题": "迭代器和生成器", "目标": "掌握高级迭代技术", "内容": "迭代器协议、生成器函数、yield关键字", "资源": ["生成器教程"], "预计时间": "4小时", "状态": "未开始"},
            {"阶段": 15, "主题": "装饰器和元编程", "目标": "掌握高级Python特性", "内容": "装饰器原理、元类、描述符", "资源": ["装饰器教程"], "预计时间": "5小时", "状态": "未开始"}
        ]
        return base_path

# =============================================================================
# 6. Review Agent - 学习建议Agent
# =============================================================================

class ReviewAgent(BaseAgent):
    """
    Review Agent - 学习建议Agent
    职责：综合分析所有Agent的输出，生成个性化学习建议
    输入：所有Agent的输出结果
    输出：学习建议字符串
    """

    def __init__(self):
        super().__init__("ReviewAgent")
        self.description = "综合生成个性化学习建议"

    async def process(self, agent_outputs: Dict) -> str:
        """生成学习建议"""
        profile = agent_outputs.get("profile", {})
        teaching = agent_outputs.get("teaching", "")
        questions = agent_outputs.get("question", [])
        path = agent_outputs.get("path", [])
        
        level = profile.get("用户水平", "初学者")
        topic = profile.get("检测到的话题", ["Python基础"])[0]
        status = profile.get("学习状态", "学习中")
        
        system_prompt = """你是一个Python学习顾问。请根据用户的学习情况，生成个性化的学习建议。

建议应该包括：
1. 对当前学习状态的评价
2. 针对性的学习建议（3-5条）
3. 下一步学习重点
4. 推荐的学习资源
5. 鼓励性的话语

请用中文回答，语气友好且专业。"""
        
        prompt = f"""用户学习情况：
- 水平：{level}
- 当前学习：{topic}
- 学习状态：{status}
- 练习题数量：{len(questions)}
- 学习路径阶段数：{len(path)}

请生成个性化学习建议。"""
        
        ai_response = await call_deepseek_api(prompt, system_prompt)
        
        if not ai_response:
            ai_response = self._get_fallback_review(level, topic, status)
        
        return ai_response
    
    def _get_fallback_review(self, level: str, topic: str, status: str) -> str:
        """备用学习建议"""
        return f"""
💡 学习建议

📊 当前状态分析：
你正在学习{topic}，当前处于{status}状态。作为{level}学习者，你的学习进度良好。

🎯 针对性建议：
1. 继续深入理解{topic}的核心概念
2. 多动手实践，完成更多练习题
3. 尝试将所学知识应用到实际项目中
4. 遇到问题时，先独立思考再寻求帮助
5. 定期复习已学内容，巩固记忆

📚 推荐资源：
• Python官方文档
• 菜鸟教程Python篇
• LeetCode算法练习

💪 加油！坚持学习，你一定可以掌握Python编程！
"""

# =============================================================================
# 7. AgentCoordinator - Agent协作调度器
# =============================================================================

class AgentCoordinator:
    """
    AgentCoordinator - Agent协作调度器
    职责：协调各Agent工作，管理输入输出流程
    """

    def __init__(self):
        self.profile_agent = ProfileAgent()
        self.teaching_agent = TeachingAgent()
        self.code_analysis_agent = CodeAnalysisAgent()
        self.question_agent = QuestionAgent()
        self.path_planning_agent = PathPlanningAgent()
        self.review_agent = ReviewAgent()

        self.agents = {
            "profile": self.profile_agent,
            "teaching": self.teaching_agent,
            "code_analysis": self.code_analysis_agent,
            "question": self.question_agent,
            "path": self.path_planning_agent,
            "review": self.review_agent
        }

    def get_all_agents_info(self) -> List[Dict]:
        """获取所有Agent信息"""
        return [agent.get_info() for agent in self.agents.values()]

    async def analyze_text(self, text: str) -> Dict:
        """分析文本，协调所有Agent工作"""
        # 1. Profile Agent处理
        profile_result = await self.profile_agent.process(text)
        
        # 2. 并行处理其他Agent
        teaching_task = self.teaching_agent.process(profile_result)
        question_task = self.question_agent.process(profile_result)
        path_task = self.path_planning_agent.process(profile_result)
        
        teaching_result, question_result, path_result = await asyncio.gather(
            teaching_task, question_task, path_task
        )
        
        # 3. Review Agent处理（依赖所有结果）
        review_input = {
            "profile": profile_result,
            "teaching": teaching_result,
            "question": question_result,
            "path": path_result
        }
        review_result = await self.review_agent.process(review_input)
        
        return {
            "profile": profile_result,
            "teaching": teaching_result,
            "question": question_result,
            "path": path_result,
            "review": review_result
        }

    async def analyze_code(self, code: str) -> Dict:
        """分析代码"""
        return await self.code_analysis_agent.process(code)

    async def get_similar_questions(self, topic: str) -> List[Dict]:
        """获取举一反三题目"""
        # 创建临时profile
        profile = {
            "检测到的话题": [topic],
            "用户水平": "初级"
        }
        questions = await self.question_agent.process(profile)
        return questions[:3]

# 创建全局协调器实例
coordinator = AgentCoordinator()

# =============================================================================
# FastAPI路由 - 认证相关
# =============================================================================

@app.post("/api/register", response_model=UserResponse)
async def register(user: UserCreate):
    """用户注册"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    # 检查用户名是否已存在
    cursor.execute("SELECT id FROM users WHERE username = ?", (user.username,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="用户名已存在")
    
    # 检查邮箱是否已存在
    cursor.execute("SELECT id FROM users WHERE email = ?", (user.email,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="邮箱已被注册")
    
    # 创建用户
    hashed_password = get_password_hash(user.password)
    cursor.execute(
        "INSERT INTO users (username, email, hashed_password) VALUES (?, ?, ?)",
        (user.username, user.email, hashed_password)
    )
    conn.commit()
    
    # 获取新用户
    cursor.execute("SELECT * FROM users WHERE username = ?", (user.username,))
    new_user = cursor.fetchone()
    conn.close()
    
    return {
        "id": new_user[0],
        "username": new_user[1],
        "email": new_user[2],
        "learning_level": new_user[6],
        "total_practice_time": new_user[7],
        "completed_exercises": new_user[8]
    }

@app.post("/api/login", response_model=Token)
async def login(user: UserLogin):
    """用户登录"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM users WHERE username = ?", (user.username,))
    db_user = cursor.fetchone()
    
    if not db_user or not verify_password(user.password, db_user[3]):
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # 更新最后登录时间
    cursor.execute(
        "UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?",
        (db_user[0],)
    )
    conn.commit()
    conn.close()
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/api/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    """获取当前用户信息"""
    return current_user

# =============================================================================
# FastAPI路由 - 学习相关
# =============================================================================

@app.get("/api/analyze")
async def analyze(
    text: str = Query(..., description="用户输入的文本"),
    current_user: dict = Depends(get_current_user)
):
    """分析用户输入，返回完整学习分析结果"""
    results = await coordinator.analyze_text(text)
    
    # 保存学习记录
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO learning_records (user_id, topic, content) VALUES (?, ?, ?)",
        (current_user["id"], results["profile"]["检测到的话题"][0], text)
    )
    conn.commit()
    conn.close()
    
    return {
        "学习画像": results["profile"],
        "知识讲解": results["teaching"],
        "练习题": results["question"],
        "学习路径": results["path"],
        "学习建议": results["review"]
    }

@app.post("/api/learn")
async def learn(
    request: dict,
    current_user: dict = Depends(get_current_user)
):
    """学习助手API - 处理用户问题，返回学习内容"""
    text = request.get("text", "")
    conversation_id = request.get("conversation_id", "")
    
    if not text.strip():
        return {"error": "请输入问题"}
    
    results = await coordinator.analyze_text(text)
    
    # 保存学习记录
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO learning_records (user_id, topic, content) VALUES (?, ?, ?)",
        (current_user["id"], results["profile"]["检测到的话题"][0], text)
    )
    conn.commit()
    conn.close()
    
    # 将中文键名转换为英文键名，以便前端正确显示
    formatted_questions = []
    for q in results["question"]:
        formatted_q = {
            "question": q.get("题目", q.get("问题", "")),
            "type": q.get("类型", q.get("type", "single_choice")),
            "options": q.get("选项", q.get("options", [])),
            "answer": q.get("答案", q.get("answer", "")),
            "difficulty": q.get("难度", q.get("difficulty", "简单")),
            "analysis": q.get("解析", q.get("analysis", ""))
        }
        # 处理编程题特殊字段
        if formatted_q["type"] == "coding":
            formatted_q["requirements"] = q.get("要求", q.get("requirements", ""))
            formatted_q["hint"] = q.get("提示", q.get("hint", ""))
            formatted_q["code_template"] = q.get("代码模板", q.get("code_template", ""))
            formatted_q["correct_answer"] = q.get("正确答案", q.get("correct_answer", ""))
        formatted_questions.append(formatted_q)
    
    return {
        "teaching_content": results["teaching"],
        "questions": formatted_questions,
        "profile": results.get("profile", {}),
        "learning_path": results.get("path", ""),
        "review": results.get("review", "")
    }

def enhanced_rule_analysis(code: str) -> list:
    """增强的规则代码分析，检测各类Python错误"""
    errors = []
    lines = code.split('\n')

    # 1. 语法错误检测
    colon_keywords = ['if', 'elif', 'else', 'for', 'while', 'def', 'class', 'try', 'except', 'finally', 'with']
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        for kw in colon_keywords:
            if stripped.startswith(kw + ' ') or stripped == kw:
                if not stripped.rstrip().endswith(':'):
                    errors.append({
                        "type": "语法错误", "message": f"第{i}行：'{kw}'语句缺少冒号(:)",
                        "description": f"Python中{kw}语句必须以冒号(:)结尾。缺少冒号会导致SyntaxError。",
                        "line": i, "severity": "高",
                        "solution": f"在{kw}语句末尾添加冒号",
                        "corrected_code": stripped + ":"
                    })
                    break

    # 2. 括号匹配
    stack = []
    pairs = {'(': ')', '[': ']', '{': '}'}
    for i, line in enumerate(lines, 1):
        for ch in line:
            if ch in pairs:
                stack.append((pairs[ch], i))
            elif ch in pairs.values():
                if stack and stack[-1][0] == ch:
                    stack.pop()
                elif not stack:
                    errors.append({
                        "type": "语法错误", "message": f"第{i}行：多余的'{ch}'",
                        "description": f"'{ch}'前面没有匹配的左括号，这会导致语法错误。",
                        "line": i, "severity": "高",
                        "solution": "删除多余的右括号或添加匹配的左括号",
                        "corrected_code": ""
                    })
    for expected, line_num in stack:
        errors.append({
            "type": "语法错误", "message": f"第{line_num}行：括号不匹配，缺少'{expected}'",
            "description": f"在{line_num}行附近有左括号没有闭合，缺少对应的'{expected}'。",
            "line": line_num, "severity": "高",
            "solution": f"在合适位置添加'{expected}'以闭合括号",
            "corrected_code": ""
        })

    # 3. 运行时错误：除零
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if ('/ len(' in line or '/len(' in line) and 'len(' in line:
            errors.append({
                "type": "运行时错误", "message": f"第{i}行：可能的除零错误(ZeroDivisionError)",
                "description": "当使用len()的结果作为除数时，如果容器为空（len返回0），会触发ZeroDivisionError。",
                "line": i, "severity": "高",
                "solution": "在进行除法前检查容器是否为空：if len(x) == 0: return 0",
                "corrected_code": ""
            })
        if '/ 0' in line or '/0' in line.replace(' ', ''):
            if not stripped.startswith('#') and not stripped.startswith("'") and not stripped.startswith('"'):
                errors.append({
                    "type": "运行时错误", "message": f"第{i}行：直接除以0",
                    "description": "除以0会触发ZeroDivisionError，这通常是逻辑错误。",
                    "line": i, "severity": "高",
                    "solution": "检查除数是否可能为0，添加判断条件",
                    "corrected_code": ""
                })

    # 4. 未完成占位符
    for i, line in enumerate(lines, 1):
        if '____' in line:
            errors.append({
                "type": "代码不完整", "message": f"第{i}行：存在未完成的占位符'____'",
                "description": "代码中有'____'占位符，表示此处需要填写实际代码。当前代码是不完整的。",
                "line": i, "severity": "中",
                "solution": "将____替换为实际的代码逻辑",
                "corrected_code": ""
            })

    # 5. 条件永远为True/False
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if re.search(r'if\s+True\s*:', stripped):
            errors.append({
                "type": "逻辑错误", "message": f"第{i}行：条件永远为True",
                "description": "if True: 条件永远成立，else分支永远不会执行。这可能不是预期的逻辑。",
                "line": i, "severity": "中",
                "solution": "检查条件表达式是否正确",
                "corrected_code": ""
            })
        if re.search(r'if\s+False\s*:', stripped):
            errors.append({
                "type": "逻辑错误", "message": f"第{i}行：条件永远为False",
                "description": "if False: 条件永远不成立，该分支永远不会执行。",
                "line": i, "severity": "中",
                "solution": "检查条件表达式是否正确",
                "corrected_code": ""
            })

    # 6. range(len()) 风格建议
    for i, line in enumerate(lines, 1):
        if 'for' in line and 'range(len(' in line:
            errors.append({
                "type": "代码风格", "message": f"第{i}行：建议使用enumerate()代替range(len())",
                "description": "使用range(len(list))遍历列表不是Pythonic的做法，建议使用enumerate()或直接遍历。",
                "line": i, "severity": "低",
                "solution": "使用 for i, item in enumerate(list) 或 for item in list",
                "corrected_code": ""
            })

    # 7. 赋值语句不完整
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith('=') or (stripped.endswith('=') and not stripped.startswith('#') and '==' not in stripped):
            errors.append({
                "type": "语法错误", "message": f"第{i}行：赋值语句不完整",
                "description": "赋值语句需要有左值和右值。以=开头或结尾的语句是不完整的。",
                "line": i, "severity": "高",
                "solution": "补全赋值语句的左右两边",
                "corrected_code": ""
            })

    # 8. 空代码块(pass)
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped == 'pass' and i > 1:
            prev = lines[i-2].strip() if i >= 2 else ""
            if prev and (prev.endswith(':') or any(prev.startswith(kw) for kw in colon_keywords)):
                errors.append({
                    "type": "代码不完整", "message": f"第{i}行：空代码块(仅pass)",
                    "description": "代码块中只有pass语句，表示此处的功能尚未实现。",
                    "line": i, "severity": "低",
                    "solution": "实现实际的代码逻辑替换pass语句",
                    "corrected_code": ""
                })

    # 9. f-string大括号不匹配
    for i, line in enumerate(lines, 1):
        if ('f"' in line or "f'" in line) and not line.strip().startswith('#'):
            open_b = line.count('{') - line.count('{{') * 2
            close_b = line.count('}') - line.count('}}') * 2
            if open_b != close_b:
                errors.append({
                    "type": "语法错误", "message": f"第{i}行：f-string中大括号不匹配",
                    "description": f"f-string中的大括号需要成对出现。",
                    "line": i, "severity": "高",
                    "solution": "检查并修正f-string中的大括号配对",
                    "corrected_code": ""
                })

    # 10. 缩进混用检测
    has_tab = any(line.startswith('\t') for line in lines)
    has_space = any(line.startswith(' ') for line in lines)
    if has_tab and has_space:
        errors.append({
            "type": "代码风格", "message": "缩进方式不一致",
            "description": "代码中同时使用了Tab和空格进行缩进，可能导致IndentationError。",
            "line": 1, "severity": "中",
            "solution": "统一使用空格（推荐4个空格）进行缩进",
            "corrected_code": ""
        })

    return errors


@app.get("/api/code/analyze")
async def analyze_code_get(
    code: str = Query(..., description="待分析的Python代码"),
    current_user: dict = Depends(get_current_user)
):
    """分析Python代码"""
    result = await coordinator.analyze_code(code)
    return result


@app.post("/api/analyze-code")
async def analyze_code_post(
    request: dict,
    current_user: dict = Depends(get_current_user)
):
    """分析Python代码（POST）- 综合规则检测 + AI分析"""
    code = request.get("code", "")
    if not code.strip():
        return {"errors": [], "suggestions": [], "optimized_code": ""}

    # 1. 先用增强的规则检测
    rule_errors = enhanced_rule_analysis(code)

    # 2. 再用AI深度分析
    system_prompt = """你是一个专业的Python代码审查专家。请仔细分析以下代码中的所有问题：

1. 语法错误（SyntaxError）：缺少冒号、括号不匹配、缩进错误、关键字拼写错误等
2. 运行时错误（RuntimeError）：除零错误、索引越界、类型错误、变量未定义、NoneType错误等
3. 逻辑错误：条件判断错误、循环边界错误、错误的数据处理逻辑等
4. 代码风格问题：PEP8规范、变量命名、代码结构等
5. 安全隐患：eval/insecure deserialization等
6. 性能问题：不必要的循环嵌套、低效的数据结构使用等

请以JSON格式返回（只返回JSON，不要其他文字）：
{
    "errors": [
        {
            "type": "错误类型",
            "message": "简短标题",
            "description": "详细说明这个错误",
            "line": 行号数字,
            "severity": "高/中/低",
            "solution": "具体的修复建议",
            "corrected_code": "修复后的代码片段"
        }
    ],
    "suggestions": [
        {"type": "代码风格/性能优化/最佳实践", "message": "建议内容"}
    ],
    "optimized_code": "整体优化后的完整代码"
}

注意：line字段必须是数字，corrected_code是修复后的代码（不是原始代码），如果没有错误则errors为空数组[]。"""

    prompt = f"请审查并分析这段Python代码中的所有问题和错误：\n\n```python\n{code}\n```"

    ai_errors = []
    ai_suggestions = []
    optimized_code = ""

    try:
        ai_response = await call_deepseek_api(prompt, system_prompt, temperature=0.3)
        json_match = re.search(r'\{[\s\S]*\}', ai_response)
        if json_match:
            ai_result = json.loads(json_match.group())
            ai_errors = ai_result.get("errors", [])
            ai_suggestions = ai_result.get("suggestions", [])
            optimized_code = ai_result.get("optimized_code", "")
    except Exception as e:
        print(f"AI分析失败: {e}")

    # 3. 合并规则检测和AI分析结果，去重
    all_errors = list(rule_errors)
    existing_messages = {e.get("message", "") for e in rule_errors}
    for e in ai_errors:
        if e.get("message", "") not in existing_messages:
            all_errors.append(e)
            existing_messages.add(e.get("message", ""))

    # 合并建议
    all_suggestions = ai_suggestions[:]

    # 基于错误自动生成建议
    if not any(e.get("severity") == "高" for e in all_errors) and all_errors:
        all_suggestions.append({"type": "整体评价", "message": "代码有一些小问题，但不影响基本逻辑，注意细节即可"})
    if not all_errors:
        all_suggestions.append({"type": "整体评价", "message": "未检测到明显错误，代码质量良好！继续保持。"})

    return {
        "errors": all_errors,
        "suggestions": all_suggestions,
        "optimized_code": optimized_code
    }

@app.post("/api/code/explain")
async def explain_code(
    request: dict,
    current_user: dict = Depends(get_current_user)
):
    """解释Python代码"""
    code = request.get("code", "")
    if not code.strip():
        return {"error": "请输入代码"}
    
    system_prompt = """你是一个专业的Python代码解释器。请详细解释以下代码的功能和执行过程：
1. 整体功能概述
2. 逐行解释（关键代码行）
3. 变量的作用
4. 函数的作用和参数
5. 执行流程
6. 输出结果说明

请用中文回答，通俗易懂，适合初学者理解。"""
    
    prompt = f"请解释这段Python代码：\n\n```python\n{code}\n```"
    
    print(f"正在解释代码，长度={len(code)}")
    explanation = await call_deepseek_api(prompt, system_prompt)
    print(f"代码解释完成，长度={len(explanation)}")
    
    return {"explanation": explanation}

@app.post("/api/code/run")
async def run_code(
    request: dict,
    current_user: dict = Depends(get_current_user)
):
    code = request.get("code", "")
    """在线执行Python代码（使用子进程隔离执行，带超时保护）"""
    import subprocess
    import tempfile
    import time

    result = {
        "success": True,
        "output": "",
        "error": "",
        "return_value": None,
        "execution_time_ms": 0
    }

    if not code.strip():
        result["success"] = False
        result["error"] = "请输入代码"
        return result

    start_time = time.time()
    try:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
            f.write(code)
            temp_path = f.name

        proc = subprocess.run(
            ["python", temp_path],
            capture_output=True,
            text=True,
            timeout=5
        )

        elapsed = int((time.time() - start_time) * 1000)
        result["execution_time_ms"] = elapsed

        if proc.stdout:
            result["output"] = proc.stdout.rstrip()
        if proc.stderr:
            result["error"] = proc.stderr.rstrip()
            result["success"] = False

        if proc.returncode == 0 and not proc.stderr:
            result["success"] = True

    except subprocess.TimeoutExpired:
        result["success"] = False
        result["error"] = "代码执行超时（超过5秒），请检查是否有无限循环"
        result["execution_time_ms"] = int((time.time() - start_time) * 1000)
    except Exception as e:
        result["success"] = False
        result["error"] = f"执行出错：{str(e)}"
        result["execution_time_ms"] = int((time.time() - start_time) * 1000)
    finally:
        try:
            if temp_path:
                os.unlink(temp_path)
        except:
            pass

    # 保存代码提交记录
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO code_submissions (user_id, code, result, is_correct) VALUES (?, ?, ?, ?)",
        (current_user["id"], code, json.dumps(result), result["success"])
    )

    # 更新用户的完成练习数和练习时长
    cursor.execute(
        "UPDATE users SET completed_exercises = completed_exercises + 1, total_practice_time = total_practice_time + 5 WHERE id = ?",
        (current_user["id"],)
    )

    # 自动提升所有"未学习"的知识点为"学习中"并增长进度
    cursor.execute(
        "UPDATE learning_progress SET status = '学习中', progress = MIN(100, progress + 8) WHERE user_id = ? AND status = '未学习'",
        (current_user["id"],)
    )
    # 随机提升一些"学习中"的知识点进度
    cursor.execute(
        "UPDATE learning_progress SET progress = MIN(100, progress + 5) WHERE user_id = ? AND status = '学习中' AND progress < 80 ORDER BY RANDOM() LIMIT 3",
        (current_user["id"],)
    )

    # 进度达到80的自动晋级为"已掌握"
    cursor.execute(
        "UPDATE learning_progress SET status = '已掌握' WHERE user_id = ? AND progress >= 80 AND status = '学习中'",
        (current_user["id"],)
    )

    # 获取更新后的用户数据
    cursor.execute("SELECT completed_exercises, total_practice_time FROM users WHERE id = ?", (current_user["id"],))
    user_data = cursor.fetchone()
    exercises = user_data[0]
    practice_time = user_data[1]

    # 获取用户掌握的知识点数
    cursor.execute("SELECT COUNT(*) FROM learning_progress WHERE user_id = ? AND status = '已掌握'", (current_user["id"],))
    topics = cursor.fetchone()[0]

    # 计算新的学习等级
    new_level = calculate_learning_level(exercises, topics, practice_time)

    # 更新学习等级
    cursor.execute("UPDATE users SET learning_level = ? WHERE id = ?", (new_level, current_user["id"]))

    conn.commit()
    conn.close()

    return result

@app.get("/api/similar")
async def get_similar_question(
    topic: str = Query(..., description="题目主题"),
    current_user: dict = Depends(get_current_user)
):
    """获取举一反三题目"""
    questions = await coordinator.get_similar_questions(topic)
    return {
        "original_topic": topic,
        "similar_questions": questions
    }

@app.get("/api/history/learning")
async def get_learning_history(current_user: dict = Depends(get_current_user)):
    """获取学习历史"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    cursor.execute(
        "SELECT topic, content, created_at FROM learning_records WHERE user_id = ? ORDER BY created_at DESC",
        (current_user["id"],)
    )
    records = cursor.fetchall()
    conn.close()
    
    return [
        {"topic": r[0], "content": r[1], "created_at": r[2]}
        for r in records
    ]

@app.get("/api/history/code")
async def get_code_history(current_user: dict = Depends(get_current_user)):
    """获取代码提交历史"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    cursor.execute(
        "SELECT code, result, is_correct, created_at FROM code_submissions WHERE user_id = ? ORDER BY created_at DESC",
        (current_user["id"],)
    )
    records = cursor.fetchall()
    conn.close()
    
    return [
        {"code": r[0], "result": json.loads(r[1]), "is_correct": r[2], "created_at": r[3]}
        for r in records
    ]

# =============================================================================
# 新增功能API - 学习进度与智能推荐
# =============================================================================

@app.get("/api/knowledge/categories")
async def get_knowledge_categories():
    """获取知识点分类"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT category FROM knowledge_points ORDER BY category")
    categories = [row[0] for row in cursor.fetchall()]
    conn.close()
    return {"categories": categories}

@app.get("/api/knowledge/topics")
async def get_topics_by_category(category: str = Query(None)):
    """获取知识点列表"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    if category:
        cursor.execute(
            "SELECT topic, difficulty, description, estimated_time FROM knowledge_points WHERE category = ? ORDER BY topic",
            (category,)
        )
    else:
        cursor.execute("SELECT topic, difficulty, description, estimated_time FROM knowledge_points ORDER BY category, topic")
    
    topics = [
        {"topic": r[0], "difficulty": r[1], "description": r[2], "estimated_time": r[3]}
        for r in cursor.fetchall()
    ]
    conn.close()
    return {"topics": topics}

@app.get("/api/progress")
async def get_learning_progress(current_user: dict = Depends(get_current_user)):
    """获取用户学习进度"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    # 获取学习进度
    cursor.execute(
        "SELECT topic, status, progress, last_studied FROM learning_progress WHERE user_id = ?",
        (current_user["id"],)
    )
    progress = [
        {"topic": r[0], "status": r[1], "progress": r[2], "last_studied": r[3]}
        for r in cursor.fetchall()
    ]
    
    # 如果用户没有学习进度记录，初始化所有知识点
    if not progress:
        cursor.execute("SELECT topic FROM knowledge_points")
        topics = [row[0] for row in cursor.fetchall()]
        
        for topic in topics:
            cursor.execute(
                "INSERT INTO learning_progress (user_id, topic, status, progress) VALUES (?, ?, '未学习', 0)",
                (current_user["id"], topic)
            )
        
        conn.commit()
        
        # 重新获取进度
        cursor.execute(
            "SELECT topic, status, progress, last_studied FROM learning_progress WHERE user_id = ?",
            (current_user["id"],)
        )
        progress = [
            {"topic": r[0], "status": r[1], "progress": r[2], "last_studied": r[3]}
            for r in cursor.fetchall()
        ]
    
    # 获取统计信息
    cursor.execute("SELECT COUNT(*) FROM learning_progress WHERE user_id = ? AND status = '已掌握'", (current_user["id"],))
    mastered_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM learning_progress WHERE user_id = ? AND status = '学习中'", (current_user["id"],))
    learning_count = cursor.fetchone()[0]
    
    conn.close()
    
    return {
        "progress": progress,
        "statistics": {
            "mastered_count": mastered_count,
            "learning_count": learning_count,
            "total_topics": len(progress)
        }
    }

@app.post("/api/progress/update")
async def update_learning_progress(
    topic: str,
    progress: int = 0,
    status: str = "学习中",
    current_user: dict = Depends(get_current_user)
):
    """更新学习进度"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    # 检查是否已有记录
    cursor.execute(
        "SELECT id FROM learning_progress WHERE user_id = ? AND topic = ?",
        (current_user["id"], topic)
    )
    existing = cursor.fetchone()
    
    if existing:
        cursor.execute(
            "UPDATE learning_progress SET progress = ?, status = ?, last_studied = CURRENT_TIMESTAMP WHERE id = ?",
            (progress, status, existing[0])
        )
    else:
        cursor.execute(
            "INSERT INTO learning_progress (user_id, topic, progress, status, last_studied) VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)",
            (current_user["id"], topic, progress, status)
        )
    
    conn.commit()
    conn.close()
    
    # 检查成就
    await check_achievements(current_user["id"], progress, status)
    
    return {"success": True, "message": "学习进度已更新"}

@app.get("/api/notes")
async def get_notes(current_user: dict = Depends(get_current_user), topic: str = Query(None)):
    """获取学习笔记"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    if topic:
        cursor.execute(
            "SELECT id, topic, content, created_at, updated_at FROM learning_notes WHERE user_id = ? AND topic = ? ORDER BY updated_at DESC",
            (current_user["id"], topic)
        )
    else:
        cursor.execute(
            "SELECT id, topic, content, created_at, updated_at FROM learning_notes WHERE user_id = ? ORDER BY updated_at DESC",
            (current_user["id"],)
        )
    
    notes = [
        {"id": r[0], "topic": r[1], "content": r[2], "created_at": r[3], "updated_at": r[4]}
        for r in cursor.fetchall()
    ]
    conn.close()
    return {"notes": notes}

class NoteCreate(BaseModel):
    topic: str
    content: str

class NoteUpdate(BaseModel):
    topic: Optional[str] = None
    content: str

@app.post("/api/notes")
async def create_note(
    note: NoteCreate,
    current_user: dict = Depends(get_current_user)
):
    """创建学习笔记"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    cursor.execute(
        "INSERT INTO learning_notes (user_id, topic, content) VALUES (?, ?, ?)",
        (current_user["id"], note.topic, note.content)
    )
    conn.commit()
    
    note_id = cursor.lastrowid
    conn.close()
    
    return {"success": True, "note_id": note_id}

@app.put("/api/notes/{note_id}")
async def update_note(
    note_id: int,
    note: NoteUpdate,
    current_user: dict = Depends(get_current_user)
):
    """更新学习笔记"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    if note.topic:
        cursor.execute(
            "UPDATE learning_notes SET topic = ?, content = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ?",
            (note.topic, note.content, note_id, current_user["id"])
        )
    else:
        cursor.execute(
            "UPDATE learning_notes SET content = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ?",
            (note.content, note_id, current_user["id"])
        )
    conn.commit()
    conn.close()
    
    return {"success": True}

@app.delete("/api/notes/{note_id}")
async def delete_note(
    note_id: int,
    current_user: dict = Depends(get_current_user)
):
    """删除学习笔记"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    cursor.execute(
        "DELETE FROM learning_notes WHERE id = ? AND user_id = ?",
        (note_id, current_user["id"])
    )
    conn.commit()
    conn.close()
    
    return {"success": True}

@app.get("/api/achievements")
async def get_achievements(current_user: dict = Depends(get_current_user)):
    """获取用户成就"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    cursor.execute(
        "SELECT achievement_name, description, icon, unlocked_at FROM achievements WHERE user_id = ? ORDER BY unlocked_at DESC",
        (current_user["id"],)
    )
    achievements = [
        {"name": r[0], "description": r[1], "icon": r[2], "unlocked_at": r[3]}
        for r in cursor.fetchall()
    ]
    conn.close()
    
    return {"achievements": achievements}

@app.get("/api/achievements/all")
async def get_all_achievements(current_user: dict = Depends(get_current_user)):
    """获取所有成就（包括已解锁和未解锁）及其解锁条件"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    # 获取已解锁的成就
    cursor.execute("SELECT achievement_name, icon, description, unlocked_at FROM achievements WHERE user_id = ?", (current_user["id"],))
    unlocked_achievements = {row[0]: {"icon": row[1], "description": row[2], "unlocked_at": row[3]} for row in cursor.fetchall()}
    
    # 获取用户当前统计
    cursor.execute("SELECT COUNT(*) FROM learning_progress WHERE user_id = ? AND status = '已掌握'", (current_user["id"],))
    mastered_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM code_submissions WHERE user_id = ?", (current_user["id"],))
    code_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM code_submissions WHERE user_id = ? AND is_correct = 1", (current_user["id"],))
    correct_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM learning_notes WHERE user_id = ?", (current_user["id"],))
    notes_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT total_practice_time FROM users WHERE id = ?", (current_user["id"],))
    practice_time = cursor.fetchone()[0] or 0
    
    cursor.execute("SELECT completed_exercises FROM users WHERE id = ?", (current_user["id"],))
    exercises_count = cursor.fetchone()[0] or 0
    
    cursor.execute("SELECT learning_level FROM users WHERE id = ?", (current_user["id"],))
    learning_level = cursor.fetchone()[0] or "初学者"
    
    conn.close()
    
    # 所有成就及其解锁条件
    all_achievements = [
        # 知识点相关
        {"name": "初学者", "icon": "🌱", "condition": "掌握1个知识点", "requirement": {"type": "topics", "value": 1}, "category": "知识点"},
        {"name": "勤奋学习者", "icon": "📚", "condition": "掌握5个知识点", "requirement": {"type": "topics", "value": 5}, "category": "知识点"},
        {"name": "学霸", "icon": "🏆", "condition": "掌握10个知识点", "requirement": {"type": "topics", "value": 10}, "category": "知识点"},
        {"name": "知识渊博", "icon": "📖", "condition": "掌握20个知识点", "requirement": {"type": "topics", "value": 20}, "category": "知识点"},
        {"name": "博学多才", "icon": "⭐", "condition": "掌握30个知识点", "requirement": {"type": "topics", "value": 30}, "category": "知识点"},
        # 代码提交相关
        {"name": "代码新手", "icon": "💻", "condition": "提交1次代码", "requirement": {"type": "code_count", "value": 1}, "category": "代码"},
        {"name": "代码达人", "icon": "👨‍💻", "condition": "提交10次代码", "requirement": {"type": "code_count", "value": 10}, "category": "代码"},
        {"name": "代码大师", "icon": "🧑‍💻", "condition": "提交50次代码", "requirement": {"type": "code_count", "value": 50}, "category": "代码"},
        {"name": "代码王者", "icon": "👑", "condition": "提交100次代码", "requirement": {"type": "code_count", "value": 100}, "category": "代码"},
        {"name": "完美代码", "icon": "✅", "condition": "首次正确提交", "requirement": {"type": "correct_count", "value": 1}, "category": "代码"},
        # 笔记相关
        {"name": "记录者", "icon": "📝", "condition": "写下1篇笔记", "requirement": {"type": "notes", "value": 1}, "category": "笔记"},
        {"name": "笔记达人", "icon": "📒", "condition": "写下10篇笔记", "requirement": {"type": "notes", "value": 10}, "category": "笔记"},
        # 练习时长相关
        {"name": "初露锋芒", "icon": "⏱️", "condition": "累计练习30分钟", "requirement": {"type": "practice_time", "value": 30}, "category": "练习"},
        {"name": "持之以恒", "icon": "⌛", "condition": "累计练习1小时", "requirement": {"type": "practice_time", "value": 60}, "category": "练习"},
        {"name": "废寝忘食", "icon": "🔥", "condition": "累计练习5小时", "requirement": {"type": "practice_time", "value": 300}, "category": "练习"},
        {"name": "夜以继日", "icon": "🌙", "condition": "累计练习10小时", "requirement": {"type": "practice_time", "value": 600}, "category": "练习"},
        # 练习次数相关
        {"name": "勤能补拙", "icon": "💪", "condition": "完成10次练习", "requirement": {"type": "exercises", "value": 10}, "category": "练习"},
        {"name": "熟能生巧", "icon": "⚡", "condition": "完成50次练习", "requirement": {"type": "exercises", "value": 50}, "category": "练习"},
        {"name": "炉火纯青", "icon": "🌟", "condition": "完成100次练习", "requirement": {"type": "exercises", "value": 100}, "category": "练习"},
        # 等级相关
        {"name": "入门新手", "icon": "🚪", "condition": "达到入门等级", "requirement": {"type": "level", "value": "入门"}, "category": "等级"},
        {"name": "初出茅庐", "icon": "🎯", "condition": "达到初级等级", "requirement": {"type": "level", "value": "初级"}, "category": "等级"},
        {"name": "渐入佳境", "icon": "📈", "condition": "达到中级等级", "requirement": {"type": "level", "value": "中级"}, "category": "等级"},
        {"name": "登堂入室", "icon": "🔝", "condition": "达到高级等级", "requirement": {"type": "level", "value": "高级"}, "category": "等级"},
        {"name": "一代宗师", "icon": "👑", "condition": "达到大师等级", "requirement": {"type": "level", "value": "大师"}, "category": "等级"},
    ]
    
    # 构建用户当前数据
    user_stats = {
        "topics": mastered_count,
        "code_count": code_count,
        "correct_count": correct_count,
        "notes": notes_count,
        "practice_time": practice_time,
        "exercises": exercises_count,
        "level": learning_level
    }
    
    # 判断每个成就的解锁状态和进度
    result = []
    for ach in all_achievements:
        req_type = ach["requirement"]["type"]
        req_value = ach["requirement"]["value"]
        current_value = user_stats.get(req_type, 0)
        
        is_unlocked = ach["name"] in unlocked_achievements
        progress = 0
        
        if req_type == "level":
            level_order = ["初学者", "入门", "初级", "中级", "高级", "专家", "大师"]
            current_idx = level_order.index(current_value) if current_value in level_order else 0
            target_idx = level_order.index(req_value) if req_value in level_order else 0
            progress = min(100, int((current_idx / target_idx) * 100)) if target_idx > 0 else 0
            is_unlocked = current_idx >= target_idx
        elif req_type == "level_exact":
            is_unlocked = current_value == req_value
            progress = 100 if is_unlocked else 0
        else:
            progress = min(100, int((current_value / req_value) * 100)) if req_value > 0 else 0
        
        result.append({
            "name": ach["name"],
            "icon": ach["icon"],
            "condition": ach["condition"],
            "category": ach["category"],
            "unlocked": is_unlocked,
            "unlocked_at": unlocked_achievements.get(ach["name"], {}).get("unlocked_at"),
            "progress": progress,
            "current": current_value,
            "target": req_value
        })
    
    return {
        "achievements": result,
        "user_stats": user_stats,
        "total_count": len(all_achievements),
        "unlocked_count": len(unlocked_achievements)
    }

async def check_achievements(user_id: int, progress: int, status: str):
    """检查并解锁成就"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    # 获取已解锁的成就
    cursor.execute("SELECT achievement_name FROM achievements WHERE user_id = ?", (user_id,))
    unlocked = {row[0] for row in cursor.fetchall()}
    
    # 获取用户统计
    cursor.execute("SELECT COUNT(*) FROM learning_progress WHERE user_id = ? AND status = '已掌握'", (user_id,))
    mastered_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM code_submissions WHERE user_id = ?", (user_id,))
    code_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM code_submissions WHERE user_id = ? AND is_correct = 1", (user_id,))
    correct_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM learning_notes WHERE user_id = ?", (user_id,))
    notes_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT total_practice_time FROM users WHERE id = ?", (user_id,))
    practice_time = cursor.fetchone()[0]
    
    cursor.execute("SELECT completed_exercises FROM users WHERE id = ?", (user_id,))
    exercises_count = cursor.fetchone()[0]
    
    # 检查连续学习天数
    cursor.execute("SELECT DISTINCT DATE(created_at) FROM learning_records WHERE user_id = ? ORDER BY created_at DESC LIMIT 7", (user_id,))
    recent_dates = [row[0] for row in cursor.fetchall()]
    consecutive_days = 0
    if recent_dates:
        today = datetime.now().date()
        for i in range(7):
            check_date = today - timedelta(days=i)
            if str(check_date) in recent_dates:
                consecutive_days += 1
            else:
                break
    
    # 获取用户等级
    cursor.execute("SELECT learning_level FROM users WHERE id = ?", (user_id,))
    learning_level = cursor.fetchone()[0]
    
    # 成就列表
    achievements_to_check = [
        # 知识点相关
        ("初学者", "完成第一次学习", "🌱", mastered_count >= 1),
        ("勤奋学习者", "掌握5个知识点", "📚", mastered_count >= 5),
        ("学霸", "掌握10个知识点", "🏆", mastered_count >= 10),
        ("知识渊博", "掌握20个知识点", "📖", mastered_count >= 20),
        ("博学多才", "掌握30个知识点", "⭐", mastered_count >= 30),
        # 代码提交相关
        ("代码新手", "第一次提交代码", "💻", code_count >= 1),
        ("代码达人", "提交10次代码", "👨‍💻", code_count >= 10),
        ("代码大师", "提交50次代码", "🧑‍💻", code_count >= 50),
        ("代码王者", "提交100次代码", "👑", code_count >= 100),
        ("完美代码", "首次正确提交", "✅", correct_count >= 1),
        # 笔记相关
        ("记录者", "写下第一篇笔记", "📝", notes_count >= 1),
        ("笔记达人", "写下10篇笔记", "📒", notes_count >= 10),
        # 练习时长相关
        ("初露锋芒", "累计练习30分钟", "⏱️", practice_time >= 30),
        ("持之以恒", "累计练习1小时", "⌛", practice_time >= 60),
        ("废寝忘食", "累计练习5小时", "🔥", practice_time >= 300),
        ("夜以继日", "累计练习10小时", "🌙", practice_time >= 600),
        # 练习次数相关
        ("勤能补拙", "完成10次练习", "💪", exercises_count >= 10),
        ("熟能生巧", "完成50次练习", "⚡", exercises_count >= 50),
        ("炉火纯青", "完成100次练习", "🌟", exercises_count >= 100),
        # 连续学习相关
        ("坚持不懈", "连续学习3天", "🌞", consecutive_days >= 3),
        ("锲而不舍", "连续学习7天", "🔥", consecutive_days >= 7),
        ("滴水穿石", "连续学习14天", "💧", consecutive_days >= 14),
        # 等级相关
        ("入门新手", "达到入门等级", "🚪", learning_level == "入门"),
        ("初出茅庐", "达到初级等级", "🎯", learning_level == "初级"),
        ("渐入佳境", "达到中级等级", "📈", learning_level == "中级"),
        ("登堂入室", "达到高级等级", "🔝", learning_level == "高级"),
        ("炉火纯青", "达到专家等级", "💎", learning_level == "专家"),
        ("一代宗师", "达到大师等级", "👑", learning_level == "大师"),
    ]
    
    for name, desc, icon, condition in achievements_to_check:
        if condition and name not in unlocked:
            cursor.execute(
                "INSERT INTO achievements (user_id, achievement_name, description, icon) VALUES (?, ?, ?, ?)",
                (user_id, name, desc, icon)
            )
    
    conn.commit()
    conn.close()

@app.get("/api/recommend")
async def get_recommendations(current_user: dict = Depends(get_current_user)):
    """获取智能学习推荐"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    # 获取用户已掌握的知识点
    cursor.execute(
        "SELECT topic FROM learning_progress WHERE user_id = ? AND status = '已掌握'",
        (current_user["id"],)
    )
    mastered_topics = {row[0] for row in cursor.fetchall()}
    
    # 获取正在学习的知识点
    cursor.execute(
        "SELECT topic FROM learning_progress WHERE user_id = ? AND status = '学习中'",
        (current_user["id"],)
    )
    learning_topics = {row[0] for row in cursor.fetchall()}
    
    # 获取推荐的下一个知识点
    recommendations = []
    cursor.execute("SELECT topic, difficulty, description, prerequisites, estimated_time FROM knowledge_points")
    for topic, difficulty, desc, prereqs, est_time in cursor.fetchall():
        if topic in mastered_topics or topic in learning_topics:
            continue
        
        # 检查前置条件是否满足
        prereq_topics = prereqs.split(",") if prereqs else []
        prereq_topics = [p.strip() for p in prereq_topics if p.strip()]
        
        reason = ""
        if all(p in mastered_topics for p in prereq_topics):
            reason = "前置知识点已掌握，可以开始学习"
        elif prereq_topics and any(p in mastered_topics for p in prereq_topics):
            reason = "部分前置知识已掌握，建议继续学习"
        else:
            reason = "推荐从基础开始学习"
        
        recommendations.append({
            "topic": topic,
            "difficulty": difficulty,
            "description": desc,
            "reason": reason,
            "estimated_time": est_time,
            "prerequisites": prereq_topics
        })
    
    conn.close()
    
    # 按难度排序
    difficulty_order = {"初级": 1, "中级": 2, "高级": 3}
    recommendations.sort(key=lambda x: difficulty_order.get(x["difficulty"], 1))
    
    return {"recommendations": recommendations[:5]}

# =============================================================================
# 测试卷相关API
# =============================================================================
@app.get("/api/questions/types")
async def get_question_types():
    """获取所有题型"""
    return {"types": QUESTION_TYPES}

@app.get("/api/questions/bank")
async def get_question_bank(
    topic: str = Query(None, description="知识点筛选"),
    question_type: str = Query(None, description="题型筛选"),
    difficulty: str = Query(None, description="难度筛选")
):
    """获取题库中的题目"""
    questions = QUESTION_BANK
    
    if topic:
        questions = [q for q in questions if q["topic"] == topic]
    
    if question_type:
        questions = [q for q in questions if q["type"] == question_type]
    
    if difficulty:
        questions = [q for q in questions if q["difficulty"] == difficulty]
    
    return {"questions": questions}

@app.post("/api/quiz/generate")
async def generate_quiz_questions(
    request: dict,
    current_user: dict = Depends(get_current_user)
):
    """根据用户输入的知识点生成练习题"""
    topic = request.get("topic", "")
    difficulty = request.get("difficulty", "all")
    count = request.get("count", 10)
    question_types = request.get("question_types", ["single_choice", "multiple_choice", "fill_blank", "true_false", "coding"])

    if not question_types:
        question_types = ["single_choice", "multiple_choice", "fill_blank", "true_false", "coding"]
    
    if not topic:
        return {"error": "请输入知识点", "questions": []}
    
    print(f"正在生成关于'{topic}'的练习题，数量={count}，难度={difficulty}")
    
    type_names = {
        "single_choice": "单选题",
        "multiple_choice": "多选题",
        "fill_blank": "填空题",
        "true_false": "判断题",
        "coding": "编程题"
    }
    types_desc = "、".join([type_names.get(t, t) for t in question_types])

    system_prompt = f"""你是专业的Python题目生成器。核心要求：在JSON数组"questions"中放入严格恰好{count}个题目对象，不多不少。

要求：
1. 严格恰好{count}道题，一个不能多一个不能少
2. 题型只能包含：{types_desc}
3. 题目实用、与Python编程相关、难度适中
4. 每道题必须有question、正确答案和analysis解析
5. 所有选项(option)必须是实质性的文字内容，绝对不能是空字符串或仅有字母

JSON格式示例（注意这是示例，实际题目数量必须是{count}道）：
{{{{
  "questions": [
    {{{{
      "type": "single_choice",
      "question": "题目内容",
      "options": ["选项A内容", "选项B内容", "选项C内容", "选项D内容"],
      "answer": "B",
      "difficulty": "medium",
      "analysis": "解析"
    }}}},
    {{{{
      "type": "fill_blank",
      "question": "Python中用于输出到控制台的函数是____",
      "answer": "print",
      "difficulty": "easy",
      "analysis": "print()是Python内置的输出函数"
    }}}},
    {{{{
      "type": "true_false",
      "question": "Python中列表是可变的，元组是不可变的。",
      "answer": true,
      "difficulty": "easy",
      "analysis": "列表支持增删改，元组创建后不能修改"
    }}}},
    {{{{
      "type": "coding",
      "question": "编写一个函数，接收一个列表并返回其中的最大值。",
      "code_template": "def find_max(lst):\\n    # 在这里编写代码\\n    pass",
      "answer": "def find_max(lst):\\n    return max(lst)",
      "difficulty": "medium",
      "analysis": "使用内置max()函数即可"
    }}}}
  ]
}}}}

注意：fill_blank用answer字段（字符串），true_false用answer字段（true/false布尔值），单选用answer字段（字母），编程题用answer字段（完整代码）和多选用answers字段（数组）。
只返回JSON，不要其他文字。questions数组长度必须严格等于{count}。"""

    prompt = f"为'{topic}'生成{count}道Python练习题。questions数组长度严格等于{count}。每个选项必须是有实质内容的完整描述，不能是空字符串。"
    
    try:
        result = await call_deepseek_api(prompt, system_prompt)
        print(f"AI返回结果：{result[:200]}...")

        import json
        import re

        json_match = re.search(r'\{[\s\S]*"questions"[\s\S]*\}', result)
        if json_match:
            json_str = json_match.group()
            data = json.loads(json_str)
            questions = data.get("questions", [])

            print(f"AI返回的题目数量: {len(questions)}")

            if questions:
                filtered_questions = []
                for i, q in enumerate(questions, 1):
                    q["id"] = i
                    if difficulty != "all" and q.get("difficulty") != difficulty:
                        continue
                    # 确保options是有效的数组格式，且每个选项都有实际内容
                    q_type = q.get("type", "")
                    if q_type in ("single_choice", "multiple_choice"):
                        opts = q.get("options", [])
                        if isinstance(opts, str):
                            # AI可能返回了字符串格式的选项，尝试拆分
                            parts = re.split(r'[A-D][.．、)\s]+', opts)
                            opts = [p.strip() for p in parts if p.strip() and len(p.strip()) >= 1]
                            if len(opts) < 2:
                                opts = []
                        if isinstance(opts, list):
                            # 过滤掉空字符串和仅有字母的选项
                            opts = [o for o in opts if o and isinstance(o, str) and o.strip() and len(o.strip()) >= 1 and not re.match(r'^[A-D][.．、)]?\s*$', o.strip())]
                        if not isinstance(opts, list) or len(opts) < 2:
                            opts = ["选项A", "选项B", "选项C", "选项D"]
                        q["options"] = opts

                        # 验证答案字段存在且非空
                        if q_type == "single_choice":
                            ans = q.get("answer", "")
                            if not ans or not isinstance(ans, str) or not ans.strip():
                                q["answer"] = "A"  # 默认答案
                        elif q_type == "multiple_choice":
                            ans = q.get("answers", [])
                            if not ans or not isinstance(ans, list) or len(ans) == 0:
                                q["answers"] = ["A"]  # 默认答案

                    # 验证所有题型都有question字段
                    if not q.get("question") or not q["question"].strip():
                        continue  # 跳过没有问题的题目
                    filtered_questions.append(q)

                final_questions = filtered_questions[:count]
                print(f"筛选后的题目数量: {len(final_questions)}")

                # 如果题目数量严重不足，重试一次
                if len(final_questions) < count and len(final_questions) < 3:
                    print(f"题目数量不足({len(final_questions)}/{count})，重试...")
                    retry_prompt = f"再试一次：为'{topic}'生成{count}道Python练习题。这次请确保questions数组严格包含{count}个题目对象，一个不能少！"
                    retry_result = await call_deepseek_api(retry_prompt, system_prompt)
                    retry_match = re.search(r'\{[\s\S]*"questions"[\s\S]*\}', retry_result)
                    if retry_match:
                        retry_data = json.loads(retry_match.group())
                        retry_questions = retry_data.get("questions", [])
                        retry_filtered = []
                        for i, q in enumerate(retry_questions, 1):
                            q["id"] = i
                            if difficulty != "all" and q.get("difficulty") != difficulty:
                                continue
                            if not q.get("question") or not q["question"].strip():
                                continue
                            q_type = q.get("type", "")
                            if q_type in ("single_choice", "multiple_choice"):
                                opts = q.get("options", [])
                                if isinstance(opts, list):
                                    opts = [o for o in opts if o and isinstance(o, str) and o.strip() and len(o.strip()) >= 1 and not re.match(r'^[A-D][.．、)]?\s*$', o.strip())]
                                if not isinstance(opts, list) or len(opts) < 2:
                                    opts = ["选项A", "选项B", "选项C", "选项D"]
                                q["options"] = opts
                            retry_filtered.append(q)
                        if len(retry_filtered) > len(final_questions):
                            final_questions = retry_filtered[:count]
                        print(f"重试后的题目数量: {len(final_questions)}")

                # 自动保存到历史记录
                try:
                    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
                    cursor = conn.cursor()
                    cursor.execute(
                        "INSERT INTO question_history (user_id, topic, questions_data, question_types, difficulty, count) VALUES (?, ?, ?, ?, ?, ?)",
                        (current_user["id"], topic, json.dumps(final_questions), json.dumps(question_types), difficulty, len(final_questions))
                    )
                    conn.commit()
                    conn.close()
                except:
                    pass

                return {"questions": final_questions, "topic": topic}
        
        return {"error": "无法生成题目，请稍后重试", "questions": []}
    except Exception as e:
        print(f"生成题目出错：{str(e)}")
        return {"error": f"生成失败：{str(e)}", "questions": []}

@app.get("/api/knowledge/detail/{topic}")
async def get_knowledge_detail(
    topic: str,
    current_user: dict = Depends(get_current_user)
):
    """获取知识点详细信息"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    cursor.execute(
        "SELECT category, difficulty, description, prerequisites, estimated_time FROM knowledge_points WHERE topic = ?",
        (topic,)
    )
    result = cursor.fetchone()
    conn.close()
    
    if result:
        prereqs = result[3].split(",") if result[3] else []
        prereqs = [p.strip() for p in prereqs if p.strip()]
        
        return {
            "topic": topic,
            "category": result[0],
            "difficulty": result[1],
            "description": result[2],
            "prerequisites": prereqs,
            "estimated_time": result[4],
            "learning_tips": generate_learning_tips(topic, result[1])
        }
    
    return {"error": "知识点未找到"}

def generate_learning_tips(topic: str, difficulty: str) -> str:
    """生成学习提示"""
    tips = {
        "变量与数据类型": {
            "初级": "1. 理解Python中的基本数据类型：int, float, str, bool\n2. 学会使用type()函数查看变量类型\n3. 掌握类型转换方法：int(), float(), str()\n4. 注意变量命名规范（字母、数字、下划线，不能以数字开头）",
            "中级": "1. 深入理解可变与不可变对象\n2. 学习None的使用场景\n3. 掌握is和==的区别\n4. 了解Python的内存管理"
        },
        "运算符": {
            "初级": "1. 掌握算术运算符：+ - * / // % **\n2. 掌握比较运算符：== != > < >= <=\n3. 掌握逻辑运算符：and or not\n4. 注意运算符优先级",
            "中级": "1. 学习位运算符的使用\n2. 理解短路求值机制\n3. 掌握赋值运算符的简写形式"
        },
        "条件语句": {
            "初级": "1. 掌握if-elif-else结构\n2. 注意缩进的重要性\n3. 学习使用比较表达式\n4. 可以嵌套条件语句",
            "中级": "1. 掌握三元表达式\n2. 学习使用match-case（Python 3.10+）\n3. 理解布尔表达式的求值"
        },
        "for循环": {
            "初级": "1. 掌握for循环的基本语法\n2. 学会使用range()函数\n3. 学习遍历列表、字符串\n4. 理解循环变量的作用域",
            "中级": "1. 掌握enumerate()函数\n2. 学习zip()函数的使用\n3. 理解列表推导式\n4. 掌握break和continue语句"
        },
        "while循环": {
            "初级": "1. 掌握while循环的基本语法\n2. 确保循环有终止条件\n3. 学习计数器变量的使用\n4. 可以使用break跳出循环",
            "中级": "1. 掌握无限循环的处理\n2. 学习使用else子句\n3. 理解循环效率问题"
        },
        "列表": {
            "初级": "1. 学会创建列表\n2. 掌握索引和切片操作\n3. 学习常用方法：append(), insert(), remove(), pop()\n4. 理解列表的可变性",
            "中级": "1. 掌握列表推导式\n2. 学习排序和反转\n3. 理解浅拷贝和深拷贝\n4. 掌握列表的高级操作"
        },
        "字典": {
            "初级": "1. 学会创建字典\n2. 掌握键值对的访问\n3. 学习常用方法：keys(), values(), items()\n4. 理解字典的无序性（Python 3.7+保持插入顺序）",
            "中级": "1. 掌握字典推导式\n2. 学习defaultdict和OrderedDict\n3. 理解字典的内存效率"
        },
        "函数定义与调用": {
            "初级": "1. 学会使用def定义函数\n2. 掌握函数调用\n3. 学习return语句\n4. 理解函数的参数传递",
            "中级": "1. 掌握默认参数\n2. 学习可变参数*args和**kwargs\n3. 理解作用域和闭包\n4. 学习lambda函数"
        },
        "类与对象": {
            "初级": "1. 学会定义类\n2. 掌握__init__方法\n3. 学习创建对象实例\n4. 理解self的作用",
            "中级": "1. 掌握继承机制\n2. 学习方法重写\n3. 理解多态性\n4. 学习类属性和实例属性"
        }
    }
    
    if topic in tips and difficulty in tips[topic]:
        return tips[topic][difficulty]
    
    # 默认学习提示
    return f"""学习{topic}的建议：
1. 理解基本概念和语法
2. 编写简单的示例程序
3. 完成相关练习题
4. 尝试将知识应用到实际项目中
5. 查阅官方文档和教程"""

# =============================================================================
# 视频课程API
# =============================================================================

# 视频课程数据
video_courses = [
    {
        "id": 1,
        "title": "Python入门教程：从零开始学Python",
        "category": "基础语法",
        "duration": "2小时30分",
        "views": "125,000+",
        "level": "初级",
        "description": "从零开始学习Python编程，适合完全没有编程基础的初学者",
        "thumbnail": "https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=Python%20programming%20tutorial%20thumbnail%20with%20code%20and%20computer%20screen&image_size=landscape_16_9"
    },
    {
        "id": 2,
        "title": "Python变量与数据类型详解",
        "category": "基础语法",
        "duration": "45分钟",
        "views": "89,000+",
        "level": "初级",
        "description": "深入理解Python中的变量定义和常见数据类型",
        "thumbnail": "https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=Python%20variables%20and%20data%20types%20concept%20visualization&image_size=landscape_16_9"
    },
    {
        "id": 3,
        "title": "Python条件语句与循环控制",
        "category": "基础语法",
        "duration": "1小时15分",
        "views": "76,000+",
        "level": "初级",
        "description": "掌握if-elif-else条件判断和for/while循环",
        "thumbnail": "https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=Python%20conditionals%20and%20loops%20flowchart&image_size=landscape_16_9"
    },
    {
        "id": 4,
        "title": "Python列表与字典实战",
        "category": "数据结构",
        "duration": "1小时30分",
        "views": "112,000+",
        "level": "中级",
        "description": "掌握Python中最常用的数据结构：列表、元组、字典和集合",
        "thumbnail": "https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=Python%20data%20structures%20list%20dictionary%20visualization&image_size=landscape_16_9"
    },
    {
        "id": 5,
        "title": "Python函数编程精讲",
        "category": "函数",
        "duration": "2小时",
        "views": "95,000+",
        "level": "中级",
        "description": "深入学习函数定义、参数传递、返回值和lambda函数",
        "thumbnail": "https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=Python%20functions%20programming%20concept&image_size=landscape_16_9"
    },
    {
        "id": 6,
        "title": "Python面向对象编程入门",
        "category": "面向对象",
        "duration": "2小时15分",
        "views": "88,000+",
        "level": "中级",
        "description": "学习类与对象的概念，掌握面向对象编程思想",
        "thumbnail": "https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=Python%20object%20oriented%20programming%20class%20diagram&image_size=landscape_16_9"
    },
    {
        "id": 7,
        "title": "Python文件操作与异常处理",
        "category": "文件操作",
        "duration": "1小时",
        "views": "67,000+",
        "level": "中级",
        "description": "掌握文件读写操作和异常处理机制",
        "thumbnail": "https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=Python%20file%20handling%20and%20error%20handling&image_size=landscape_16_9"
    },
    {
        "id": 8,
        "title": "Python模块与包管理",
        "category": "模块与包",
        "duration": "1小时20分",
        "views": "54,000+",
        "level": "中级",
        "description": "学习如何创建和使用模块，管理Python包",
        "thumbnail": "https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=Python%20modules%20and%20packages%20organization&image_size=landscape_16_9"
    },
    {
        "id": 9,
        "title": "Python标准库深度解析",
        "category": "标准库",
        "duration": "3小时",
        "views": "134,000+",
        "level": "高级",
        "description": "深入学习Python标准库的常用模块",
        "thumbnail": "https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=Python%20standard%20library%20modules%20reference&image_size=landscape_16_9"
    },
    {
        "id": 10,
        "title": "Python实战项目：爬虫入门",
        "category": "实战项目",
        "duration": "2小时45分",
        "views": "156,000+",
        "level": "高级",
        "description": "从零开始学习网络爬虫开发，实战演练",
        "thumbnail": "https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=Python%20web%20scraping%20project%20spider&image_size=landscape_16_9"
    },
    {
        "id": 11,
        "title": "Python数据分析入门",
        "category": "数据分析",
        "duration": "3小时",
        "views": "178,000+",
        "level": "高级",
        "description": "使用Python进行数据分析，掌握pandas和numpy",
        "thumbnail": "https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=Python%20data%20analysis%20charts%20and%20graphs&image_size=landscape_16_9"
    },
    {
        "id": 12,
        "title": "Python装饰器与生成器",
        "category": "高级特性",
        "duration": "1小时30分",
        "views": "72,000+",
        "level": "高级",
        "description": "深入理解Python的高级特性：装饰器和生成器",
        "thumbnail": "https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=Python%20decorators%20and%20generators%20advanced%20concept&image_size=landscape_16_9"
    }
]

@app.get("/api/videos")
async def get_video_courses(
    category: str = Query(None, description="视频分类"),
    level: str = Query(None, description="难度级别"),
    current_user: dict = Depends(get_current_user)
):
    """获取视频课程列表"""
    filtered_courses = video_courses
    
    if category:
        filtered_courses = [c for c in filtered_courses if c["category"] == category]
    
    if level:
        filtered_courses = [c for c in filtered_courses if c["level"] == level]
    
    return {"courses": filtered_courses}

@app.get("/api/videos/categories")
async def get_video_categories():
    """获取视频分类列表"""
    categories = sorted(set(c["category"] for c in video_courses))
    return {"categories": categories}

@app.get("/api/statistics")
async def get_learning_statistics(current_user: dict = Depends(get_current_user)):
    """获取学习统计数据"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    
    # 学习记录统计
    cursor.execute("SELECT COUNT(*) FROM learning_records WHERE user_id = ?", (current_user["id"],))
    learning_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM code_submissions WHERE user_id = ?", (current_user["id"],))
    code_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM code_submissions WHERE user_id = ? AND is_correct = 1", (current_user["id"],))
    correct_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM learning_progress WHERE user_id = ? AND status = '已掌握'", (current_user["id"],))
    mastered_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM learning_notes WHERE user_id = ?", (current_user["id"],))
    notes_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM achievements WHERE user_id = ?", (current_user["id"],))
    achievements_count = cursor.fetchone()[0]
    
    # 最近学习时间
    cursor.execute("SELECT MAX(created_at) FROM learning_records WHERE user_id = ?", (current_user["id"],))
    last_learning = cursor.fetchone()[0]
    
    cursor.execute("SELECT MAX(last_studied) FROM learning_progress WHERE user_id = ?", (current_user["id"],))
    last_progress = cursor.fetchone()[0]
    
    conn.close()
    
    return {
        "learning_records": learning_count,
        "code_submissions": code_count,
        "correct_submissions": correct_count,
        "mastered_topics": mastered_count,
        "notes_count": notes_count,
        "achievements_count": achievements_count,
        "last_learning_date": last_learning or "从未学习",
        "last_progress_date": last_progress or "从未更新进度"
    }

@app.get("/api/questions/history")
async def get_question_history(
    page: int = Query(1, description="页码"),
    page_size: int = Query(10, description="每页数量"),
    current_user: dict = Depends(get_current_user)
):
    """获取用户生成的题目历史记录"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    offset = (page - 1) * page_size
    cursor.execute(
        "SELECT id, topic, question_types, difficulty, count, created_at FROM question_history WHERE user_id = ? ORDER BY created_at DESC LIMIT ? OFFSET ?",
        (current_user["id"], page_size, offset)
    )
    rows = cursor.fetchall()
    cursor.execute("SELECT COUNT(*) FROM question_history WHERE user_id = ?", (current_user["id"],))
    total = cursor.fetchone()[0]
    conn.close()

    history = []
    for row in rows:
        history.append({
            "id": row[0],
            "topic": row[1],
            "question_types": json.loads(row[2]) if row[2] else [],
            "difficulty": row[3],
            "count": row[4],
            "created_at": row[5]
        })
    return {"history": history, "total": total, "page": page, "page_size": page_size}

@app.get("/api/questions/history/{history_id}")
async def get_question_history_detail(
    history_id: int,
    current_user: dict = Depends(get_current_user)
):
    """获取单条历史记录的完整题目数据"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, topic, questions_data, question_types, difficulty, count, created_at FROM question_history WHERE id = ? AND user_id = ?",
        (history_id, current_user["id"])
    )
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="历史记录不存在")
    return {
        "id": row[0],
        "topic": row[1],
        "questions": json.loads(row[2]),
        "question_types": json.loads(row[3]) if row[3] else [],
        "difficulty": row[4],
        "count": row[5],
        "created_at": row[6]
    }

@app.delete("/api/questions/history/{history_id}")
async def delete_question_history(
    history_id: int,
    current_user: dict = Depends(get_current_user)
):
    """删除历史记录"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    cursor.execute("DELETE FROM question_history WHERE id = ? AND user_id = ?", (history_id, current_user["id"]))
    conn.commit()
    conn.close()
    return {"message": "已删除"}

@app.post("/api/questions/history")
async def save_question_history(
    request: dict,
    current_user: dict = Depends(get_current_user)
):
    """保存生成的题目到历史记录"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO question_history (user_id, topic, questions_data, question_types, difficulty, count) VALUES (?, ?, ?, ?, ?, ?)",
        (
            current_user["id"],
            request.get("topic", ""),
            json.dumps(request.get("questions", [])),
            json.dumps(request.get("question_types", [])),
            request.get("difficulty", "all"),
            request.get("count", 10)
        )
    )
    conn.commit()
    history_id = cursor.lastrowid
    conn.close()
    return {"id": history_id, "message": "已保存"}

@app.get("/api/wrong-answers")
async def get_wrong_answers(
    topic: str = Query(None, description="按知识点筛选"),
    reviewed: str = Query(None, description="是否已复习 true/false"),
    current_user: dict = Depends(get_current_user)
):
    """获取错题本"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()

    query = "SELECT id, topic, question, options, correct_answer, user_answer, analysis, question_type, is_reviewed, created_at FROM wrong_answers WHERE user_id = ?"
    params = [current_user["id"]]

    if topic:
        query += " AND topic = ?"
        params.append(topic)
    if reviewed is not None:
        query += " AND is_reviewed = ?"
        params.append(reviewed.lower() == "true")

    query += " ORDER BY created_at DESC"
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    wrong_list = []
    for row in rows:
        wrong_list.append({
            "id": row[0],
            "topic": row[1],
            "question": row[2],
            "options": json.loads(row[3]) if row[3] else None,
            "correct_answer": row[4],
            "user_answer": row[5],
            "analysis": row[6],
            "question_type": row[7],
            "is_reviewed": bool(row[8]),
            "created_at": row[9]
        })
    return {"wrong_answers": wrong_list}

@app.post("/api/wrong-answers/add")
async def add_wrong_answers(
    request: dict,
    current_user: dict = Depends(get_current_user)
):
    """批量添加错题"""
    wrong_list = request.get("wrong_answers", [])
    topic_stats = request.get("topic_stats")
    if not wrong_list and not topic_stats:
        return {"message": "没有需要添加的错题"}

    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    added = 0
    topics_set = set()
    for wa in wrong_list:
        cursor.execute(
            "INSERT INTO wrong_answers (user_id, topic, question, options, correct_answer, user_answer, analysis, question_type) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                current_user["id"],
                wa.get("topic", ""),
                wa.get("question", ""),
                json.dumps(wa.get("options")) if wa.get("options") else None,
                str(wa.get("correct_answer", "")),
                str(wa.get("user_answer", "")),
                wa.get("analysis", ""),
                wa.get("question_type", "single_choice")
            )
        )
        topic = wa.get("topic", "")
        if topic:
            topics_set.add(topic)
        added += 1

    # 根据当次答题正确率直接更新知识点掌握度
    if topic_stats and topic_stats.get("total", 0) > 0:
        topic = topic_stats["topic"]
        correct = topic_stats["correct"]
        total = topic_stats["total"]
        accuracy = round((correct / total) * 100)
        if accuracy >= 80:
            new_status = '已掌握'
        elif accuracy >= 30:
            new_status = '学习中'
        else:
            new_status = '未学习'
        # 先确保记录存在（用户可能未访问过个人中心，learning_progress无记录）
        cursor.execute("SELECT id FROM learning_progress WHERE user_id = ? AND topic = ?",
                       (current_user["id"], topic))
        if cursor.fetchone():
            cursor.execute(
                "UPDATE learning_progress SET status = ?, progress = ?, last_studied = CURRENT_TIMESTAMP WHERE user_id = ? AND topic = ?",
                (new_status, accuracy, current_user["id"], topic)
            )
        else:
            cursor.execute(
                "INSERT INTO learning_progress (user_id, topic, status, progress, last_studied) VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)",
                (current_user["id"], topic, new_status, accuracy)
            )

    # 进度达到100的自动晋级为"已掌握"
    cursor.execute(
        "UPDATE learning_progress SET status = '已掌握' WHERE user_id = ? AND progress >= 100 AND status = '学习中'",
        (current_user["id"],)
    )

    # 更新用户做题统计
    total_questions = len(wrong_list)
    if topic_stats and topic_stats.get("total", 0) > 0:
        total_questions = topic_stats["total"]
    cursor.execute(
        "UPDATE users SET completed_exercises = completed_exercises + ?, total_practice_time = total_practice_time + 5 WHERE id = ?",
        (total_questions, current_user["id"])
    )

    conn.commit()
    conn.close()
    return {"message": f"已添加{added}道错题", "count": added}

@app.put("/api/wrong-answers/review/{wrong_id}")
async def mark_wrong_reviewed(
    wrong_id: int,
    current_user: dict = Depends(get_current_user)
):
    """标记错题已复习"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE wrong_answers SET is_reviewed = TRUE WHERE id = ? AND user_id = ?",
        (wrong_id, current_user["id"])
    )
    conn.commit()
    conn.close()
    return {"message": "已标记为已复习"}

@app.delete("/api/wrong-answers/{wrong_id}")
async def delete_wrong_answer(
    wrong_id: int,
    current_user: dict = Depends(get_current_user)
):
    """删除错题本中的单条记录"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM wrong_answers WHERE id = ? AND user_id = ?",
        (wrong_id, current_user["id"])
    )
    deleted = cursor.rowcount
    conn.commit()
    conn.close()
    if deleted == 0:
        raise HTTPException(status_code=404, detail="错题记录不存在")
    return {"message": "已删除"}

@app.post("/api/learning/suggestions")
async def get_learning_suggestions(
    request: dict,
    current_user: dict = Depends(get_current_user)
):
    """基于错题生成个性化学习建议"""
    wrong_answers_data = request.get("wrong_answers", [])
    topic = request.get("topic", "")

    if not wrong_answers_data:
        return {"suggestions": "没有错题，太棒了！继续保持！", "plan": []}

    # 构建错误摘要
    wrong_summary = []
    for wa in wrong_answers_data:
        wrong_summary.append({
            "question": wa.get("question", ""),
            "user_answer": str(wa.get("user_answer", "")),
            "correct_answer": str(wa.get("correct_answer", "")),
            "type": wa.get("question_type", ""),
            "analysis": wa.get("analysis", "")
        })

    system_prompt = """你是一个专业的Python学习辅导老师。用户刚做完练习题，有一些题目做错了。请分析这些错题，给出：
1. 一个简短的学习建议总结（100字以内，指出主要薄弱点和改进方向）
2. 一个学习计划（3-5条具体的行动建议，每条30字以内）

返回严格JSON格式：
{
  "summary": "学习建议总结",
  "plan": ["具体建议1", "具体建议2", "具体建议3"]
}
只返回JSON。"""

    prompt = f"""用户在练习"{topic}"时做错了{len(wrong_summary)}道题，以下是错题详情：

{json.dumps(wrong_summary, ensure_ascii=False, indent=2)}

请分析这些错题，给出针对性的学习建议和改进计划。"""

    try:
        result = await call_deepseek_api(prompt, system_prompt, temperature=0.5)
        json_match = re.search(r'\{[\s\S]*\}', result)
        if json_match:
            data = json.loads(json_match.group())
            return {
                "suggestions": data.get("summary", "请继续努力练习！"),
                "plan": data.get("plan", [])
            }
        return {"suggestions": "分析错题后，建议你重点复习相关知识点。", "plan": ["回顾基础概念", "多做针对练习", "查看答案解析"]}
    except Exception as e:
        print(f"生成学习建议出错：{e}")
        return {"suggestions": "暂时无法生成建议，请查看每道题的解析来学习。", "plan": ["查看错题解析", "重新练习相关题目"]}

@app.get("/api/user/answers")
async def get_user_answers(
    topic: str = Query(..., description="知识点"),
    current_user: dict = Depends(get_current_user)
):
    """获取自动保存的做题答案"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    cursor.execute(
        "SELECT question_index, answer, is_correct, question_data FROM user_answers WHERE user_id = ? AND topic = ? ORDER BY question_index",
        (current_user["id"], topic)
    )
    rows = cursor.fetchall()
    conn.close()
    answers = {}
    for row in rows:
        answers[str(row[0])] = {
            "answer": row[1],
            "is_correct": row[2],
            "question_data": json.loads(row[3]) if row[3] else None
        }
    return {"answers": answers, "topic": topic}

@app.post("/api/user/answers")
async def save_user_answers(
    request: dict,
    current_user: dict = Depends(get_current_user)
):
    """保存/更新做题答案（自动保存）"""
    topic = request.get("topic", "")
    answers = request.get("answers", {})

    if not topic:
        return {"error": "请指定知识点"}

    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    saved = 0
    for idx, ans_data in answers.items():
        cursor.execute(
            """INSERT INTO user_answers (user_id, topic, question_index, answer, is_correct, question_data, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(user_id, topic, question_index) DO UPDATE SET
               answer = excluded.answer,
               is_correct = excluded.is_correct,
               question_data = excluded.question_data,
               updated_at = CURRENT_TIMESTAMP""",
            (
                current_user["id"],
                topic,
                int(idx),
                str(ans_data.get("answer", "")) if ans_data.get("answer") is not None else "",
                bool(ans_data.get("is_correct", False)),
                json.dumps(ans_data.get("question_data")) if ans_data.get("question_data") else None
            )
        )
        saved += 1
    conn.commit()
    conn.close()
    return {"message": f"已保存{saved}条答案", "count": saved}

@app.get("/api/learning-time")
async def get_learning_time(
    days: int = Query(7, description="查询最近天数"),
    current_user: dict = Depends(get_current_user)
):
    """获取每日学习时间记录"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    cursor.execute(
        "SELECT date, duration_minutes, note FROM daily_learning_time WHERE user_id = ? AND date >= ? ORDER BY date ASC",
        (current_user["id"], start_date)
    )
    rows = cursor.fetchall()
    conn.close()

    records = []
    total_minutes = 0
    for row in rows:
        records.append({"date": row[0], "duration_minutes": row[1], "note": row[2]})
        total_minutes += row[1]
    return {"records": records, "total_minutes": total_minutes, "days": days}

@app.post("/api/learning-time")
async def add_learning_time(
    request: dict,
    current_user: dict = Depends(get_current_user)
):
    """添加/更新每日学习时间"""
    date = request.get("date", datetime.now().strftime("%Y-%m-%d"))
    duration = request.get("duration_minutes", 0)
    note = request.get("note", "")

    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO daily_learning_time (user_id, date, duration_minutes, note)
           VALUES (?, ?, ?, ?)
           ON CONFLICT(user_id, date) DO UPDATE SET
           duration_minutes = duration_minutes + excluded.duration_minutes,
           note = CASE WHEN excluded.note != '' THEN excluded.note ELSE daily_learning_time.note END""",
        (current_user["id"], date, duration, note)
    )
    conn.commit()
    conn.close()
    return {"message": "学习时间已记录"}

@app.get("/api/profile/full")
async def get_full_profile(current_user: dict = Depends(get_current_user)):
    """获取完整个人画像数据"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()

    # 用户基本信息
    cursor.execute("SELECT username, email, learning_level, total_practice_time, completed_exercises, created_at FROM users WHERE id = ?", (current_user["id"],))
    user_row = cursor.fetchone()

    # 初始化学习进度记录（如果不存在）
    cursor.execute("SELECT COUNT(*) FROM learning_progress WHERE user_id = ?", (current_user["id"],))
    if cursor.fetchone()[0] == 0:
        cursor.execute("SELECT topic FROM knowledge_points")
        topics = [row[0] for row in cursor.fetchall()]
        for topic in topics:
            cursor.execute(
                "INSERT INTO learning_progress (user_id, topic, status, progress) VALUES (?, ?, '未学习', 0)",
                (current_user["id"], topic)
            )
        conn.commit()

    # 掌握的知识点数
    cursor.execute("SELECT COUNT(*) FROM learning_progress WHERE user_id = ? AND status = '已掌握'", (current_user["id"],))
    mastered_topics = cursor.fetchone()[0]

    # 学习中知识点数
    cursor.execute("SELECT COUNT(*) FROM learning_progress WHERE user_id = ? AND status = '学习中'", (current_user["id"],))
    learning_topics = cursor.fetchone()[0]

    # 做题正确率（从wrong_answers推算）
    cursor.execute("SELECT COUNT(*) FROM wrong_answers WHERE user_id = ?", (current_user["id"],))
    wrong_count = cursor.fetchone()[0]
    total_attempted = (user_row[4] or 0) + wrong_count if user_row[4] else wrong_count
    accuracy = max(0, int((1 - wrong_count / max(1, total_attempted)) * 100)) if total_attempted > 0 else 0

    # 错题数（未复习）
    cursor.execute("SELECT COUNT(*) FROM wrong_answers WHERE user_id = ? AND is_reviewed = FALSE", (current_user["id"],))
    unreviewed_wrong = cursor.fetchone()[0]

    # 近7天学习时间
    start_date = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
    cursor.execute("SELECT COALESCE(SUM(duration_minutes), 0) FROM daily_learning_time WHERE user_id = ? AND date >= ?", (current_user["id"], start_date))
    weekly_time = cursor.fetchone()[0]

    # 每日学习时间（近7天）
    cursor.execute("SELECT date, duration_minutes, note FROM daily_learning_time WHERE user_id = ? AND date >= ? ORDER BY date ASC", (current_user["id"], start_date))
    daily_records = [{"date": r[0], "duration_minutes": r[1], "note": r[2]} for r in cursor.fetchall()]

    # 学习进度列表
    cursor.execute("SELECT topic, status, progress FROM learning_progress WHERE user_id = ? ORDER BY progress DESC", (current_user["id"],))
    progress_list = [{"topic": r[0], "status": r[1], "progress": r[2]} for r in cursor.fetchall()]

    # 各分类掌握情况
    cursor.execute("""
        SELECT kp.category, COUNT(*) as total,
               COALESCE(SUM(CASE WHEN lp.status = '已掌握' THEN 1 ELSE 0 END), 0) as mastered,
               COALESCE(AVG(lp.progress), 0) as avg_progress
        FROM knowledge_points kp
        LEFT JOIN learning_progress lp ON kp.topic = lp.topic AND lp.user_id = ?
        GROUP BY kp.category
    """, (current_user["id"],))
    category_stats = [{"category": r[0], "total": r[1], "mastered": r[2], "avg_progress": round(r[3])} for r in cursor.fetchall()]

    conn.close()

    return {
        "user": {
            "username": user_row[0] if user_row else "",
            "email": user_row[1] if user_row else "",
            "learning_level": user_row[2] if user_row else "初学者",
            "total_practice_time": user_row[3] if user_row else 0,
            "completed_exercises": user_row[4] if user_row else 0,
            "created_at": user_row[5] if user_row else "",
        },
        "stats": {
            "mastered_topics": mastered_topics,
            "learning_topics": learning_topics,
            "accuracy": accuracy,
            "wrong_count": wrong_count,
            "unreviewed_wrong": unreviewed_wrong,
            "weekly_time": weekly_time,
            "total_attempted": total_attempted
        },
        "daily_records": daily_records,
        "progress_list": progress_list,
        "category_stats": category_stats
    }

@app.get("/api/learning/suggestions")
async def get_learning_suggestions(current_user: dict = Depends(get_current_user)):
    """根据用户数据生成全面丰富的学习建议"""
    conn = sqlite3.connect(os.path.join(BASE_DIR, "users.db"))
    cursor = conn.cursor()

    # 薄弱知识点（错题最多的topic）
    cursor.execute(
        "SELECT topic, COUNT(*) as cnt FROM wrong_answers WHERE user_id = ? AND is_reviewed = FALSE GROUP BY topic ORDER BY cnt DESC LIMIT 5",
        (current_user["id"],)
    )
    weak_topics = [{"topic": r[0], "wrong_count": r[1]} for r in cursor.fetchall()]

    # 未开始的知识点
    cursor.execute("""
        SELECT kp.topic, kp.category, kp.difficulty, kp.estimated_time
        FROM knowledge_points kp
        WHERE kp.topic NOT IN (
            SELECT topic FROM learning_progress WHERE user_id = ?
        )
        ORDER BY kp.difficulty ASC, kp.estimated_time ASC
        LIMIT 5
    """, (current_user["id"],))
    new_topics = [{"topic": r[0], "category": r[1], "difficulty": r[2], "estimated_time": r[3]} for r in cursor.fetchall()]

    # 掌握最好的知识点
    cursor.execute(
        "SELECT topic, progress FROM learning_progress WHERE user_id = ? AND status = '已掌握' ORDER BY progress DESC LIMIT 5",
        (current_user["id"],)
    )
    strong_topics = [{"topic": r[0], "progress": r[1]} for r in cursor.fetchall()]

    # 学习进度概览
    cursor.execute("SELECT COUNT(*) FROM learning_progress WHERE user_id = ? AND status = '已掌握'", (current_user["id"],))
    mastered_count = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM learning_progress WHERE user_id = ? AND status = '学习中'", (current_user["id"],))
    learning_count = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM knowledge_points", ())
    total_kp = cursor.fetchone()[0]

    # 学习中但进度较低的知识点（卡住的内容）
    cursor.execute(
        "SELECT topic, progress FROM learning_progress WHERE user_id = ? AND status = '学习中' AND progress < 40 ORDER BY progress ASC LIMIT 5",
        (current_user["id"],)
    )
    stuck_topics = [{"topic": r[0], "progress": r[1]} for r in cursor.fetchall()]

    # 获取用户等级信息
    cursor.execute("SELECT learning_level, total_practice_time, completed_exercises, created_at FROM users WHERE id = ?", (current_user["id"],))
    user_row = cursor.fetchone()
    user_level = user_row[0] if user_row else "初学者"
    total_practice = user_row[1] if user_row else 0
    completed_ex = user_row[2] if user_row else 0

    # 近7天每日学习时间
    start_date = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
    cursor.execute("SELECT date, duration_minutes FROM daily_learning_time WHERE user_id = ? AND date >= ? ORDER BY date ASC", (current_user["id"], start_date))
    daily_times = {r[0]: r[1] for r in cursor.fetchall()}
    week_total = sum(daily_times.values())

    # 各分类学习进度
    cursor.execute("""
        SELECT kp.category, COUNT(*) as total,
               COALESCE(SUM(CASE WHEN lp.status = '已掌握' THEN 1 ELSE 0 END), 0) as mastered,
               COALESCE(SUM(CASE WHEN lp.status = '学习中' THEN 1 ELSE 0 END), 0) as learning,
               ROUND(COALESCE(AVG(CASE WHEN lp.status != '未学习' THEN lp.progress END), 0)) as avg_progress
        FROM knowledge_points kp
        LEFT JOIN learning_progress lp ON kp.topic = lp.topic AND lp.user_id = ?
        GROUP BY kp.category
    """, (current_user["id"],))
    category_progress = [{"category": r[0], "total": r[1], "mastered": r[2], "learning": r[3], "avg_progress": r[4]} for r in cursor.fetchall()]

    # 连续学习天数
    cursor.execute("SELECT DISTINCT date FROM daily_learning_time WHERE user_id = ? ORDER BY date DESC LIMIT 30", (current_user["id"],))
    all_dates = [r[0] for r in cursor.fetchall()]
    streak = 0
    if all_dates:
        today = datetime.now().strftime("%Y-%m-%d")
        check = datetime.now()
        for i in range(30):
            d = check.strftime("%Y-%m-%d")
            if d in all_dates:
                streak += 1
                check = check - timedelta(days=1)
            else:
                if i == 0 and d != today:
                    continue
                break

    # 总错题数
    cursor.execute("SELECT COUNT(*) FROM wrong_answers WHERE user_id = ?", (current_user["id"],))
    total_wrong = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM wrong_answers WHERE user_id = ? AND is_reviewed = TRUE", (current_user["id"],))
    reviewed_wrong = cursor.fetchone()[0]

    # 笔记数量
    cursor.execute("SELECT COUNT(*) FROM learning_notes WHERE user_id = ?", (current_user["id"],))
    notes_count = cursor.fetchone()[0]

    conn.close()

    # 等级配置
    level_order = ["初学者", "入门", "初级", "中级", "高级", "专家", "大师"]
    level_cfg = {
        "初学者": {"daily_goal": 20, "weekly_ex": 15, "focus": "打好基础，掌握核心语法"},
        "入门": {"daily_goal": 30, "weekly_ex": 20, "focus": "巩固基础，扩展数据结构知识"},
        "初级": {"daily_goal": 40, "weekly_ex": 30, "focus": "深入学习函数与模块化编程"},
        "中级": {"daily_goal": 50, "weekly_ex": 40, "focus": "掌握面向对象，提升代码设计能力"},
        "高级": {"daily_goal": 60, "weekly_ex": 50, "focus": "攻克高级特性，培养架构思维"},
        "专家": {"daily_goal": 90, "weekly_ex": 70, "focus": "精通进阶主题，参与开源项目"},
        "大师": {"daily_goal": 120, "weekly_ex": 100, "focus": "持续精进，教导他人"}
    }
    cfg = level_cfg.get(user_level, level_cfg["初学者"])
    current_level_idx = level_order.index(user_level) if user_level in level_order else 0
    next_level = level_order[current_level_idx + 1] if current_level_idx + 1 < len(level_order) else None

    suggestions = []

    # 1. 每日学习计划
    daily_plan = {
        "type": "daily_plan",
        "title": "今日学习计划",
        "icon": "📋",
        "priority": 1,
        "items": []
    }
    # 根据弱项推荐今日任务
    if weak_topics:
        wt = weak_topics[0]
        daily_plan["items"].append(f"复习「{wt['topic']}」错题（{wt['wrong_count']}道待复习），重点理解错误原因")
    if stuck_topics:
        st = stuck_topics[0]
        daily_plan["items"].append(f"攻克「{st['topic']}」难点，当前进度{st['progress']}%，建议查阅资料或向AI助手提问")
    if new_topics:
        nt = new_topics[0]
        daily_plan["items"].append(f"学习新知识「{nt['topic']}」（约{nt['estimated_time']}分钟），做好笔记")
    daily_plan["items"].append(f"完成{cfg['weekly_ex'] // 7}道练习题，巩固今日所学")
    if not daily_plan["items"]:
        daily_plan["items"].append("从「变量与数据类型」开始你的Python学习之旅")
        daily_plan["items"].append("完成3道入门练习题，建立学习信心")
    suggestions.append(daily_plan)

    # 2. 薄弱环节分析与提升方案
    if weak_topics:
        weak_detail = {
            "type": "improve",
            "title": "薄弱环节提升",
            "icon": "🎯",
            "priority": 2,
            "content": f"你有{len(weak_topics)}个薄弱知识点，共{sum(w['wrong_count'] for w in weak_topics)}道错题待复习。",
            "topics": weak_topics[:5],
            "action_plan": [
                "每天复习3-5道错题，确保理解每道题的考点",
                "使用错题本功能标记已掌握的题目",
                "针对薄弱知识点，向AI助手提问获取详细讲解",
                "完成该知识点的专项练习题，目标正确率80%以上"
            ]
        }
        suggestions.append(weak_detail)

    # 3. 学习进度与等级提升
    progress_detail = {
        "type": "progress",
        "title": "学习进度分析",
        "icon": "📊",
        "priority": 3,
        "content": f"已掌握{mastered_count}/{total_kp}个知识点（{round(mastered_count/max(1,total_kp)*100)}%），当前等级：{user_level}。",
        "stats": {
            "mastered": mastered_count,
            "learning": learning_count,
            "total": total_kp,
            "level": user_level,
            "next_level": next_level,
            "completed_ex": completed_ex
        }
    }
    if next_level:
        next_cfg = level_cfg.get(next_level, {})
        next_level_req = LEARNING_LEVELS[current_level_idx + 1] if current_level_idx + 1 < len(LEARNING_LEVELS) else None
        if next_level_req:
            remaining_ex = max(0, next_level_req["exercises_required"] - completed_ex)
            remaining_topics = max(0, next_level_req["topics_required"] - mastered_count)
            remaining_time = max(0, next_level_req["time_required"] - total_practice)
            progress_detail["next_level_requirements"] = {
                "exercises_needed": remaining_ex,
                "topics_needed": remaining_topics,
                "time_needed": remaining_time,
                "estimated_days": max(1, round((remaining_ex + remaining_topics * 3) / max(1, cfg['weekly_ex'] // 7)))
            }
            progress_detail["action_plan"] = [
                f"还需完成{remaining_ex}道练习题即可升至「{next_level}」",
                f"再掌握{remaining_topics}个知识点达到等级要求",
                f"预计坚持学习{progress_detail['next_level_requirements']['estimated_days']}天可达成目标"
            ]
    suggestions.append(progress_detail)

    # 4. 分类学习掌握度分析
    if category_progress:
        weakest_cat = min(category_progress, key=lambda x: x["avg_progress"])
        strongest_cat = max(category_progress, key=lambda x: x["avg_progress"])
        category_detail = {
            "type": "category_analysis",
            "title": "知识领域分析",
            "icon": "🗂️",
            "priority": 4,
            "content": f"你的「{strongest_cat['category']}」掌握最好（{strongest_cat['avg_progress']}%），「{weakest_cat['category']}」需要加强（{weakest_cat['avg_progress']}%）。",
            "categories": category_progress,
            "action_plan": [
                f"重点提升「{weakest_cat['category']}」领域，已掌握{weakest_cat['mastered']}/{weakest_cat['total']}个知识点",
                f"在「{strongest_cat['category']}」领域可以挑战更高难度的内容",
                "建议按「基础语法→数据结构→函数→面向对象→进阶特性」顺序系统学习"
            ]
        }
        suggestions.append(category_detail)

    # 5. 学习习惯与建议
    habit_detail = {
        "type": "habit",
        "title": "学习习惯优化",
        "icon": "💪",
        "priority": 5,
        "content": "",
        "items": []
    }
    avg_daily = week_total / max(1, len([d for d in daily_times.values() if d > 0]))
    if week_total > 0:
        habit_detail["content"] = f"近7天学习{len([d for d in daily_times.values() if d > 0])}天，共{week_total}分钟，日均{round(avg_daily)}分钟。"
    else:
        habit_detail["content"] = "近7天暂无学习记录，现在就开始学习吧！"

    if streak >= 3:
        habit_detail["items"].append(f"连续学习{streak}天，保持这个好习惯！每完成7天连续学习可解锁专属成就")
    else:
        habit_detail["items"].append("建议每天固定时间学习，哪怕是15分钟也能积少成多")

    if week_total < cfg["daily_goal"] * 3 and week_total > 0:
        habit_detail["items"].append(f"当前日均学习{round(avg_daily)}分钟，建议提升至{cfg['daily_goal']}分钟以达到最佳学习效果")
    elif week_total == 0:
        habit_detail["items"].append("设定每日学习目标：从每天20分钟开始，逐步增加到60分钟")

    if notes_count == 0:
        habit_detail["items"].append("还没有写过学习笔记？笔记能帮助你加深记忆，试试记录今天的学习收获")
    elif notes_count < 3:
        habit_detail["items"].append(f"已有{notes_count}篇笔记，继续保持！每学一个新知识点就写一篇笔记")

    if total_wrong > 0 and reviewed_wrong == 0:
        habit_detail["items"].append(f"有{total_wrong}道错题还未复习，定期回顾错题是提升的关键")
    elif total_wrong > 0 and reviewed_wrong < total_wrong:
        habit_detail["items"].append(f"已复习{reviewed_wrong}/{total_wrong}道错题，继续加油，全部复习完后正确率会明显提升")

    if completed_ex >= 50:
        habit_detail["items"].append(f"已完成{completed_ex}道练习题，尝试挑战一些中等难度的题目突破舒适区")
    elif completed_ex >= 10:
        habit_detail["items"].append(f"已完成{completed_ex}道练习，建议增加编程题的练习比例，培养实际编码能力")
    else:
        habit_detail["items"].append("多做编程题而非只看选择题，实际动手写代码是学习编程最有效的方式")

    if not habit_detail["items"]:
        habit_detail["items"].append("保持每天学习的节奏，量变引起质变！")
    suggestions.append(habit_detail)

    # 6. 学习路径与推荐下一步
    if strong_topics and new_topics:
        next_detail = {
            "type": "next",
            "title": "下一步学习推荐",
            "icon": "🚀",
            "priority": 6,
            "content": f"基于你已掌握的「{strong_topics[0]['topic']}」，建议继续学习相关进阶内容。",
            "recommended_topics": new_topics[:3],
            "action_plan": [
                f"优先学习「{new_topics[0]['topic']}」— 预计{new_topics[0]['estimated_time']}分钟，属于{new_topics[0]['category']}领域",
                "学习时注意关联已掌握的知识，构建知识网络",
                "每学完一个知识点就做对应的练习题检验理解程度"
            ]
        }
        suggestions.append(next_detail)

    # 7. 学习亮点
    if strong_topics:
        strength_detail = {
            "type": "strength",
            "title": "学习亮点",
            "icon": "✨",
            "priority": 7,
            "content": f"已掌握{len(strong_topics)}个知识点",
            "topics": strong_topics[:5],
            "action_plan": [
                "在已掌握的领域尝试实际项目，将知识转化为能力",
                "可以帮助其他学习者解答相关问题，教学相长",
                "挑战该领域的高级题目，从会用变为精通"
            ]
        }
        suggestions.append(strength_detail)
    else:
        suggestions.append({
            "type": "start",
            "title": "开启Python学习之旅",
            "icon": "🌟",
            "priority": 7,
            "content": "欢迎来到Python学习世界！从这里开始你的编程之旅。",
            "action_plan": [
                "从「变量与数据类型」开始，这是所有编程的基础",
                "每天坚持学习30分钟，完成3-5道练习题",
                "使用AI助手随时解答你的疑问",
                "动手写代码比只看教程更有效"
            ]
        })

    # 按优先级排序
    suggestions.sort(key=lambda x: x.get("priority", 99))

    return {
        "suggestions": suggestions,
        "weak_topics": weak_topics,
        "strong_topics": strong_topics,
        "new_topics": new_topics,
        "stuck_topics": stuck_topics,
        "category_progress": category_progress,
        "user_stats": {
            "level": user_level,
            "streak": streak,
            "notes_count": notes_count,
            "total_wrong": total_wrong,
            "reviewed_wrong": reviewed_wrong,
            "week_total_minutes": week_total,
            "avg_daily_minutes": round(avg_daily)
        },
        "progress_summary": {
            "mastered": mastered_count,
            "learning": learning_count,
            "total": total_kp
        }
    }

# =============================================================================
# 页面路由
# =============================================================================

@app.get("/")
async def root():
    """登录页面"""
    return FileResponse(os.path.join(BASE_DIR, "login.html"))

@app.get("/login")
async def login_page():
    """登录页面"""
    return FileResponse(os.path.join(BASE_DIR, "login.html"))

@app.get("/register")
async def register_page():
    """注册页面"""
    return FileResponse(os.path.join(BASE_DIR, "register.html"))

@app.get("/learn")
async def learn_page():
    """学习页面"""
    return FileResponse(os.path.join(BASE_DIR, "learn.html"))

@app.get("/code")
async def code_page():
    """代码分析页面"""
    return FileResponse(os.path.join(BASE_DIR, "code.html"))

@app.get("/quiz")
async def quiz_page():
    """练习题页面"""
    return FileResponse(os.path.join(BASE_DIR, "quiz.html"))

@app.get("/notes")
async def notes_page():
    """学习笔记页面"""
    return FileResponse(os.path.join(BASE_DIR, "notes.html"))

@app.get("/profile")
async def profile_page():
    """个人中心页面"""
    return FileResponse(os.path.join(BASE_DIR, "profile.html"))

# 带 .html 后缀的路由（处理用户直接访问 .html 文件的情况）
@app.get("/login.html")
async def login_html():
    return FileResponse(os.path.join(BASE_DIR, "login.html"))

@app.get("/register.html")
async def register_html():
    return FileResponse(os.path.join(BASE_DIR, "register.html"))

@app.get("/learn.html")
async def learn_html():
    return FileResponse(os.path.join(BASE_DIR, "learn.html"))

@app.get("/code.html")
async def code_html():
    return FileResponse(os.path.join(BASE_DIR, "code.html"))

@app.get("/quiz.html")
async def quiz_html():
    return FileResponse(os.path.join(BASE_DIR, "quiz.html"))

@app.get("/notes.html")
async def notes_html():
    return FileResponse(os.path.join(BASE_DIR, "notes.html"))

@app.get("/profile.html")
async def profile_html():
    return FileResponse(os.path.join(BASE_DIR, "profile.html"))

@app.get("/shared.css")
async def shared_css():
    return FileResponse(os.path.join(BASE_DIR, "shared.css"))

@app.get("/shared.js")
async def shared_js():
    return FileResponse(os.path.join(BASE_DIR, "shared.js"))

@app.get("/bg.jpg")
async def bg_image():
    return FileResponse(os.path.join(BASE_DIR, "bg.jpg"))

# =============================================================================
# 启动服务
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    print("=" * 60)
    print("Python智能编程学习与代码分析系统 - Multi-Agent + AI")
    print("=" * 60)
    print("系统启动中...")
    print(f"访问地址: http://127.0.0.1:8000")
    print("Agent列表:")
    for info in coordinator.get_all_agents_info():
        print(f"  - {info['name']}: {info['description']}")
    print("=" * 60)
    print("按 Ctrl+C 停止服务")
    print("=" * 60)
    uvicorn.run(app, host="127.0.0.1", port=8000)
