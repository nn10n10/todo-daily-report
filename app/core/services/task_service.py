from sqlalchemy.orm import joinedload, Session
from sqlalchemy import or_, and_, func as sql_func, cast, Date as SQLDate
from app.database.db import SessionLocal
from app.models.task import Task
from app.models.comment import Comment
from datetime import datetime, date, timedelta
from typing import List, Optional

class TaskService:
    @staticmethod
    def create_task(
        title: str,
        description: Optional[str] = None,
        due_date: Optional[datetime] = None,
        status: str = '未着手',
        project: Optional[str] = None,
        completed: bool = False,
        repeat: Optional[str] = None,
        start_date: Optional[datetime] = None,
        estimated_time: Optional[float] = None,
        actual_time: Optional[float] = 0.0,
        actual_start_date: Optional[datetime] = None,
        actual_end_date: Optional[datetime] = None,
        source: Optional[str] = None,
        issue_key: Optional[str] = None,
        backlog_project_id: Optional[str] = None,
        source_url: Optional[str] = None,
        reminder_enabled: bool = False,
        reminder_days: Optional[int] = None
    ):
        """创建新任务"""
        db = SessionLocal()
        try:
            new_task = Task(
                title=title,
                description=description,
                due_date=due_date,
                status=status,
                project=project if project != "なし" else None,
                completed=completed,
                repeat=repeat,
                start_date=start_date,
                estimated_time=estimated_time,
                actual_time=actual_time,
                actual_start_date=actual_start_date,
                actual_end_date=actual_end_date,
                source=source,
                issue_key=issue_key,
                backlog_project_id=backlog_project_id,
                source_url=source_url,
                reminder_enabled=reminder_enabled,
                reminder_days=reminder_days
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
            task = db.query(Task).options(joinedload(Task.comments)).filter(Task.id == task_id).first()
            return task
        finally:
            db.close()

    @staticmethod
    def get_tasks_by_filter(
        current_filter: str, # 例如 "所有任务", "今日任务", "未完成", "已完成", "项目"
        project_name_filter: Optional[str] = None # 当 current_filter 是 "项目" 时使用
    ) -> List[Task]:
        """
        根据指定的筛选条件获取任务列表，并按原始逻辑排序。
        """
        db = SessionLocal()
        try:
            query = db.query(Task).options(joinedload(Task.comments))
            today = date.today()

            # 处理"今日任务"过滤条件 - 接受中文和日文两种过滤名称
            if current_filter in ["今日任务", "今日のタスク"]:
                # Get all tasks first and filter in Python
                all_tasks = query.all()
                final_today_tasks = []
                
                for task in all_tasks:
                    is_today_task = False
                    
                    # 1. 期限日为今天或之前的未完成任务
                    if task.due_date and not task.completed:
                        task_due_date = None
                        if isinstance(task.due_date, datetime):
                            task_due_date = task.due_date.date()
                        elif isinstance(task.due_date, date):
                            task_due_date = task.due_date
                        elif isinstance(task.due_date, str):
                            task_due_date = TaskService._parse_date_string(task.due_date)
                            if task_due_date:
                                task_due_date = task_due_date.date()
                        
                        if task_due_date and task_due_date <= today:
                            is_today_task = True
                    
                    # 2. 繰り返し設定があり、次回の繰り返し日が今日以前のタスク
                    if not is_today_task and task.repeat and not task.completed:
                        next_due = task.get_next_repeat_date()
                        if next_due and isinstance(next_due, datetime) and next_due.date() <= today:
                            is_today_task = True
                    
                    # 3. 今天的日期在任务的计划开始日期和计划截止日期之间的任务 (未完成)
                    if not is_today_task and task.start_date and task.due_date and not task.completed:
                        start_date = None
                        due_date = None
                        
                        # Parse start_date
                        if isinstance(task.start_date, datetime):
                            start_date = task.start_date.date()
                        elif isinstance(task.start_date, date):
                            start_date = task.start_date
                        elif isinstance(task.start_date, str):
                            start_date_dt = TaskService._parse_date_string(task.start_date)
                            if start_date_dt:
                                start_date = start_date_dt.date()
                        
                        # Parse due_date
                        if isinstance(task.due_date, datetime):
                            due_date = task.due_date.date()
                        elif isinstance(task.due_date, date):
                            due_date = task.due_date
                        elif isinstance(task.due_date, str):
                            due_date_dt = TaskService._parse_date_string(task.due_date)
                            if due_date_dt:
                                due_date = due_date_dt.date()
                        
                        if start_date and due_date and start_date <= today <= due_date:
                            is_today_task = True
                    
                    # 4. 今天完成的任务
                    if not is_today_task and task.completed:
                        if task.actual_end_date:
                            actual_end_date = None
                            if isinstance(task.actual_end_date, datetime):
                                actual_end_date = task.actual_end_date.date()
                            elif isinstance(task.actual_end_date, date):
                                actual_end_date = task.actual_end_date
                            elif isinstance(task.actual_end_date, str):
                                actual_end_date_dt = TaskService._parse_date_string(task.actual_end_date)
                                if actual_end_date_dt:
                                    actual_end_date = actual_end_date_dt.date()
                            
                            if actual_end_date and actual_end_date == today:
                                is_today_task = True
                        elif task.comments:                            
                            latest_comment = sorted(task.comments, key=lambda c: c.task_id, reverse=True)
                            if latest_comment:
                                timestamp = latest_comment[0].timestamp
                                if timestamp:
                                    try:
                                        comment_date = datetime.strptime(timestamp, '%Y-%m-%d %H:%M:%S').date()
                                        if comment_date == today:
                                            is_today_task = True
                                    except ValueError:
                                        try:
                                            comment_date = datetime.strptime(timestamp, '%Y/%m/%d %H:%M:%S').date()
                                            if comment_date == today:
                                                is_today_task = True
                                        except ValueError:
                                            print(f"Warning: Could not parse comment timestamp: {timestamp}")
                    
                    if is_today_task:
                        final_today_tasks.append(task)
                
                tasks = final_today_tasks

            # 处理"未完成"过滤条件 - 接受中文和日文两种过滤名称
            elif current_filter in ["未完成", "未完了タスク"]:
                query = query.filter(Task.completed == False)
                tasks = query.all()
                
            # 处理"已完成"过滤条件 - 接受中文和日文两种过滤名称
            elif current_filter in ["已完成", "完了したタスク"]:
                query = query.filter(Task.completed == True)
                tasks = query.all()
                
            # 处理"所有任务"过滤条件 - 接受中文和日文两种过滤名称
            elif current_filter in ["所有任务", "すべてのタスク"]:
                tasks = query.all()
                
            # 处理"项目"过滤条件 - 接受中文和日文两种过滤名称
            elif current_filter in ["项目", "プロジェクト"] and project_name_filter is not None:
                if project_name_filter == "なし":
                    query = query.filter(Task.project == None)
                else:
                    query = query.filter(Task.project == project_name_filter)
                tasks = query.all()
                
            # 默认返回所有任务
            else:
                tasks = query.all()            # Sorting logic from original task_manager.py
            # 1. completion_order (completed tasks last)
            # 2. due_date_order (tasks without due_date last, then by due_date)
            # 3. title_order            
            def sort_key(task_item: Task):
                completion_order = 1 if task_item.completed else 0
                due_date_actual = None
                if task_item.due_date:
                    if isinstance(task_item.due_date, datetime):
                        due_date_actual = task_item.due_date
                    elif isinstance(task_item.due_date, date): # Should not happen with SQLAlchemy DateTime
                        due_date_actual = datetime.combine(task_item.due_date, datetime.min.time())
                    elif isinstance(task_item.due_date, str):
                        # Use the safer date parsing method
                        try:
                            parsed_date = TaskService._parse_date_string(task_item.due_date)
                            if parsed_date:
                                due_date_actual = parsed_date
                        except Exception as e:
                            print(f"Error parsing date in sort_key: {e}, date: {task_item.due_date}")
                
                due_date_order = due_date_actual if due_date_actual else datetime.max
                title_order = task_item.title if task_item.title else ""
                return (completion_order, due_date_order, title_order)
            
            return sorted(tasks, key=sort_key)
        finally:
            db.close()

    @staticmethod
    def update_task(task_id: int, **kwargs):
        """更新任务属性"""
        db = SessionLocal()
        try:
            task = db.query(Task).filter(Task.id == task_id).first()
            if not task:
                return None
            
            # 所有参数都用正确的字段名，无需转换
            for key, value in kwargs.items():
                if hasattr(task, key):
                    setattr(task, key, value)
            
            db.commit()
            db.refresh(task)
            return task
        except Exception as e:
            db.rollback()
            print(f"Error updating task {task_id}: {e}")
            return None
        finally:
            db.close()

    @staticmethod
    def delete_task(task_id: int) -> bool:
        """删除任务及其关联的评论"""
        db = SessionLocal()
        try:
            task = db.query(Task).filter(Task.id == task_id).first()
            if not task:
                return False
            
            db.delete(task) # 由于 relationship 中设置了 cascade="all, delete-orphan"，关联评论会自动删除
            db.commit()
            return True
        except Exception as e:
            db.rollback()
            print(f"Error deleting task {task_id}: {e}")
            return False
        finally:
            db.close()

    @staticmethod
    def get_all_project_names() -> List[str]:
        """获取所有项目名称列表"""
        db = SessionLocal()
        try:
            # 获取唯一的项目名称
            projects = db.query(Task.project).distinct().filter(Task.project != None).all()
            
            # 返回去重列表
            project_names = [p[0] for p in projects if p[0]]
            project_names.sort() # 按字母顺序排序
            
            # 添加"なし"选项，表示"无项目"
            project_names.insert(0, "なし")
            
            return project_names
        finally:
            db.close()

    @staticmethod
    def add_comment_to_task(task_id: int, content: str):
        """向任务添加评论"""
        db = SessionLocal()
        try:
            task = db.query(Task).filter(Task.id == task_id).first()
            if not task:
                return None
            
            new_comment = Comment(
                text=content,
                task_id=task_id,
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            )
            
            db.add(new_comment)
            db.commit()
            db.refresh(new_comment)
            return new_comment
        except Exception as e:
            db.rollback()
            print(f"Error adding comment to task {task_id}: {e}")
            return None
        finally:
            db.close()

    @staticmethod
    def get_comment_by_id(comment_id: int):
        """根据ID获取评论"""
        db = SessionLocal()
        try:
            comment = db.query(Comment).filter(Comment.id == comment_id).first()
            return comment
        finally:
            db.close()

    @staticmethod
    def update_comment(comment_id: int, content: str):
        """更新评论内容"""
        db = SessionLocal()
        try:
            comment = db.query(Comment).filter(Comment.id == comment_id).first()
            if not comment:
                return None
            
            comment.text = content
            
            db.commit()
            db.refresh(comment)
            return comment
        except Exception as e:
            db.rollback()
            print(f"Error updating comment {comment_id}: {e}")
            return None
        finally:
            db.close()

    @staticmethod
    def delete_comment(comment_id: int) -> bool:
        """删除评论"""
        db = SessionLocal()
        try:
            comment = db.query(Comment).filter(Comment.id == comment_id).first()
            if not comment:
                return False
            
            db.delete(comment)
            db.commit()
            return True
        except Exception as e:
            db.rollback()
            print(f"Error deleting comment {comment_id}: {e}")
            return False
        finally:
            db.close() 
               
    @staticmethod
    def _parse_date_string(date_string):
        """Helper method to parse date strings in various formats to datetime objects."""
        if not date_string:
            return None
            
        if isinstance(date_string, (datetime, date)):
            # If it's already a datetime or date, just return it
            if isinstance(date_string, date) and not isinstance(date_string, datetime):
                # Convert plain date to datetime for consistency
                return datetime.combine(date_string, datetime.min.time())
            return date_string
            
        if isinstance(date_string, str):
            # Handle common date formats
            try:
                # Try YYYY/MM/DD format first (from the database)
                return datetime.strptime(date_string, '%Y/%m/%d')
            except ValueError:
                try:
                    # Also try ISO format YYYY-MM-DD
                    return datetime.strptime(date_string, '%Y-%m-%d')
                except ValueError:
                    # If both formats fail, try to handle malformed date strings by reformatting
                    if '/' in date_string:
                        try:
                            parts = date_string.split('/')
                            if len(parts) == 3:
                                year, month, day = parts
                                # Ensure we have proper numeric values
                                year_int = int(year)
                                month_int = int(month)
                                day_int = int(day)
                                # Validate ranges
                                if 1 <= month_int <= 12 and 1 <= day_int <= 31:
                                    # Create proper datetime object
                                    return datetime(year_int, month_int, day_int)
                        except (ValueError, IndexError) as e:
                            print(f"Warning: Could not parse date string with slashes: {date_string}, error: {str(e)}")
                    
                    print(f"Warning: Could not parse date string: {date_string}")
                    return None
        
        return None
