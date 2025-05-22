import time
import threading
import logging
from datetime import datetime, timedelta
from winotify import Notification, audio
from PyQt5.QtCore import QThread, pyqtSignal
import os

class ReminderSettings:
    """リマインダー設定を格納するクラス"""
    def __init__(self, enabled=True, default_timing=0, custom_timing=None):
        """
        Args:
            enabled (bool): リマインダー機能が有効かどうか
            default_timing (int): デフォルトのリマインド時間（日前）
            custom_timing (dict): タスクごとのカスタムリマインド時間 {task_id: days}
        """
        self.enabled = enabled
        self.default_timing = default_timing  # 日単位
        self.custom_timing = custom_timing or {}  # タスクIDをキーとするdict
        
    def get_reminder_time(self, task_id, due_date):
        """タスクのリマインダー通知時間を計算する
        
        Args:
            task_id (int): タスクID
            due_date (datetime): タスクの期限日時
            
        Returns:
            datetime: リマインダー通知を行う日時
        """
        if not due_date:
            return None
            
        # タスク固有の設定があればそれを使う、なければデフォルト値を使う
        days = self.custom_timing.get(task_id, self.default_timing)
        
        # 期限の days 日前の日付を計算
        reminder_date = due_date - timedelta(days=days)
        
        # 日付のみを取り出し、その日の朝9時に設定（通知時刻を固定）
        return datetime.combine(reminder_date.date(), datetime.strptime('09:00', '%H:%M').time())


class ReminderThread(QThread):
    """リマインダー処理を行うスレッド"""
    reminder_triggered = pyqtSignal(int)  # タスクIDを送信するシグナル
    
    def __init__(self, tasks, settings):
        """
        Args:
            tasks (list): タスクのリスト
            settings (ReminderSettings): リマインダー設定
        """
        super().__init__()
        self.tasks = tasks
        self.settings = settings
        self.running = True
        self.lock = threading.Lock()
        self.app_icon_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 
                                          "resources", "app_icon.png")
        
    def update_tasks(self, tasks):
        """タスクリストを更新する"""
        with self.lock:
            self.tasks = tasks
            
    def update_settings(self, settings):
        """設定を更新する"""
        with self.lock:
            self.settings = settings
    def stop(self):
        """スレッドを停止する"""
        self.running = False
        # wait()はブロッキング処理のためquitを使用し、タイムアウトを設定
        self.quit()
        self.wait(1000)  # 最大1秒待機
        
    def run(self):
        """リマインダーチェックのメインループ"""
        while self.running:
            try:
                self.check_reminders()
                # スリープを小さい単位に分割して終了チェックを頻繁に行う
                for _ in range(30):
                    if not self.running:
                        return
                    time.sleep(1)  # 1秒ずつスリープ
            except Exception as e:
                logging.error(f"リマインダーチェック中にエラーが発生しました: {str(e)}")
                # スリープを小さい単位に分割して終了チェックを頻繁に行う
                for _ in range(10):
                    if not self.running:
                        return
                    time.sleep(1)  # 1秒ずつスリープ
    
    def check_reminders(self):
        """リマインダーの条件を満たすタスクをチェックする"""
        if not self.settings.enabled:
            return
            
        now = datetime.now()
        
        with self.lock:
            for task in self.tasks:
                # 完了済みタスクはスキップ
                if task.completed:
                    continue
                    
                # 期限日がないタスクはスキップ
                if not task.due_date:
                    continue
                
                # due_dateが文字列の場合は日時型に変換
                due_date = task.due_date
                if isinstance(due_date, str):
                    try:
                        due_date = datetime.strptime(due_date, '%Y/%m/%d')
                    except ValueError:
                        try:
                            due_date = datetime.strptime(due_date, '%Y-%m-%d')
                        except ValueError:
                            continue  # 変換できない場合はスキップ
                
                # 日付型の場合は時刻情報を追加（その日の24時として扱う）
                if hasattr(due_date, 'date') and not hasattr(due_date, 'hour'):
                    due_date = datetime.combine(due_date.date(), datetime.max.time())
                
                # リマインド時間の計算
                reminder_time = self.settings.get_reminder_time(task.db_id, due_date)
                if not reminder_time:
                    continue
                  # 日付が一致する場合にリマインド（同じ日であればいつでも通知）
                if now.date() == reminder_time.date():
                    self.send_notification(task)
                    self.reminder_triggered.emit(task.db_id)
    
    def send_notification(self, task):
        """Windows通知を送信する"""
        try:
            icon_path = self.app_icon_path if os.path.exists(self.app_icon_path) else None
            
            toast = Notification(
                app_id="タスク管理ツール",
                title=f"タスクリマインダー: {task.title}",
                msg=f"期限: {task.due_date.strftime('%Y/%m/%d') if hasattr(task.due_date, 'strftime') else str(task.due_date)}",
                icon=icon_path
            )
            
            # 通知音を設定
            toast.set_audio(audio.Default, loop=False)
            
            # 通知を表示
            toast.show()
            
            logging.info(f"タスクID {task.db_id} '{task.title}' のリマインダー通知を送信しました")
        except Exception as e:
            logging.error(f"通知の送信に失敗しました: {str(e)}")


class ReminderService:
    """リマインダーサービス - タスク管理ツールとリマインダースレッドの間のインターフェース"""
    
    def __init__(self, tasks=None):
        """
        Args:
            tasks (list, optional): 初期タスクリスト
        """
        self.settings = ReminderSettings()
        self.tasks = tasks or []
        self.thread = None
    def start(self):
        """リマインダーサービスを開始する"""
        if self.thread and self.thread.isRunning():
            return
            
        self.thread = ReminderThread(self.tasks, self.settings)
        self.thread.start()
        logging.info("リマインダーサービスを開始しました")
        
    def stop(self):
        """リマインダーサービスを停止する"""
        if self.thread and self.thread.isRunning():
            try:
                self.thread.stop()
                logging.info("リマインダーサービスを停止しました")
            except Exception as e:
                logging.error(f"リマインダーサービスの停止中にエラーが発生しました: {str(e)}")
                # スレッドが応答しない場合は強制終了
                self.thread.terminate()
                logging.info("リマインダーサービスを強制停止しました")
        
    def update_tasks(self, tasks):
        """タスクリストを更新する"""
        self.tasks = tasks
        if self.thread and self.thread.isRunning():
            self.thread.update_tasks(tasks)
        
    def update_settings(self, settings):
        """設定を更新する"""
        self.settings = settings
        if self.thread and self.thread.isRunning():
            self.thread.update_settings(settings)
    
    def connect_reminder_signal(self, slot):
        """リマインダーシグナルにスロットを接続する"""
        if self.thread:
            self.thread.reminder_triggered.connect(slot)
