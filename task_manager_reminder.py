# This file contains the reminder-related methods for the TaskManager class

from PyQt5.QtWidgets import QDialog, QMessageBox
from PyQt5.QtCore import Qt
from ui.dialogs.reminder_dialog import ReminderSettingsDialog
import database.reminder_manager as reminder_manager
from datetime import datetime
from services.reminder_service import load_custom_reminder_settings, update_reminder_service_settings

def open_reminder_settings(self):
    """リマインダー設定ダイアログを開く"""
    dialog = ReminderSettingsDialog(self)
    if dialog.exec_() == QDialog.Accepted:
        # 設定が更新されたのでリマインダーサービスの設定も更新
        settings = reminder_manager.get_reminder_settings()
        global_settings = self.reminder_service.settings.__class__(
            enabled=settings['enabled'],
            default_timing=settings['default_timing'],
            custom_timing=load_custom_reminder_settings(self.tasks)
        )
        self.reminder_service.update_settings(global_settings)
        QMessageBox.information(self, "設定保存完了", "リマインダー設定を保存しました。")

def validate_and_prepare_tasks_for_reminder(self):
    """リマインダー用にタスクを検証し準備する"""
    if not hasattr(self, 'tasks') or not self.tasks:
        print("警告: タスクがロードされていません")
        return False
    
    valid_tasks = 0
    for task in self.tasks:
        if task.due_date:
            # 日付が文字列の場合はdatetimeに変換
            if isinstance(task.due_date, str):
                try:
                    task.due_date = datetime.strptime(task.due_date, '%Y/%m/%d')
                    valid_tasks += 1
                except ValueError:
                    try:
                        task.due_date = datetime.strptime(task.due_date, '%Y-%m-%d')
                        valid_tasks += 1
                    except ValueError:
                        print(f"警告: タスク '{task.title}' の期限日 '{task.due_date}' を解析できませんでした。")
            else:
                valid_tasks += 1
    
    print(f"リマインダー有効なタスク: {valid_tasks}/{len(self.tasks)}")
    return valid_tasks > 0

def on_reminder_triggered(self, task_id):
    """リマインダーが発火した時の処理"""
    # タスクを見つける
    task = next((task for task in self.tasks if task.db_id == task_id), None)
    if not task:
        print(f"警告: ID {task_id} のタスクが見つかりませんでした。")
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
        print(f"リマインダーサービスにタスクを更新: {len(self.tasks)}件")
        self.validate_and_prepare_tasks_for_reminder()
        # タスク固有のリマインダー設定も更新する
        update_reminder_service_settings(self.reminder_service, self.tasks)
        # タスクリスト自体も更新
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
            
def debug_reminder_check(self):
    """デバッグ用：リマインダーチェックを手動で実行する"""
    if not hasattr(self, 'reminder_service') or not self.reminder_service.thread:
        QMessageBox.warning(self, "エラー", "リマインダーサービスが初期化されていません")
        return
          # タスク固有のリマインダー設定を読み込む
    from services.reminder_service import load_custom_reminder_settings
    custom_settings = load_custom_reminder_settings(self.tasks)
    
    # メッセージを表示
    msg = f"リマインダーチェックを実行します\n\n"
    msg += f"タスク数: {len(self.tasks)}件\n"
    msg += f"有効なタスク数: {sum(1 for t in self.tasks if not t.completed and t.due_date)}件\n"
    msg += f"リマインド設定: {'有効' if self.reminder_service.settings.enabled else '無効'}\n"
    msg += f"デフォルト通知時間: {self.reminder_service.settings.default_timing}日前\n"
    msg += f"カスタム設定数: {len(custom_settings)}件\n\n"
    
    # カスタム設定の詳細を表示
    if custom_settings:
        msg += "カスタムリマインド設定の詳細:\n"
        for task_id, days in custom_settings.items():
            task = next((t for t in self.tasks if hasattr(t, 'db_id') and t.db_id == task_id), None)
            task_title = task.title if task else f"不明なタスク(ID: {task_id})"
            msg += f"- {task_title}: {days}日前\n"
    
    # 確認ダイアログ
    reply = QMessageBox.question(
        self,
        "リマインダーチェック",
        f"{msg}\nチェックを実行しますか？",
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.Yes
    )
    
    if reply == QMessageBox.Yes:
        # リマインダーチェックを実行
        self.reminder_service.thread.check_reminders()
        QMessageBox.information(self, "リマインダーチェック", "リマインダーチェックを実行しました")
        
def show_reminder_status(self):
    """リマインダーの現在の状態を表示する"""
    if not hasattr(self, 'reminder_service'):
        QMessageBox.warning(self, "エラー", "リマインダーサービスが初期化されていません")
        return
        
    # 状態を収集
    is_running = (hasattr(self.reminder_service, 'thread') and 
                  self.reminder_service.thread is not None and 
                  self.reminder_service.thread.isRunning())
    
    # メッセージを作成
    msg = "リマインダーサービスの状態:\n\n"
    msg += f"サービス状態: {'実行中' if is_running else '停止中'}\n"
    msg += f"有効/無効: {'有効' if self.reminder_service.settings.enabled else '無効'}\n"
    msg += f"デフォルト通知時間: {self.reminder_service.settings.default_timing}日前\n"
    
    # カスタム設定の数を表示
    custom_count = len(self.reminder_service.settings.custom_timing or {})
    msg += f"カスタム設定数: {custom_count}件\n\n"
    
    # 今日と明日のリマインド対象のタスクを探す
    from datetime import datetime, timedelta
    now = datetime.now()
    tomorrow = now + timedelta(days=1)
    
    possible_reminders = []
    for task in self.tasks:
        if task.completed or not task.due_date:
            continue
            
        # due_dateが文字列の場合は変換
        due_date = task.due_date
        if isinstance(due_date, str):
            try:
                due_date = datetime.strptime(due_date, '%Y/%m/%d')
            except ValueError:
                try:
                    due_date = datetime.strptime(due_date, '%Y-%m-%d')
                except ValueError:
                    continue
                    
        # リマインド日を計算
        days = self.reminder_service.settings.custom_timing.get(
            task.db_id, self.reminder_service.settings.default_timing)
        reminder_date = due_date - timedelta(days=days)
        
        # 今日または明日にリマインドが予定されていれば表示
        if reminder_date.date() == now.date() or reminder_date.date() == tomorrow.date():
            possible_reminders.append({
                'title': task.title,
                'due_date': due_date.date(),
                'reminder_date': reminder_date.date(),
                'days_before': days
            })
    
    # リマインド対象のタスクを表示
    if possible_reminders:
        msg += "今日または明日のリマインド対象タスク:\n"
        for r in possible_reminders:
            msg += f"- {r['title']} (期限: {r['due_date']}, リマインド: {r['reminder_date']}, {r['days_before']}日前)\n"
    else:
        msg += "今日または明日のリマインド対象タスクはありません。\n"
        
    # メッセージボックスで表示
    QMessageBox.information(self, "リマインダー状態", msg)

def debug_reminder_check(self):
    """デバッグ用にリマインダーチェックを手動で実行する"""
    import logging
    
    if not hasattr(self, 'reminder_service') or not self.reminder_service:
        logging.warning("リマインダーサービスが初期化されていません")
        return
    
    if not hasattr(self.reminder_service, 'thread') or not self.reminder_service.thread:
        logging.warning("リマインダースレッドが初期化されていません")
        return
    
    logging.info("手動でリマインダーチェックを実行します")
    
    # タスク情報のログ出力
    valid_tasks = 0
    valid_dates = 0
    for task in self.tasks:
        if not task.completed:
            valid_tasks += 1
            if task.due_date:
                valid_dates += 1
                logging.debug(f"タスク: {task.title}, 完了状態: {task.completed}, 期限日: {task.due_date}")
    
    logging.info(f"未完了タスク: {valid_tasks}件, 期限日あり: {valid_dates}件")
    
    # リマインダー設定の確認
    logging.info(f"リマインダー設定: enabled={self.reminder_service.settings.enabled}, default_timing={self.reminder_service.settings.default_timing}")
    
    # 手動でチェックを実行
    self.reminder_service.thread.check_reminders()
