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
        db = SessionLocal()
        try:
            task = db.query(Task).options(joinedload(Task.comments)).filter(Task.id == task_id).first()
            return task
        finally:
            db.close()

    @staticmethod
    def get_tasks_by_filter(
        current_filter: str, # 例えば "すべてのタスク", "今日のタスク", "未完了タスク", "完了したタスク", "プロジェクト"
        project_name_filter: Optional[str] = None # current_filter が "プロジェクト" の場合に使用
    ) -> List[Task]:
        """
        指定されたフィルター条件に基づいてタスクリストを取得し、元のロジックに従って並べ替えます。
        """
        db = SessionLocal()
        try:
            query = db.query(Task).options(joinedload(Task.comments))
            today = date.today()
            # "今日のタスク"フィルター条件の処理
            if current_filter in ["今日任务", "今日のタスク"]:
                # 複雑なフィルタリングロジックを適用するためにすべてのタスクを取得
                all_tasks = query.all()
                final_today_tasks = []
                
                # 今日完了したタスクを確認するための日付文字列
                today_str = today.strftime('%Y/%m/%d')
                
                for task in all_tasks:
                    # 1. 期限日が今日以前の未完了タスク
                    if task.due_date and not task.completed:
                        due_date_obj = None
                        
                        if isinstance(task.due_date, datetime):
                            due_date_obj = task.due_date.date()
                        elif isinstance(task.due_date, date):
                            due_date_obj = task.due_date
                        elif isinstance(task.due_date, str):
                            date_parsed = TaskService._parse_date_string(task.due_date)
                            if date_parsed:
                                due_date_obj = date_parsed.date()
                                
                        if due_date_obj and due_date_obj <= today:
                            final_today_tasks.append(task)
                            continue
                    
                    # 2. 繰り返し設定があり、次回の繰り返し日が今日以前のタスク
                    elif task.repeat and not task.completed:
                        next_due_date = task.get_next_repeat_date()
                        if next_due_date:
                            next_due_obj = None
                            
                            if isinstance(next_due_date, datetime):
                                next_due_obj = next_due_date.date()
                            elif isinstance(next_due_date, date):
                                next_due_obj = next_due_date
                            elif isinstance(next_due_date, str):
                                date_parsed = TaskService._parse_date_string(next_due_date)
                                if date_parsed:
                                    next_due_obj = date_parsed.date()
                                    
                            if next_due_obj and next_due_obj <= today:
                                final_today_tasks.append(task)
                                continue
                    
                    # 3. 今日の日付が予定期間内（開始日～期限日）にある場合
                    if task.start_date and task.due_date:
                        start_date_obj = None
                        due_date_obj = None
                        
                        # 開始日を datetime オブジェクトに変換
                        if isinstance(task.start_date, datetime):
                            start_date_obj = task.start_date.date()
                        elif isinstance(task.start_date, date):
                            start_date_obj = task.start_date
                        elif isinstance(task.start_date, str):
                            date_parsed = TaskService._parse_date_string(task.start_date)
                            if date_parsed:
                                start_date_obj = date_parsed.date()
                        
                        # 期限日を datetime オブジェクトに変換
                        if isinstance(task.due_date, datetime):
                            due_date_obj = task.due_date.date()
                        elif isinstance(task.due_date, date):
                            due_date_obj = task.due_date
                        elif isinstance(task.due_date, str):
                            date_parsed = TaskService._parse_date_string(task.due_date)
                            if date_parsed:
                                due_date_obj = date_parsed.date()
                        
                        # 開始日と期限日の両方が有効で、今日がその期間内にある場合
                        if start_date_obj and due_date_obj:
                            if start_date_obj <= today <= due_date_obj:
                                final_today_tasks.append(task)
                                continue
                    
                    # 4. 今日完了したタスク
                    if task.completed:
                        # 実績終了日がある場合、それが今日かチェック
                        if task.actual_end_date:
                            if isinstance(task.actual_end_date, datetime):
                                if task.actual_end_date.date() == today:
                                    final_today_tasks.append(task)
                                    continue
                            elif isinstance(task.actual_end_date, date):
                                if task.actual_end_date == today:
                                    final_today_tasks.append(task)
                                    continue
                            elif isinstance(task.actual_end_date, str):
                                if task.actual_end_date.startswith(today_str):
                                    final_today_tasks.append(task)
                                    continue
                        
                        # 最新のコメントが今日付けのものがあるか確認
                        if task.comments:
                            try:
                                latest_comment = sorted(task.comments, key=lambda c: c.timestamp if hasattr(c, 'timestamp') else '')[-1]
                                if hasattr(latest_comment, 'timestamp'):
                                    timestamp = latest_comment.timestamp
                                    if isinstance(timestamp, datetime) and timestamp.date() == today:
                                        final_today_tasks.append(task)
                                        continue
                                    elif isinstance(timestamp, str):
                                        date_parsed = TaskService._parse_date_string(timestamp)
                                        if date_parsed and date_parsed.date() == today:
                                            final_today_tasks.append(task)
                                            continue
                            except (IndexError, ValueError, AttributeError) as e:
                                print(f"コメントの処理中にエラーが発生しました: {e}")
                
                tasks = final_today_tasks
            elif current_filter == "未完了タスク":
                query = query.filter(Task.completed == False)
                tasks = query.all()
                
            elif current_filter == "完了したタスク":
                query = query.filter(Task.completed == True)
                tasks = query.all()
                
            elif current_filter == "すべてのタスク":
                tasks = query.all()
                
            elif current_filter == "プロジェクト" and project_name_filter is not None:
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
        db = SessionLocal()
        try:
            task = db.query(Task).filter(Task.id == task_id).first()
            if not task:
                return None
            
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
        db = SessionLocal()
        try:
            task = db.query(Task).filter(Task.id == task_id).first()
            if not task:
                return False
            
            db.delete(task) 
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
        db = SessionLocal()
        try:
            projects = db.query(Task.project).distinct().filter(Task.project != None).all()
            
            project_names = [p[0] for p in projects if p[0]]
            project_names.sort() 
            
            project_names.insert(0, "なし")
            
            return project_names
        finally:
            db.close()

    @staticmethod
    def add_comment_to_task(task_id: int, content: str):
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
        db = SessionLocal()
        try:
            comment = db.query(Comment).filter(Comment.id == comment_id).first()
            return comment
        finally:
            db.close()

    @staticmethod
    def update_comment(comment_id: int, content: str):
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
