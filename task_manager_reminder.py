# This file contains the reminder-related methods for the TaskManager class

from PyQt5.QtWidgets import QDialog, QMessageBox
from PyQt5.QtCore import Qt
from ui.dialogs.reminder_dialog import ReminderSettingsDialog
import database.reminder_manager as reminder_manager

def open_reminder_settings(self):
    """リマインダー設定ダイアログを開く"""
    dialog = ReminderSettingsDialog(self)
    if dialog.exec_() == QDialog.Accepted:
        # 設定が更新されたのでリマインダーサービスの設定も更新
        settings = reminder_manager.get_reminder_settings()
        self.reminder_service.update_settings(settings)
        QMessageBox.information(self, "設定保存完了", "リマインダー設定を保存しました。")

def on_reminder_triggered(self, task_id):
    """リマインダーが発火した時の処理"""
    # タスクを見つける
    task = next((task for task in self.tasks if task.db_id == task_id), None)
    if not task:
        return
        
    # Task Managerウィンドウを前面に表示
    self.activateWindow()
    self.raise_()
    
    # オプション: タスクを選択して詳細表示
    for row in range(self.task_list.rowCount()):
        title_item = self.task_list.item(row, 1)
        if title_item and title_item.data(Qt.UserRole) is not None:
            task_index = title_item.data(Qt.UserRole)
            if 0 <= task_index < len(self.tasks) and self.tasks[task_index].db_id == task_id:
                self.task_list.selectRow(row)
                self.display_task_detail(self.tasks[task_index])
                break

def update_reminder_settings(self):
    """タスクリストの更新時にリマインダーサービスも更新する"""
    if hasattr(self, 'reminder_service'):
        self.reminder_service.update_tasks(self.tasks)
    
def cleanup_reminder_service(self):
    """アプリケーション終了時のクリーンアップ"""
    if hasattr(self, 'reminder_service'):
        try:
            # リマインダーサービスのクリーンアップを非ブロッキングで実行
            import threading
            cleanup_thread = threading.Thread(target=self.reminder_service.stop)
            cleanup_thread.daemon = True  # メインスレッドが終了したら強制終了
            cleanup_thread.start()
            # 最大0.5秒まで待機（アプリ終了時のレスポンシビリティを確保）
            cleanup_thread.join(0.5)
            print("リマインダーのクリーンアップを完了しました")
        except Exception as e:
            print(f"リマインダークリーンアップ中にエラーが発生: {str(e)}")
