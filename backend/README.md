# 记忆回响 (Memory Echo)

一个会慢慢懂你、陪你养成、还能让你窥见世界另一面的AI朋友。

## 技术栈

- **后端**: Python 3.12 + FastAPI + SQLAlchemy (async)
- **前端**: Flutter (开发中)
- **数据库**: SQLite (开发) / PostgreSQL (生产)
- **AI**: DeepSeek API
- **部署**: 阿里云

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 填入你的 DeepSeek API Key
```

### 3. 启动服务

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 4. 访问文档

- API 文档: http://localhost:8000/docs
- 健康检查: http://localhost:8000/health

## API 接口

### 认证
- `POST /api/auth/register` - 注册
- `POST /api/auth/login` - 登录
- `GET /api/auth/me` - 获取当前用户

### 信件
- `POST /api/letters/write` - 写信
- `GET /api/letters` - 信件列表
- `GET /api/letters/{id}` - 信件详情

### 用户
- `GET /api/user/intimacy` - 亲密度
- `GET /api/user/stats` - 用户统计

## 项目结构

```
backend/
├── app/
│   ├── main.py          # FastAPI 入口
│   ├── config.py        # 配置管理
│   ├── database.py      # 数据库连接
│   ├── models/          # 数据模型
│   ├── schemas/         # Pydantic 模型
│   ├── services/        # 业务逻辑
│   │   ├── auth.py      # JWT认证
│   │   ├── emotion.py   # 情感分析 (DeepSeek)
│   │   └── letter.py    # 信件处理
│   └── routes/          # API路由
│       ├── auth.py      # 认证路由
│       ├── letter.py    # 信件路由
│       └── user.py      # 用户路由
├── requirements.txt
└── .env.example
```

## 开发计划

- [x] Month 1: 账号系统 + 写信激活 + 情感验证
- [ ] Month 2: 基础对话 + 长期记忆 + 养成系统
- [ ] Month 3: 主动聊天V1 + 漂流瓶V1 + 测试调优
