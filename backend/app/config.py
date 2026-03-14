from dotenv import load_dotenv
import os

load_dotenv()

class Settings:
    # 数据库
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./memory_echo.db")
    
    # JWT
    SECRET_KEY: str = os.getenv("SECRET_KEY", "memory-echo-dev-secret-key-change-in-production")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "10080"))  # 7天
    
    # DeepSeek
    DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "")
    DEEPSEEK_BASE_URL: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
    
    # 内容安全
    CONTENT_MODERATION_THRESHOLD: int = 4  # 低于此分数触发人生导师
    
    # 环境
    ENV: str = os.getenv("ENV", "dev")

settings = Settings()
