from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.orm import relationship
from .base import Base

class Task(Base):
    __tablename__ = 'tasks'
    
    id = Column(Integer, primary_key=True)
    title = Column(String(100), nullable=False)
    description = Column(String(500))
    due_date = Column(DateTime)
    status = Column(String(20), default='Pending')
    
    # 与Comment模型的双向关系
    comments = relationship("Comment", back_populates="task")
    
    def __repr__(self):
        return f"<Task(id={self.id}, title='{self.title}')>"