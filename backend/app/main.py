from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import init_db
from app.routes import auth, letter, user


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时初始化数据库
    await init_db()
    print("[Memory Echo] Server started")
    yield
    print("[Memory Echo] Server stopped")


app = FastAPI(
    title="记忆回响 API",
    description="一个会慢慢懂你、陪你养成、还能让你窥见世界另一面的AI朋友",
    version="0.2.0",
    lifespan=lifespan,
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 开发环境允许所有来源，生产环境需要限制
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth.router)
app.include_router(letter.router)
app.include_router(user.router_user)
app.include_router(user.router_dialogue)
app.include_router(user.router_featured)


@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "记忆回响", "version": "0.2.0"}


@app.get("/")
async def root():
    return {
        "name": "记忆回响 API",
        "version": "0.2.0",
        "docs": "/docs",
        "endpoints": {
            "auth": "/api/auth",
            "letters": "/api/letters",
            "user": "/api/user",
            "dialogues": "/api/dialogues",
            "featured": "/api/featured",
        }
    }
