from PyQt5.QtCore import QObject, pyqtSignal, QDate
from PyQt5.QtWidgets import QInputDialog, QMessageBox, QDialog
from app.core.services.task_service import TaskService # Corrected import
from ui.dialogs.task_dialogs import AddTaskDialog, EditTaskDialog
# from ui.dialogs.setting_dialog import SettingsDialog # Placeholder for future use
# from ui.dialogs.reminder_dialog import ReminderDialog # Placeholder for future use
from datetime import datetime

class MainController(QObject):
    # --- Signals for View Updates ---
    task_list_updated = pyqtSignal(list)        # list of task_data dicts
    project_list_updated = pyqtSignal(list)     # list of project name strings
    task_detail_updated = pyqtSignal(dict)      # dict of a single task's details (task object + comments)
    filter_label_updated = pyqtSignal(str)    # string for the filter label
    error_occurred = pyqtSignal(str)          # string for error messages
    
    # It's generally better to have fewer, more generic signals if possible,
    # or signals that carry enough data for the view to decide what changed.
    # task_created_signal and comment_added_signal can often be handled by
    # emitting task_list_updated or task_detail_updated.

    def __init__(self, view=None): # Pass view if direct interaction is needed (e.g., for dialog parent)
        super().__init__()
        self.task_service = TaskService()
        self.view = view # Store reference to the main window for dialog parenting
        print("MainController initialized")
        self.current_filter_project = None # To keep track of project filter
        self.current_filter_status = None # To keep track of status filter
        self.load_initial_data()

    def _parse_date(self, date_str):
        """Helper to parse date strings from dialogs (YYYY/MM/DD) to datetime objects."""
        if not date_str:
            return None
        try:
            return datetime.strptime(date_str, '%Y/%m/%d')
        except ValueError:
            try:
                return datetime.strptime(date_str, '%Y-%m-%d') # Handle alternative format
            except ValueError:
                self.error_occurred.emit(f"無効な日付形式: {date_str}")
                return None
    
    def _format_task_for_view(self, task_orm_object):
        """Converts a Task ORM object to a dictionary suitable for the view's task list."""
        if not task_orm_object:
            return None
        return {
            'id': task_orm_object.id,
            'title': task_orm_object.title,
            'description': task_orm_object.description,
            'due_date': task_orm_object.due_date.strftime('%Y/%m/%d') if task_orm_object.due_date else None,
            'status': task_orm_object.status,
            'project': getattr(task_orm_object, 'project', None) # Assuming 'project' attribute exists or will be added
            # Add other fields as needed by the view's list display
        }

    def _format_task_details_for_view(self, task_orm_object_with_comments):
        """Converts a Task ORM object (with comments preloaded) to a detailed dictionary for the view."""
        if not task_orm_object_with_comments:
            return None
        
        comments_list = []
        if task_orm_object_with_comments.comments:
            for comment in task_orm_object_with_comments.comments:
                comments_list.append({
                    'id': comment.id,
                    'content': comment.content,
                    'task_id': comment.task_id
                    # Add other comment fields if necessary
                })
        
        return {
            'id': task_orm_object_with_comments.id,
            'title': task_orm_object_with_comments.title,
            'description': task_orm_object_with_comments.description,
            'due_date': task_orm_object_with_comments.due_date.strftime('%Y/%m/%d') if task_orm_object_with_comments.due_date else "N/A",
            'status': task_orm_object_with_comments.status,
            'project': getattr(task_orm_object_with_comments, 'project', "N/A"), # Assuming 'project' attribute
            'comments': comments_list
            # Add other fields like 'estimated_time', 'actual_time' etc. if they exist on the model
        }

    def load_initial_data(self):
        """Loads initial tasks and projects and signals the view."""
        print("Controller: Loading initial data...")
        try:
            all_tasks_orm = self.task_service.get_all_tasks()
            
            tasks_for_view = [self._format_task_for_view(t) for t in all_tasks_orm]
            self.task_list_updated.emit(tasks_for_view)

            # Extract unique project names from tasks
            # This assumes Task model has a 'project' attribute.
            # If not, this part needs adjustment or removal.
            projects = sorted(list(set(getattr(t, 'project', None) for t in all_tasks_orm if getattr(t, 'project', None))))
            self.project_list_updated.emit(projects)
            
            self.filter_label_updated.emit("🗃️ すべてのタスク")
            self.current_filter_project = None
            self.current_filter_status = None

        except Exception as e:
            self.error_occurred.emit(f"初期データの読み込みに失敗しました: {e}")
            print(f"Error loading initial data: {e}")

    # --- Menu Bar Actions ---
    # These methods would typically instantiate and show dialogs.
    # For now, they are placeholders.
    def open_backlog_settings(self):
        print("Controller: open_backlog_settings called")
        # Example:
        # settings_dialog = SettingsDialog(parent=self.view) # Assuming self.view is MainWindow
        # settings_dialog.exec_()
        self.error_occurred.emit("バックログ設定ダイアログはまだ実装されていません。")

    def open_reminder_settings(self):
        print("Controller: open_reminder_settings called")
        # reminder_dialog = ReminderDialog(parent=self.view)
        # reminder_dialog.exec_()
        self.error_occurred.emit("リマインダー設定ダイアログはまだ実装されていません。")

    def show_log_dialog(self):
        print("Controller: show_log_dialog called")
        self.error_occurred.emit("ログダイアログはまだ実装されていません。")

    def show_app_settings_dialog(self):
        print("Controller: show_app_settings_dialog called")
        # app_settings_dialog = SettingsDialog(parent=self.view) # Or a more general settings dialog
        # app_settings_dialog.exec_()
        self.error_occurred.emit("アプリケーション設定ダイアログはまだ実装されていません。")
        
    def debug_check_reminders(self):
        print("Controller: debug_check_reminders called")
        self.error_occurred.emit("リマインダーチェックはまだ実装されていません。")

    def show_reminder_status_dialog(self):
        print("Controller: show_reminder_status_dialog called")
        self.error_occurred.emit("リマインダーステータスダイアログはまだ実装されていません。")


    # --- Navigation Bar Actions ---
    def _apply_filters_and_update_view(self, filter_label: str):
        try:
            tasks_orm = self.task_service.get_all_tasks(
                project=self.current_filter_project,
                status=self.current_filter_status
                # Add date filters if needed for "Today"
            )
            tasks_for_view = [self._format_task_for_view(t) for t in tasks_orm]
            self.task_list_updated.emit(tasks_for_view)
            self.filter_label_updated.emit(filter_label)
        except Exception as e:
            self.error_occurred.emit(f"タスクのフィルタリング中にエラーが発生しました: {e}")
            print(f"Error applying filters: {e}")

    def filter_today_tasks(self):
        print("Controller: filter_today_tasks called")
        # This requires date filtering in service or client-side logic
        # For now, let's assume service layer handles 'today' if status is set appropriately
        # Or, we'd need to pass today's date to get_all_tasks
        # self.current_filter_project = None
        # self.current_filter_status = None # Or a specific status for today's tasks
        # self._apply_filters_and_update_view("🗓️ 今日のタスク")
        self.error_occurred.emit("「今日のタスク」フィルターはまだ完全には実装されていません。")
        # As a fallback, show all tasks
        self.filter_all_tasks()


    def filter_all_tasks(self):
        print("Controller: filter_all_tasks called")
        self.current_filter_project = None
        self.current_filter_status = None
        self._apply_filters_and_update_view("🗃️ すべてのタスク")

    def filter_incomplete_tasks(self):
        print("Controller: filter_incomplete_tasks called")
        self.current_filter_project = None
        # Assuming 'Pending' and 'In Progress' are incomplete statuses
        # This might need adjustment based on actual status values used.
        # For simplicity, we'll filter for 'Pending'. A more robust solution
        # would involve a list of incomplete statuses.
        self.current_filter_status = "未着手" # Or a list like ['未着手', '進行中']
        self._apply_filters_and_update_view("🏃 未完了タスク")
        # To truly get all *incomplete*, the service method might need to support excluding '完了'
        # For now, we'll show '未着手'. If you want to show multiple, the service or this controller needs adjustment.
        # Example for multiple:
        # try:
        #     pending_tasks = self.task_service.get_all_tasks(status="未着手", project=self.current_filter_project)
        #     in_progress_tasks = self.task_service.get_all_tasks(status="進行中", project=self.current_filter_project)
        #     tasks_orm = pending_tasks + in_progress_tasks
        #     tasks_for_view = [self._format_task_for_view(t) for t in tasks_orm]
        #     self.task_list_updated.emit(tasks_for_view)
        #     self.filter_label_updated.emit("🏃 未完了タスク")
        # except Exception as e:
        #     self.error_occurred.emit(f"未完了タスクのフィルタリング中にエラー: {e}")


    def filter_completed_tasks(self):
        print("Controller: filter_completed_tasks called")
        self.current_filter_project = None
        self.current_filter_status = "完了"
        self._apply_filters_and_update_view("✅ 完了したタスク")

    def fetch_backlog_tasks(self): # Assuming this is for an external service like Backlog
        print("Controller: fetch_backlog_tasks called")
        # This would involve calling a service method to sync with an external API
        # e.g., self.task_service.sync_with_external_backlog()
        self.error_occurred.emit("Backlogタスクの取得機能はまだ実装されていません。")
        # self.load_initial_data() # Refresh all data after sync

    def filter_by_project(self, project_name):
        print(f"Controller: filter_by_project called for {project_name}")
        if project_name == "すべてのプロジェクト" or project_name == "なし" or not project_name: # Handle "All Projects" or similar
            self.current_filter_project = None
            label = "🗃️ すべてのタスク" if self.current_filter_status is None else f"ステータス: {self.current_filter_status}"
        else:
            self.current_filter_project = project_name
            label = f"📂 プロジェクト: {project_name}"
            if self.current_filter_status:
                label += f" ({self.current_filter_status})"

        self._apply_filters_and_update_view(label)

    # Project management dialogs - assuming project is a string attribute of Task for now
    # If projects were separate entities, these would interact with a ProjectService
    def add_project_dialog(self):
        print("Controller: add_project_dialog called")
        # This is tricky if projects are just attributes of tasks.
        # Adding a "project" this way doesn't create a persistent project entity.
        # It would typically be used to add a new project name to the dropdown
        # when creating/editing a task.
        # For now, we'll assume this is about adding a new task to a new project name.
        # The project list in the view should be dynamically populated from existing tasks.
        text, ok = QInputDialog.getText(self.view, 'プロジェクト追加', '新しいプロジェクト名を入力してください:')
        if ok and text:
            # In a system with managed projects, you'd call:
            # self.project_service.create_project(text)
            # self.load_initial_data() # To refresh project list
            print(f"プロジェクト '{text}' が入力されました。タスク作成時にこの名前を使用できます。")
            # To actually make this useful, the AddTaskDialog should probably get an updated list of projects.
            # Or, the project list is purely derived from tasks.
            self.error_occurred.emit("プロジェクトはタスク作成時に指定/作成されます。")

    def rename_project_dialog(self, old_project_name):
        print(f"Controller: rename_project_dialog for {old_project_name}")
        # This would require updating all tasks associated with old_project_name.
        # new_project_name, ok = QInputDialog.getText(self.view, 'プロジェクト名変更', f"'{old_project_name}' の新しい名前:", QLineEdit.Normal, old_project_name)
        # if ok and new_project_name and new_project_name != old_project_name:
        #     try:
        #         # self.task_service.rename_project_for_tasks(old_project_name, new_project_name) # Needs service method
        #         self.load_initial_data() # Refresh projects and tasks
        #         print(f"Project '{old_project_name}' renamed to '{new_project_name}' for all associated tasks.")
        #     except Exception as e:
        #         self.error_occurred.emit(f"プロジェクト名の変更に失敗しました: {e}")
        self.error_occurred.emit("プロジェクト名の変更はまだ実装されていません（タスクのプロジェクト属性を一括更新する必要があります）。")


    def delete_project_confirmation(self, project_name):
        print(f"Controller: delete_project_confirmation for {project_name}")
        # This would mean deleting all tasks under this project or unsetting their project.
        # reply = QMessageBox.question(self.view, 'プロジェクト削除の確認',
        #                              f"プロジェクト '{project_name}' と関連するすべてのタスクを削除しますか？"
        #                              f"\n（またはタスクのプロジェクト属性を未設定にしますか？）",
        #                              QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.Cancel)
        # if reply == QMessageBox.Yes:
        #     try:
        #         # self.task_service.delete_tasks_by_project(project_name) # Needs service method
        #         # Or: self.task_service.unset_project_for_tasks(project_name)
        #         self.load_initial_data() # Refresh
        #         print(f"Tasks for project '{project_name}' deleted/updated.")
        #     except Exception as e:
        #         self.error_occurred.emit(f"プロジェクトタスクの削除に失敗しました: {e}")
        self.error_occurred.emit("プロジェクトの削除はまだ実装されていません（関連タスクの処理方法を定義する必要があります）。")


    def open_daily_report_tool(self):
        print("Controller: open_daily_report_tool called")
        # This would require the BacklogDailyReportApp and potentially passing selected tasks
        self.error_occurred.emit("日報ツールはまだ実装されていません。")


    # --- Task List / Middle Panel Actions ---
    def add_task_dialog(self):
        print("Controller: add_task_dialog called")
        # projects = self.task_service.get_all_projects() # Assuming service method to get unique project names
        # For now, pass an empty list or derive from current tasks if needed by dialog
        projects_from_tasks = sorted(list(set(getattr(t, 'project', None) for t in self.task_service.get_all_tasks() if getattr(t, 'project', None))))

        dialog = AddTaskDialog(projects=projects_from_tasks, parent=self.view)
        if dialog.exec_() == QDialog.Accepted:
            task_data = dialog.get_task_data()
            try:
                due_date_obj = self._parse_date(task_data.get('due_date'))
                # start_date_obj = self._parse_date(task_data.get('start_date')) # If used

                new_task = self.task_service.create_task(
                    title=task_data['title'],
                    description=task_data.get('description'),
                    due_date=due_date_obj,
                    status=task_data.get('status', '未着手'),
                    project=task_data.get('project') if task_data.get('project') != 'なし' else None
                    # Add other fields like 'estimated_time', 'repeat' if model supports them
                )
                if new_task:
                    print(f"Task created: {new_task.id} - {new_task.title}")
                    self.load_initial_data() # Refresh task list and potentially project list
                    # Optionally, select the new task
                    # self.select_task(new_task.id)
                else:
                    self.error_occurred.emit("タスクの作成に失敗しました。")
            except Exception as e:
                self.error_occurred.emit(f"タスク作成エラー: {e}")
                print(f"Error creating task: {e}")

    def select_task(self, task_id: int):
        print(f"Controller: select_task called for task_id {task_id}")
        if task_id is None:
            self.task_detail_updated.emit({}) # Emit empty dict to clear details
            return
        try:
            task_orm_obj = self.task_service.get_task_by_id(task_id) # Service should load comments
            if task_orm_obj:
                task_detail_dict = self._format_task_details_for_view(task_orm_obj)
                self.task_detail_updated.emit(task_detail_dict)
            else:
                self.error_occurred.emit(f"タスク ID {task_id} が見つかりません。")
                self.task_detail_updated.emit({}) # Clear details
        except Exception as e:
            self.error_occurred.emit(f"タスク詳細の取得エラー: {e}")
            print(f"Error selecting task {task_id}: {e}")
            self.task_detail_updated.emit({})


    def handle_task_completion_change(self, task_id: int, is_completed: bool):
        print(f"Controller: handle_task_completion_change for {task_id}, completed: {is_completed}")
        try:
            new_status = "完了" if is_completed else "未着手" # Or "進行中" if that's the non-complete default
            updated_task = self.task_service.update_task_status(task_id, new_status)
            if updated_task:
                self.load_initial_data() # Refresh list
                # If the updated task was selected, refresh its details too
                # current_selected_id = self.view.get_current_selected_task_id() # View needs this method
                # if current_selected_id == task_id:
                #    self.select_task(task_id)
            else:
                self.error_occurred.emit("タスク完了状態の更新に失敗しました。")
        except Exception as e:
            self.error_occurred.emit(f"タスク完了状態の更新エラー: {e}")
            print(f"Error updating task completion: {e}")
        
    def edit_task_dialog(self, task_id: int):
        print(f"Controller: edit_task_dialog for task_id {task_id}")
        try:
            task_to_edit = self.task_service.get_task_by_id(task_id) # Get ORM object
            if not task_to_edit:
                self.error_occurred.emit(f"編集するタスク ID {task_id} が見つかりません。")
                return

            projects_from_tasks = sorted(list(set(getattr(t, 'project', None) for t in self.task_service.get_all_tasks() if getattr(t, 'project', None))))
            
            # The EditTaskDialog expects a task object that has attributes like task.title, task.due_date (as datetime if possible)
            # We need to ensure the object passed to EditTaskDialog is compatible.
            # The dialog's fill_task_data seems to handle string/datetime for dates.
            
            dialog = EditTaskDialog(task=task_to_edit, projects=projects_from_tasks, parent=self.view)
            if dialog.exec_() == QDialog.Accepted:
                updated_data = dialog.get_task_data()
                
                due_date_obj = self._parse_date(updated_data.get('due_date'))
                # start_date_obj = self._parse_date(updated_data.get('start_date'))

                updated_task = self.task_service.update_task(
                    task_id=task_id,
                    title=updated_data['title'],
                    description=updated_data.get('description'),
                    due_date=due_date_obj,
                    status=updated_data.get('status'),
                    project=updated_data.get('project') if updated_data.get('project') != 'なし' else None
                    # Add other fields
                )
                if updated_task:
                    print(f"Task updated: {updated_task.id}")
                    self.load_initial_data() # Refresh list
                    self.select_task(task_id) # Refresh details panel
                else:
                    self.error_occurred.emit("タスクの更新に失敗しました。")
            
        except Exception as e:
            self.error_occurred.emit(f"タスク編集エラー: {e}")
            print(f"Error editing task {task_id}: {e}")

    def change_task_status_dialog(self, task_id: int):
        print(f"Controller: change_task_status_dialog for task_id {task_id}")
        task = self.task_service.get_task_by_id(task_id)
        if not task:
            self.error_occurred.emit(f"タスク ID {task_id} が見つかりません。")
            return

        statuses = ["未着手", "進行中", "完了", "保留", "キャンセル"] # Example statuses
        current_status_index = statuses.index(task.status) if task.status in statuses else 0
        
        new_status, ok = QInputDialog.getItem(self.view, "タスク状態の変更", "新しい状態を選択:", statuses, current_status_index, False)
        
        if ok and new_status and new_status != task.status:
            try:
                updated = self.task_service.update_task_status(task_id, new_status)
                if updated:
                    self.load_initial_data()
                    self.select_task(task_id) # Refresh details
                else:
                    self.error_occurred.emit("タスク状態の更新に失敗しました。")
            except Exception as e:
                self.error_occurred.emit(f"タスク状態の更新エラー: {e}")
                print(f"Error changing task status: {e}")


    def delete_task_confirmation(self, task_id: int, task_title:str = None):
        print(f"Controller: delete_task_confirmation for task_id {task_id}")
        if not task_title:
            task = self.task_service.get_task_by_id(task_id)
            if task:
                task_title = task.title
            else:
                self.error_occurred.emit(f"削除するタSK ID {task_id} が見つかりません。")
                return

        reply = QMessageBox.question(self.view, 'タスク削除の確認',
                                     f"タスク '{task_title}' (ID: {task_id}) を本当に削除しますか？"
                                     "\nこの操作は元に戻せません。",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        
        if reply == QMessageBox.Yes:
            try:
                success = self.task_service.delete_task(task_id)
                if success:
                    print(f"Task {task_id} deleted.")
                    self.load_initial_data()
                    self.select_task(None) # Clear detail panel as the selected task is gone
                else:
                    self.error_occurred.emit(f"タスク ID {task_id} の削除に失敗しました。")
            except Exception as e:
                self.error_occurred.emit(f"タスク削除エラー: {e}")
                print(f"Error deleting task {task_id}: {e}")
        
    def delete_multiple_tasks_confirmation(self, task_ids: list):
        print(f"Controller: delete_multiple_tasks_confirmation for {len(task_ids)} tasks")
        if not task_ids:
            return

        reply = QMessageBox.question(self.view, '複数タスク削除の確認',
                                     f"{len(task_ids)} 件のタスクを本当に削除しますか？"
                                     "\nこの操作は元に戻せません。",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            deleted_count = 0
            errors = []
            for task_id in task_ids:
                try:
                    if self.task_service.delete_task(task_id):
                        deleted_count += 1
                    else:
                        errors.append(f"ID {task_id} の削除に失敗")
                except Exception as e:
                    errors.append(f"ID {task_id} 削除中にエラー: {str(e)[:50]}") # Keep error message brief
            
            print(f"Deleted {deleted_count} tasks. Errors: {len(errors)}")
            if errors:
                self.error_occurred.emit(f"{len(errors)}件のタスク削除でエラー発生。詳細はログを確認してください。")
            
            self.load_initial_data()
            self.select_task(None) # Clear details

    # --- Detail Panel / Comment Actions ---
    # Simplified: add_comment. Original had actuals, which are not in current models.
    def add_comment(self, task_id: int, comment_text: str):
        print(f"Controller: add_comment for task_id {task_id}")
        if not task_id or not comment_text.strip():
            self.error_occurred.emit("コメントを追加するには、タスクIDとコメント内容が必要です。")
            return

        try:
            new_comment = self.task_service.add_comment_to_task(task_id, comment_text)
            if new_comment:
                print(f"Comment added to task {task_id}: {new_comment.id}")
                self.select_task(task_id) # Refresh detail panel to show new comment
            else:
                self.error_occurred.emit("コメントの追加に失敗しました。タスクが存在しない可能性があります。")
        except Exception as e:
            self.error_occurred.emit(f"コメント追加エラー: {e}")
            print(f"Error adding comment to task {task_id}: {e}")

    def edit_comment_dialog(self, task_id: int, comment_id: int):
        print(f"Controller: edit_comment_dialog for task {task_id}, comment {comment_id}")
        try:
            comment_obj = self.task_service.get_comment_by_id(comment_id)
            if not comment_obj:
                self.error_occurred.emit(f"編集するコメント ID {comment_id} が見つかりません。")
                return

            new_text, ok = QInputDialog.getMultiLineText(self.view, "コメント編集", "コメント内容を編集:", comment_obj.content)
            
            if ok and new_text.strip() and new_text.strip() != comment_obj.content:
                updated_comment = self.task_service.update_comment(comment_id, new_text.strip())
                if updated_comment:
                    print(f"Comment {comment_id} updated.")
                    self.select_task(task_id) # Refresh detail panel
                else:
                    self.error_occurred.emit("コメントの更新に失敗しました。")
            elif ok and not new_text.strip():
                self.error_occurred.emit("コメント内容は空にできません。")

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

    # --- Legacy methods review ---
    # The original create_task and add_comment methods are now effectively replaced by
    # add_task_dialog and the new add_comment (which was simplified from add_comment_and_save_actuals).
    # Keeping them might cause confusion. It's better to remove them if their functionality
    # is fully covered by the new dialog-driven and service-oriented methods.
    # For now, I will leave them commented out or remove them if confident.
    # Let's remove them to avoid confusion, as their logic is now in the dialog methods.

    # def create_task(self, title, description, due_date): ...
    # def add_comment(self, task_id, content): ... (this name is reused, but the old one was different)