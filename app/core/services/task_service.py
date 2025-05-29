from sqlalchemy.orm import joinedload
from app.database.db import SessionLocal
from app.models.task import Task
from app.models.comment import Comment
from datetime import datetime

class TaskService:
    @staticmethod
    def create_task(title: str, description: str = None, due_date: datetime = None, status: str = 'Pending', project: str = None):
        """创建新任务"""
        db = SessionLocal()
        try:
            new_task = Task(
                title=title,
                description=description,
                due_date=due_date,
                status=status,
                # project=project # 假设 Task 模型未来会添加 project 字段
            )
            db.add(new_task)
            db.commit()
            db.refresh(new_task)
            return new_task
        finally:
            db.close()

    @staticmethod
    def get_task_by_id(task_id: int):
        """根据ID获取任务及其评论"""
        db = SessionLocal()
        try:
            # 使用 joinedload 预加载评论，避免 N+1 查询
            task = db.query(Task).options(joinedload(Task.comments)).filter(Task.id == task_id).first()
            return task
        finally:
            db.close()

    @staticmethod
    def get_all_tasks(project: str = None, status: str = None, due_date_start: datetime = None, due_date_end: datetime = None):
        """
        获取任务列表，可根据项目、状态、截止日期范围进行过滤
        """
        db = SessionLocal()
        try:
            query = db.query(Task)
            # if project: # 假设 Task 模型未来会添加 project 字段
            #     query = query.filter(Task.project == project)
            if status:
                query = query.filter(Task.status == status)
            if due_date_start:
                query = query.filter(Task.due_date >= due_date_start)
            if due_date_end:
                query = query.filter(Task.due_date <= due_date_end)
            return query.all()
        finally:
            db.close()

    @staticmethod
    def update_task(task_id: int, title: str = None, description: str = None, due_date: datetime = None, status: str = None, project: str = None):
        """更新任务信息"""
        db = SessionLocal()
        try:
            task = db.query(Task).filter(Task.id == task_id).first()
            if task:
                if title is not None:
                    task.title = title
                if description is not None:
                    task.description = description
                if due_date is not None:
                    task.due_date = due_date
                if status is not None:
                    task.status = status
                # if project is not None: # 假设 Task 模型未来会添加 project 字段
                #     task.project = project
                db.commit()
                db.refresh(task)
                return task
            return None
        finally:
            db.close()

    @staticmethod
    def delete_task(task_id: int):
        """删除任务"""
        db = SessionLocal()
        try:
            task = db.query(Task).filter(Task.id == task_id).first()
            if task:
                # 删除任务前，先删除其所有评论 (如果设置了级联删除，则不需要手动删除)
                db.query(Comment).filter(Comment.task_id == task_id).delete()
                db.delete(task)
                db.commit()
                return True
            return False
        finally:
            db.close()

    @staticmethod
    def add_comment_to_task(task_id: int, content: str):
        """为任务添加评论"""
        db = SessionLocal()
        try:
            task = db.query(Task).filter(Task.id == task_id).first()
            if not task:
                return None # 或者抛出异常
            
            comment = Comment(content=content, task_id=task_id)
            db.add(comment)
            db.commit()
            db.refresh(comment)
            return comment
        finally:
            db.close()

    @staticmethod
    def get_comments_for_task(task_id: int):
        """获取指定任务的所有评论"""
        db = SessionLocal()
        try:
            return db.query(Comment).filter(Comment.task_id == task_id).all()
        finally:
            db.close()

    @staticmethod
    def get_comment_by_id(comment_id: int):
        """根据ID获取评论"""
        db = SessionLocal()
        try:
            return db.query(Comment).filter(Comment.id == comment_id).first()
        finally:
            db.close()

    @staticmethod
    def update_comment(comment_id: int, content: str):
        """更新评论内容"""
        db = SessionLocal()
        try:
            comment = db.query(Comment).filter(Comment.id == comment_id).first()
            if comment:
                comment.content = content
                db.commit()
                db.refresh(comment)
                return comment
            return None
        finally:
            db.close()

    @staticmethod
    def delete_comment(comment_id: int):
        """删除评论"""
        db = SessionLocal()
        try:
            comment = db.query(Comment).filter(Comment.id == comment_id).first()
            if comment:
                db.delete(comment)
                db.commit()
                return True
            return False
        finally:
            db.close()

    # 任务状态更新方法可以被 update_task 替代，但如果仍需独立使用，可以保留
    @staticmethod
    def update_task_status(task_id: int, new_status: str):
        """更新任务状态 (可被 update_task 替代)"""
        return TaskService.update_task(task_id=task_id, status=new_status)

    # 示例：获取所有项目名称 (如果项目是 Task 的一个属性)
    # @staticmethod
    # def get_all_projects():
    #     """获取所有唯一的项目名称"""
    #     db = SessionLocal()
    #     try:
    #         # 假设 Task 模型有 'project' 字段
    #         projects = db.query(Task.project).distinct().all()
    #         return [project[0] for project in projects if project[0] is not None]
    #     finally:
    #         db.close()