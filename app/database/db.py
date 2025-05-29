from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from config import settings

# 创建数据库引擎
engine = create_engine(settings.DATABASE_URI)

# 创建配置会话工厂
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

def init_db():
    """初始化数据库，创建所有表"""
    from app.models import base
    base.Base.metadata.create_all(bind=engine)