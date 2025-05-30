from sqlalchemy import Column, Integer, String, DateTime, Boolean, Float, func
from sqlalchemy.orm import relationship
from .base import Base
from .custom_types import CustomDateTime

class Task(Base):
    __tablename__ = 'tasks'
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    description = Column(String)
    due_date = Column(CustomDateTime, nullable=True)
    status = Column(String(50), default='未着手') # 保持与原始版本一致
    project = Column(String(100), nullable=True)
    completed = Column(Boolean, nullable=False, default=False)
    repeat = Column(String, nullable=True) # 例如 "daily", "weekly:Mon", "monthly:15"
    start_date = Column(CustomDateTime, nullable=True)
    estimated_time = Column(Float, nullable=True) # 单位：小时
    actual_time = Column(Float, nullable=True, default=0.0) # 单位：小时
    actual_start_date = Column(CustomDateTime, nullable=True)
    actual_end_date = Column(CustomDateTime, nullable=True)
    
    source = Column(String(50), nullable=True) # 例如 'local', 'backlog'
    issue_key = Column(String(50), nullable=True, index=True) # Backlog issue key
    backlog_project_id = Column(String(50), nullable=True) # Backlog project ID
    source_url = Column(String(512), nullable=True) # URL to the task in the source system
    reminder_enabled = Column(Boolean, nullable=False, default=False)
    reminder_days = Column(Integer, nullable=True) # 提前几天提醒
    
    # 与Comment模型的双向关系
    comments = relationship("Comment", back_populates="task", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Task(id={self.id}, title='{self.title}', status='{self.status}')>"    # 为了与原始 task_manager.py 中的 Task 类行为保持一致，可能需要添加一些辅助方法
    # 例如 repeat_display_text() 和 get_next_repeat_date()
    # 这些可以在服务层或模型本身中实现，具体取决于设计决策
    
    def repeat_display_text(self):
        if not self.repeat:
            return "なし" # None or "なし"
        # 这里可以根据 repeat 的具体格式返回更友好的文本
        return self.repeat

    # get_next_repeat_date() 的实现会比较复杂，暂时留空
    # 需要根据 self.repeat 和 self.due_date (或 self.completed_at) 计算
    def get_next_repeat_date(self):
        # Placeholder -
        # This logic needs to be carefully implemented based on original task_manager.py
        # and how repeat are stored and interpreted.
        from datetime import datetime, timedelta
        if not self.repeat or not self.due_date:
            return None

        # 这是一个非常简化的示例，需要根据原始逻辑进行扩展
        if self.repeat == "daily":
            return self.due_date + timedelta(days=1)
        elif self.repeat == "weekly":
            return self.due_date + timedelta(weeks=1)
        # ... more complex repeat logic
        return None