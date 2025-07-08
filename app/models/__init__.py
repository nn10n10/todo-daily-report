# Import all models to ensure they are registered with SQLAlchemy
from .base import Base
from .task import Task
from .comment import Comment

__all__ = ['Base', 'Task', 'Comment']
