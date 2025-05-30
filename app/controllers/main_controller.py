from PyQt5.QtCore import QObject, pyqtSignal, QDate
from PyQt5.QtWidgets import QInputDialog, QMessageBox, QDialog
from app.core.services.task_service import TaskService
from app.models.task import Task as TaskModel # To use TaskModel.repeat_display_text
from ui.dialogs.task_dialogs import AddTaskDialog, EditTaskDialog
from datetime import datetime, date

class MainController(QObject):
    task_list_updated = pyqtSignal(list)
    project_list_updated = pyqtSignal(list)
    task_detail_updated = pyqtSignal(dict)
    filter_label_updated = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(self, view=None):
        super().__init__()
        self.task_service = TaskService()
        self.view = view
        self.current_active_filter = "すべてのタスク" # Tracks the main filter type like "今日任务", "项目"
        self.current_project_filter_name = None # Specific project name if filter is "项目"
        self.load_initial_data()

    def _parse_date(self, date_str_or_qdate):
        if not date_str_or_qdate:
            return None
        if isinstance(date_str_or_qdate, QDate):
            if date_str_or_qdate.isValid():
                # Convert QDate to datetime.date, then to datetime if needed by service
                return datetime(date_str_or_qdate.year(), date_str_or_qdate.month(), date_str_or_qdate.day())
            return None
        if isinstance(date_str_or_qdate, str):
            try:
                return datetime.strptime(date_str_or_qdate, '%Y/%m/%d')
            except ValueError:
                try:
                    return datetime.strptime(date_str_or_qdate, '%Y-%m-%d')
                except ValueError:
                    # self.error_occurred.emit(f"無効な日付形式: {date_str_or_qdate}")
                    return None # Silently return None, dialog might handle error display
        if isinstance(date_str_or_qdate, (datetime, date)):
             return date_str_or_qdate # Already a datetime or date object
        return None

    def _format_qdate_to_datetime(self, q_date: QDate) -> datetime | None:
        if q_date and q_date.isValid():
            return datetime(q_date.year(), q_date.month(), q_date.day())
        return None

    def _format_task_for_view(self, task_orm_object: TaskModel):
        """Converts a Task ORM object to a dictionary suitable for the view's task list."""
        if not task_orm_object:
            return None
        
        # Use the model's helper method if available and appropriate
        repeat_text = task_orm_object.repeat_display_text()

        return {
            'id': task_orm_object.id,
            'title': task_orm_object.title,
            'due_date': task_orm_object.due_date.strftime('%Y/%m/%d') if task_orm_object.due_date else None,
            'status': task_orm_object.status,
            'completed': task_orm_object.completed,
            'repeat': repeat_text, # Use formatted repeat text
            # 'project' is not directly in the list view columns of original task_manager.py
        }

    def _format_task_details_for_view(self, task_orm: TaskModel):
        """Converts a Task ORM object (with comments preloaded) to a detailed dictionary for the view."""
        if not task_orm:
            return {}

        comments_list = []
        if task_orm.comments:
            sorted_comments = sorted(task_orm.comments, key=lambda c: c.task_id)
            for comment_orm in sorted_comments:
                comments_list.append({
                    'id': comment_orm.id,
                    'content': comment_orm.content, # Renamed from 'text' in original comment dict
                    'task_id': comment_orm.task_id
                })
        
        planned_period_text = ""
        start_date_str = task_orm.start_date.strftime('%Y/%m/%d') if task_orm.start_date else None
        due_date_str = task_orm.due_date.strftime('%Y/%m/%d') if task_orm.due_date else None

        if start_date_str and due_date_str:
            planned_period_text = f"予定期間: {start_date_str} - {due_date_str}"
        elif due_date_str:
            planned_period_text = f"期限日: {due_date_str}"
        elif start_date_str:
            planned_period_text = f"開始日: {start_date_str}"
        else:
            planned_period_text = "予定期間: 未設定"


        return {
            'id': task_orm.id,
            'title': task_orm.title,
            'description': task_orm.description if task_orm.description is not None else "",
            'status': task_orm.status,
            'project': task_orm.project if task_orm.project else "なし",
            'comments': comments_list,
            'completed': task_orm.completed, # For UI state
            
            'planned_period': planned_period_text, # Combined field            'due_date_raw': task_orm.due_date, # For dialogs
            'start_date_raw': task_orm.start_date, # For dialogs

            'repeat_display': task_orm.repeat_display_text(), # For display

            'estimated_time': task_orm.estimated_time if task_orm.estimated_time is not None else "未設定", # Display "未設定"
            'estimated_time_raw': task_orm.estimated_time, # For dialogs

            'actual_time': task_orm.actual_time if task_orm.actual_time is not None else 0.0, # Raw for spinbox
              'actual_start_date_raw': task_orm.actual_start_date, # For QDateEdit
            'actual_end_date_raw': task_orm.actual_end_date,   # For QDateEdit

            'source': task_orm.source,
            'issue_key': task_orm.issue_key,
            'source_url': task_orm.source_url,
            'backlog_project_id': task_orm.backlog_project_id,

            'reminder_enabled': task_orm.reminder_enabled,
            'reminder_days': task_orm.reminder_days
        }

    def load_initial_data(self):
        print("Controller: Loading initial data...")
        try:
            # Default to "すべてのタスク" on initial load
            self.current_active_filter = "すべてのタスク"
            self.current_project_filter_name = None
            self._apply_filters_and_update_view() # Will use current_active_filter

            projects = self.task_service.get_all_project_names()
            self.project_list_updated.emit(projects)
            
        except Exception as e:
            self.error_occurred.emit(f"初期データの読み込みに失敗しました: {e}")
            print(f"Error loading initial data: {e}")

    def _apply_filters_and_update_view(self):
        """Applies current filters and updates the view. Filter label is set by calling methods."""
        try:
            # Determine filter label based on current_active_filter and current_project_filter_name
            filter_label_text = "🗃️ すべてのタスク" # Default
            if self.current_active_filter == "今日任务":
                filter_label_text = "🗓️ 今日のタスク"
            elif self.current_active_filter == "未完成":
                filter_label_text = "🏃 未完了タスク"
            elif self.current_active_filter == "已完成":
                filter_label_text = "✅ 完了したタスク"
            elif self.current_active_filter == "项目" and self.current_project_filter_name:
                filter_label_text = f"📂 プロジェクト: {self.current_project_filter_name}"
            
            print(f"Calling get_tasks_by_filter with current_filter={self.current_active_filter}, project_name_filter={self.current_project_filter_name}")
            tasks_orm = self.task_service.get_tasks_by_filter(
                current_filter=self.current_active_filter,
                project_name_filter=self.current_project_filter_name
            )
            tasks_for_view = [self._format_task_for_view(t) for t in tasks_orm]
            self.task_list_updated.emit(tasks_for_view)
            self.filter_label_updated.emit(filter_label_text)
        except Exception as e:
            import traceback
            self.error_occurred.emit(f"タスクのフィルタリング中にエラーが発生しました: {e}")
            print(f"Error applying filters: {e}")
            print(f"Error details: {traceback.format_exc()}")
    def filter_today_tasks(self):
        print("Controller: filter_today_tasks called")
        self.current_active_filter = "今日任务"
        self.current_project_filter_name = None
        self._apply_filters_and_update_view()

    def filter_all_tasks(self):
        print("Controller: filter_all_tasks called")
        self.current_active_filter = "すべてのタスク"
        self.current_project_filter_name = None
        self._apply_filters_and_update_view()

    def filter_incomplete_tasks(self):
        print("Controller: filter_incomplete_tasks called")
        self.current_active_filter = "未完成"
        self.current_project_filter_name = None
        self._apply_filters_and_update_view()

    def filter_completed_tasks(self):
        print("Controller: filter_completed_tasks called")
        self.current_active_filter = "已完成"
        self.current_project_filter_name = None
        self._apply_filters_and_update_view()
        
    def filter_by_project(self, project_name_from_view: str):        # project_name_from_view might have "📂 " prefix or be "🗃️ すべてのタスク"
        print(f"Controller: filter_by_project called for '{project_name_from_view}'")
        if project_name_from_view == "🗃️ すべてのタスク":
            self.filter_all_tasks()
        else:
            # Assuming project_name_from_view is "📂 Project Name" or just "Project Name" or "なし"
            cleaned_project_name = project_name_from_view.replace('📂 ', '').strip()
            self.current_active_filter = "项目"
            self.current_project_filter_name = cleaned_project_name if cleaned_project_name != "なし" else None # Store None for "なし"
            if cleaned_project_name == "なし": # For label consistency
                 self.current_project_filter_name = "なし" # Keep "なし" for label
            self._apply_filters_and_update_view()


    def add_task_dialog(self):
        print("Controller: add_task_dialog called")
        projects = self.task_service.get_all_project_names()
        dialog = AddTaskDialog(projects=projects, parent=self.view)

        if dialog.exec_() == QDialog.Accepted:
            task_data = dialog.get_task_data() # This should now return all new fields
            try:
                # Parse dates and times from dialog data
                due_date_obj = self._parse_date(task_data.get('due_date'))
                start_date_obj = self._parse_date(task_data.get('start_date'))
                
                new_task = self.task_service.create_task(                    title=task_data['title'],
                    description=task_data.get('description'),
                    due_date=due_date_obj,
                    status=task_data.get('status', '未着手'),
                    project=task_data.get('project') if task_data.get('project') and task_data.get('project') != 'なし' else None,
                    completed=task_data.get('completed', False), # Dialog should provide this
                    repeat=task_data.get('repeat'),
                    start_date=start_date_obj,
                    estimated_time=float(task_data.get('estimated_time')) if task_data.get('estimated_time') else None,
                    # actual_time is usually 0 on creation
                    # actual_start_date, actual_end_date usually None on creation
                    reminder_enabled=task_data.get('reminder_enabled', False),
                    reminder_days=int(task_data.get('reminder_days')) if task_data.get('reminder_days') else None
                )
                if new_task:
                    print(f"Task created: {new_task.id} - {new_task.title}")
                    self.load_initial_data()
                    # self.select_task(new_task.id) # Optionally select
                else:
                    self.error_occurred.emit("タスクの作成に失敗しました。")
            except ValueError as ve:
                self.error_occurred.emit(f"タスク作成エラー: 数値入力が無効です - {ve}")
            except Exception as e:
                self.error_occurred.emit(f"タスク作成エラー: {e}")
                print(f"Error creating task: {e}")

    def select_task(self, task_id: int):
        print(f"Controller: select_task called for task_id {task_id}")
        if task_id is None:
            self.task_detail_updated.emit({})
            return
        try:
            task_orm_obj = self.task_service.get_task_by_id(task_id)
            if task_orm_obj:
                task_detail_dict = self._format_task_details_for_view(task_orm_obj)
                self.task_detail_updated.emit(task_detail_dict)
            else:
                self.error_occurred.emit(f"タスク ID {task_id} が見つかりません。")
                self.task_detail_updated.emit({})
        except Exception as e:
            self.error_occurred.emit(f"タスク詳細の取得エラー: {e}")
            print(f"Error selecting task {task_id}: {e}")
            self.task_detail_updated.emit({})

    def handle_task_completion_change(self, task_id: int, is_completed: bool):
        print(f"Controller: handle_task_completion_change for {task_id}, completed: {is_completed}")
        try:
            task = self.task_service.get_task_by_id(task_id)
            if not task:
                self.error_occurred.emit("タスクが見つかりません。")
                return

            update_params = {'completed': is_completed}
            if is_completed:
                update_params['status'] = "完了"
                if not task.actual_end_date: # Set actual_end_date if not already set
                    update_params['actual_end_date'] = datetime.now()
                if not task.actual_start_date: # Set actual_start_date if not already set and completing
                    update_params['actual_start_date'] = task.start_date or datetime.now()

            else: # Task marked as not completed
                # Revert status from '完了' if it was '完了'
                if task.status == "完了":
                    update_params['status'] = "未着手" # Or a previous status if tracked
                # actual_end_date should be cleared if task is no longer complete
                update_params['actual_end_date'] = None


            updated_task = self.task_service.update_task(task_id, **update_params)

            if updated_task:                # Handle repeating tasks logic from original task_manager.py
                if is_completed and updated_task.repeat:
                    next_due_date = updated_task.get_next_repeat_date()
                    if next_due_date:
                        # Create a new task for the next occurrence
                        self.task_service.create_task(
                            title=updated_task.title,
                            description=updated_task.description,
                            due_date=next_due_date,
                            status='未着手', # New repeat is not started
                            project=updated_task.project,
                            completed=False,
                            repeat=updated_task.repeat, # Keep repeat settings
                            start_date=updated_task.start_date, # Or adjust based on next_due_date
                            estimated_time=updated_task.estimated_time,
                            source=updated_task.source,
                            issue_key=updated_task.issue_key, # This might need careful handling for cloned tasks
                            backlog_project_id=updated_task.backlog_project_id,
                            source_url=updated_task.source_url,
                            reminder_enabled=updated_task.reminder_enabled,
                            reminder_days=updated_task.reminder_days
                        )
                        # Add a comment to the original completed task
                        self.task_service.add_comment_to_task(
                            task_id,
                            f"次回の繰り返しタスクを作成: {next_due_date.strftime('%Y/%m/%d')}"
                        )

                self._apply_filters_and_update_view() # Refresh list based on current filter
                self.select_task(task_id) # Refresh details of the (now completed/uncompleted) task
            else:
                self.error_occurred.emit("タスク完了状態の更新に失敗しました。")
        except Exception as e:
            self.error_occurred.emit(f"タスク完了状態の更新エラー: {e}")
            print(f"Error updating task completion: {e}")
        
    def edit_task_dialog(self, task_id: int):
        print(f"Controller: edit_task_dialog for task_id {task_id}")
        try:
            task_to_edit = self.task_service.get_task_by_id(task_id)
            if not task_to_edit:
                self.error_occurred.emit(f"編集するタスク ID {task_id} が見つかりません。")
                return

            projects = self.task_service.get_all_project_names()
            
            dialog = EditTaskDialog(task=task_to_edit, projects=projects, parent=self.view) # Pass ORM object
            if dialog.exec_() == QDialog.Accepted:
                updated_data = dialog.get_task_data() # Dialog should return all fields
                
                # Prepare data for service update_task method
                params_to_update = {
                    'title': updated_data['title'],
                    'description': updated_data.get('description'),
                    'due_date': self._parse_date(updated_data.get('due_date')),
                    'status': updated_data.get('status'),                    'project': updated_data.get('project') if updated_data.get('project') and updated_data.get('project') != 'なし' else None,
                    'completed': updated_data.get('completed', task_to_edit.completed),
                    'repeat': updated_data.get('repeat'),
                    'start_date': self._parse_date(updated_data.get('start_date')),
                    'estimated_time': float(updated_data.get('estimated_time')) if updated_data.get('estimated_time') else None,'actual_time': float(updated_data.get('actual_time')) if updated_data.get('actual_time') is not None else task_to_edit.actual_time,
                    'actual_start_date': self._parse_date(updated_data.get('actual_start_date')),
                    'actual_end_date': self._parse_date(updated_data.get('actual_end_date')),
                    'reminder_enabled': updated_data.get('reminder_enabled', task_to_edit.reminder_enabled),
                    'reminder_days': int(updated_data.get('reminder_days')) if updated_data.get('reminder_days') else None,
                    # Source, issue_key etc. are usually not editable by user directly in this dialog
                }
                
                updated_task = self.task_service.update_task(task_id, **params_to_update)
                if updated_task:
                    print(f"Task updated: {updated_task.id}")
                    self._apply_filters_and_update_view()
                    self.select_task(task_id)
                    projects = self.task_service.get_all_project_names() # Refresh project list if a project was changed/added
                    self.project_list_updated.emit(projects)
                else:
                    self.error_occurred.emit("タスクの更新に失敗しました。")
            
        except ValueError as ve:
            self.error_occurred.emit(f"タスク編集エラー: 数値入力が無効です - {ve}")
        except Exception as e:
            self.error_occurred.emit(f"タスク編集エラー: {e}")
            print(f"Error editing task {task_id}: {e}")

    def change_task_status_dialog(self, task_id: int):
        print(f"Controller: change_task_status_dialog for task_id {task_id}")
        task = self.task_service.get_task_by_id(task_id)
        if not task:
            self.error_occurred.emit(f"タスク ID {task_id} が見つかりません。")
            return

        # Consistent with original task_manager.py
        statuses = ['未着手', '進行中', '完了', '保留', '遅延']
        current_status_index = statuses.index(task.status) if task.status in statuses else 0
        
        new_status, ok = QInputDialog.getItem(self.view, "タスク状態の変更", "新しい状態を選択:", statuses, current_status_index, False)
        
        if ok and new_status and new_status != task.status:
            try:
                params_to_update = {'status': new_status}
                if new_status == "完了":
                    params_to_update['completed'] = True
                    if not task.actual_end_date:
                         params_to_update['actual_end_date'] = datetime.now()
                    if not task.actual_start_date:
                         params_to_update['actual_start_date'] = task.start_date or datetime.now()
                elif task.completed and new_status != "完了": # If un-completing
                    params_to_update['completed'] = False
                    params_to_update['actual_end_date'] = None


                updated = self.task_service.update_task(task_id, **params_to_update)
                if updated:
                    self._apply_filters_and_update_view()
                    self.select_task(task_id)
                else:
                    self.error_occurred.emit("タスク状態の更新に失敗しました。")
            except Exception as e:
                self.error_occurred.emit(f"タスク状態の更新エラー: {e}")
                print(f"Error changing task status: {e}")

    def delete_task_confirmation(self, task_id: int, task_title:str = None):
        print(f"Controller: delete_task_confirmation for task_id {task_id}")
        if not task_title: # Fetch if not provided (e.g. from context menu)
            task = self.task_service.get_task_by_id(task_id)
            if task: task_title = task.title
            else:
                self.error_occurred.emit(f"削除するタスク ID {task_id} が見つかりません。")
                return

        reply = QMessageBox.question(self.view, 'タスク削除の確認',
                                     f"タスク '{task_title}' (ID: {task_id}) を本当に削除しますか？",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        
        if reply == QMessageBox.Yes:
            try:
                # Check if this project needs to be removed from project list
                task_to_delete = self.task_service.get_task_by_id(task_id)
                project_of_deleted_task = task_to_delete.project if task_to_delete else None

                success = self.task_service.delete_task(task_id)
                if success:
                    print(f"Task {task_id} deleted.")
                    self._apply_filters_and_update_view()
                    self.select_task(None)
                    
                    # Refresh project list if the deleted task was the last one for its project
                    if project_of_deleted_task:
                        remaining_tasks_in_project = self.task_service.get_tasks_by_filter(
                            current_filter="项目",
                            project_name_filter=project_of_deleted_task
                        )
                        if not remaining_tasks_in_project:
                            projects = self.task_service.get_all_project_names()
                            self.project_list_updated.emit(projects)
                else:
                    self.error_occurred.emit(f"タスク ID {task_id} の削除に失敗しました。")
            except Exception as e:
                self.error_occurred.emit(f"タスク削除エラー: {e}")
                print(f"Error deleting task {task_id}: {e}")
        
    def delete_multiple_tasks_confirmation(self, task_ids: list):
        # ... (Implementation similar to existing, ensure project list refresh logic if needed) ...
        print(f"Controller: delete_multiple_tasks_confirmation for {len(task_ids)} tasks")
        if not task_ids:
            return

        reply = QMessageBox.question(self.view, '複数タスク削除の確認',
                                     f"{len(task_ids)} 件のタスクを本当に削除しますか？",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            deleted_count = 0
            errors = []
            projects_affected = set()

            for task_id_val in task_ids: # Renamed task_id to avoid conflict with outer scope if any
                try:
                    task_to_delete = self.task_service.get_task_by_id(task_id_val)
                    if task_to_delete and task_to_delete.project:
                        projects_affected.add(task_to_delete.project)
                    
                    if self.task_service.delete_task(task_id_val):
                        deleted_count += 1
                    else:
                        errors.append(f"ID {task_id_val} の削除に失敗")
                except Exception as e:
                    errors.append(f"ID {task_id_val} 削除中にエラー: {str(e)[:50]}")
            
            print(f"Deleted {deleted_count} tasks. Errors: {len(errors)}")
            if errors:
                self.error_occurred.emit(f"{len(errors)}件のタスク削除でエラー発生。")
            
            self._apply_filters_and_update_view()
            self.select_task(None)

            # Refresh project list if any affected project now has no tasks
            refreshed_projects = False
            if projects_affected: # Only check if there were projects to check
                for proj_name in projects_affected:
                    if proj_name: # Ensure project name is not None
                        remaining = self.task_service.get_tasks_by_filter("项目", proj_name)
                        if not remaining:
                            refreshed_projects = True
                            break
            if refreshed_projects:
                 all_projs = self.task_service.get_all_project_names()
                 self.project_list_updated.emit(all_projs)

    def add_comment_and_save_actuals(self, task_id: int, comment_text: str,
                                     actual_time: float, 
                                     actual_start_qdate: QDate, 
                                     actual_end_qdate: QDate):
        print(f"Controller: add_comment_and_save_actuals for task_id {task_id}")
        if not task_id:
            self.error_occurred.emit("コメントを追加するタスクが選択されていません。")
            return

        task_to_update = self.task_service.get_task_by_id(task_id)
        if not task_to_update:
            self.error_occurred.emit("タスクが見つかりません。")
            return

        try:
            params_to_update = {}
            if actual_time is not None and actual_time >= 0: # Allow 0
                params_to_update['actual_time'] = actual_time
            
            actual_start_dt = self._format_qdate_to_datetime(actual_start_qdate)
            if actual_start_dt:
                params_to_update['actual_start_date'] = actual_start_dt

            actual_end_dt = self._format_qdate_to_datetime(actual_end_qdate)
            if actual_end_dt and task_to_update.completed: # Only save actual_end_date if task is completed
                 params_to_update['actual_end_date'] = actual_end_dt
            elif not task_to_update.completed: # Clear actual_end_date if task is not completed
                 params_to_update['actual_end_date'] = None

            if params_to_update:
                updated_task = self.task_service.update_task(task_id, **params_to_update)
                if not updated_task:
                    self.error_occurred.emit("実績の保存に失敗しました。")
                    # Even if actuals saving failed, proceed to add comment if text is present
            
            comment_added_successfully = False
            if comment_text and comment_text.strip():
                new_comment = self.task_service.add_comment_to_task(task_id, comment_text.strip())
                if new_comment:
                    print(f"Comment added to task {task_id}: {new_comment.id}")
                    comment_added_successfully = True
                else:
                    self.error_occurred.emit("コメントの追加に失敗しました。タスクが存在しないか、他のエラーが発生しました。")
            
            self._apply_filters_and_update_view() 
            self.select_task(task_id)

        except ValueError as ve:
            self.error_occurred.emit(f"実績保存エラー: 数値入力が無効です - {ve}")
            print(f"Error in add_comment_and_save_actuals (ValueError): {ve}")
        except Exception as e:
            self.error_occurred.emit(f"コメントと実績の保存中に予期せぬエラーが発生しました: {e}")
            print(f"Error in add_comment_and_save_actuals (Exception): {e}")

    def edit_comment_dialog(self, task_id: int, comment_id: int):
        print(f"Controller: edit_comment_dialog for task {task_id}, comment {comment_id}")
        try:
            comment_obj = self.task_service.get_comment_by_id(comment_id)
            if not comment_obj or comment_obj.task_id != task_id:
                self.error_occurred.emit(f"編集するコメント ID {comment_id} が見つかりません。")
                return

            new_text, ok = QInputDialog.getMultiLineText(self.view, "コメント編集", "コメント内容を編集:", comment_obj.content)
            
            if ok and new_text.strip() and new_text.strip() != comment_obj.content: # Check if text actually changed
                updated_comment = self.task_service.update_comment(comment_id, new_text.strip())
                if updated_comment:
                    print(f"Comment {comment_id} updated.")
                    self.select_task(task_id) # Refresh detail panel
                else:
                    self.error_occurred.emit("コメントの更新に失敗しました。")
            elif ok and not new_text.strip(): # User tried to save an empty comment
                self.error_occurred.emit("コメント内容は空にできません。")
            # If 'ok' is True but text is unchanged, do nothing. If 'ok' is False, dialog was cancelled.

        except Exception as e:
            self.error_occurred.emit(f"コメント編集エラー: {e}")
            print(f"Error editing comment {comment_id}: {e}")


    def delete_comment_confirmation(self, task_id: int, comment_id: int):
        print(f"Controller: delete_comment_confirmation for task {task_id}, comment {comment_id}")
        reply = QMessageBox.question(self.view, 'コメント削除の確認',
                                     f"コメント ID {comment_id} を本当に削除しますか？",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            try:
                success = self.task_service.delete_comment(comment_id)
                if success:
                    print(f"Comment {comment_id} deleted.")
                    self.select_task(task_id) # Refresh detail panel
                else:
                    self.error_occurred.emit(f"コメント ID {comment_id} の削除に失敗しました。")
            except Exception as e:
                self.error_occurred.emit(f"コメント削除エラー: {e}")
                print(f"Error deleting comment {comment_id}: {e}")
    
    # --- Project List Context Menu Actions ---
    def rename_project(self, old_project_name: str):
        if old_project_name == "なし" or not old_project_name: # Cannot rename "No Project"
            return
        
        new_project_name, ok = QInputDialog.getText(self.view, 'プロジェクト名変更', 
                                                    f"プロジェクト '{old_project_name}' の新しい名前:", 
                                                    text=old_project_name)
        if ok and new_project_name and new_project_name.strip() != old_project_name:
            new_project_name = new_project_name.strip()
            if not new_project_name: # Prevent renaming to empty string
                self.error_occurred.emit("プロジェクト名は空にできません。")
                return

            existing_projects = self.task_service.get_all_project_names()
            if new_project_name in existing_projects:
                self.error_occurred.emit(f"プロジェクト '{new_project_name}' は既に存在します。")
                return

            try:
                tasks_to_update = self.task_service.get_tasks_by_filter("项目", old_project_name)
                updated_count = 0
                for task_item in tasks_to_update:
                    updated = self.task_service.update_task(task_item.id, project=new_project_name)
                    if updated:
                        updated_count +=1
                
                print(f"Renamed project '{old_project_name}' to '{new_project_name}' for {updated_count} tasks.")
                self.load_initial_data() 
                if self.current_active_filter == "项目" and self.current_project_filter_name == old_project_name:
                    self.filter_by_project(new_project_name)

            except Exception as e:
                self.error_occurred.emit(f"プロジェクト名の変更に失敗しました: {e}")

    def delete_project(self, project_name: str):
        if project_name == "なし" or not project_name:
            return

        tasks_in_project = self.task_service.get_tasks_by_filter("项目", project_name)
        
        msg = f"プロジェクト '{project_name}' を削除しますか？"
        if tasks_in_project:
            msg = f"プロジェクト '{project_name}' には {len(tasks_in_project)} 件のタスクがあります。\n" \
                  f"プロジェクトを削除すると、これらのタスクのプロジェクト設定は「なし」になります。\n" \
                  f"続行しますか？"
        
        reply = QMessageBox.question(self.view, 'プロジェクト削除の確認', msg,
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            try:
                updated_count = 0
                for task_item in tasks_in_project:
                    updated = self.task_service.update_task(task_item.id, project=None) # Set project to None
                    if updated:
                        updated_count +=1
                print(f"Removed project '{project_name}' from {updated_count} tasks.")
                self.load_initial_data()
                if self.current_active_filter == "项目" and self.current_project_filter_name == project_name:
                    self.filter_all_tasks() 
            except Exception as e:
                self.error_occurred.emit(f"プロジェクトの削除に失敗しました: {e}")

    # Placeholder for menu actions not yet fully implemented
    def open_backlog_settings(self): self.error_occurred.emit("未実装")
    def open_reminder_settings(self): self.error_occurred.emit("未実装")
    def show_log_dialog(self): self.error_occurred.emit("未実装")
    def show_app_settings_dialog(self): self.error_occurred.emit("未実装")
    def debug_check_reminders(self): self.error_occurred.emit("未実装")
    def show_reminder_status_dialog(self): self.error_occurred.emit("未実装")
    def fetch_backlog_tasks(self): self.error_occurred.emit("未実装")
    def open_daily_report_tool(self): self.error_occurred.emit("未実装")
    def add_project_dialog(self): 
        self.error_occurred.emit("プロジェクトはタスク編集時に新しい名前を指定することで追加されます。")