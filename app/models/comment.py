from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, func
from sqlalchemy.orm import relationship
from .base import Base

class Comment(Base):
    __tablename__ = 'comments'
    
    id = Column(Integer, primary_key=True, index=True)
    text = Column(String, nullable=False) # 修改自 content，匹配数据库字段
    task_id = Column(Integer, ForeignKey('tasks.id'), nullable=False)
    timestamp = Column(String, nullable=False) # 添加缺失的 timestamp 字段
    # updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now()) # 如果需要编辑评论功能

    # 建立与Task模型的双向关系
    task = relationship("Task", back_populates="comments")
    
    def __repr__(self):
        return f"<Comment(id={self.id}, task_id={self.task_id}')>"