from sqlalchemy import create_engine, Column, Integer, String, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime, timedelta

# 使用 SQLite，数据文件会保存在当前目录的 yijian.db
SQLALCHEMY_DATABASE_URL = "sqlite:///./yijian.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(String, unique=True, index=True)
    user_id = Column(String, index=True)
    amount = Column(String)
    status = Column(String, default="pending") # pending, paid
    payment_mode = Column(String, default="mock")
    created_at = Column(DateTime, default=datetime.now)

class Membership(Base):
    __tablename__ = "memberships"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, unique=True, index=True)
    start_time = Column(DateTime)
    expire_time = Column(DateTime)
    updated_at = Column(DateTime, default=datetime.now)

def init_db():
    Base.metadata.create_all(bind=engine)