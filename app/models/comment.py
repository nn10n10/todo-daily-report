from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from .base import Base

class Comment(Base):
    __tablename__ = 'comments'
    
    id = Column(Integer, primary_key=True)
    content = Column(String(500), nullable=False)
    task_id = Column(Integer, ForeignKey('tasks.id'))
    
    # 建立与Task模型的双向关系
    task = relationship("Task", back_populates="comments")
    
    def __repr__(self):
        return f"<Comment(id={self.id}, task_id={self.task_id})>"