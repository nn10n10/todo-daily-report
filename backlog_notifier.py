import requests
import json
import time
import logging
from pathlib import Path
import os
from winotify import Notification, audio
import importlib.util

# ログ設定
log_file_path = Path('backlog_notifications.log')
logger = logging.getLogger()
logger.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

# ファイルハンドラーが既に存在するか確認
file_handler_exists = False
for handler in logger.handlers:
    if isinstance(handler, logging.FileHandler) and handler.baseFilename == str(log_file_path.resolve()):
        file_handler_exists = True
        break

if not file_handler_exists:
    file_handler = logging.FileHandler(log_file_path, encoding='utf-8')
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

stream_handler = logging.StreamHandler()
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

# 設定読み込み
try:
    # setting.pyモジュールをインポート
    spec = importlib.util.spec_from_file_location("setting", "./config/settings.py")
    setting = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(setting)
    
    # 設定取得
    BACKLOG_CREDENTIALS = setting.BACKLOG_CREDENTIALS
    
    if not BACKLOG_CREDENTIALS:
        raise ValueError("BACKLOG_CREDENTIALSは空にできません")
    
    # setting.pyからCHECK_INTERVALを取得（存在する場合）
    CHECK_INTERVAL = getattr(setting, 'CHECK_INTERVAL', 300)  # デフォルトは300秒
        
except Exception as e:
    logging.error(f"setting.pyの読み込みに失敗しました: {str(e)}")
    exit(1)

if os.name == 'nt':  # Windows
    import ctypes
    ctypes.windll.kernel32.SetConsoleTitleW('Backlog通知監視')

class BacklogNotifier:
    def __init__(self, credential):
        self.name = credential.get('name', 'Unknown')
        self.base_url = credential.get('base_url', '')
        self.api_key = credential.get('api_key', '')
        self.disabled = credential.get('disabled', False)
        self.last_notification_file = Path(f'last_notification_{self.name}.json')
        
        # 必須設定の検証
        if not self.base_url or not self.api_key:
            logging.error(f"{self.name} - 必須設定が不足しています (base_url または api_key)")
            self.disabled = True

    def get_notifications(self):
        """Backlogの通知を取得"""
        if self.disabled:
            return None
            
        # base_urlからAPI URLを構築
        # URL末尾のスラッシュを削除（存在する場合）
        base_url = self.base_url.rstrip('/')
        url = f"{base_url}/api/v2/notifications"
        
        params = {
            'apiKey': self.api_key,
            'count': 10
        }

        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()  # エラーリクエスト(4xxまたは5xx)の場合、HTTPErrorを発生させる
            return response.json()
        except requests.exceptions.RequestException as e:
            logging.error(f"{self.name} - リクエスト失敗: {e}")
            return None
        except json.JSONDecodeError as e:
            logging.error(f"{self.name} - JSON解析失敗: {e}")
            return None

    def save_last_notification(self, notification):
        """最後の通知IDを保存"""
        if not notification or 'id' not in notification:
            logging.error(f"{self.name} - 通知を保存できません: 通知データが無効です")
            return
            
        data = {
            'id': notification['id'],
        }
        try:
            with open(self.last_notification_file, 'w', encoding='utf-8') as f:
                json.dump(data, f)
        except Exception as e:
            logging.error(f"{self.name} - 通知IDの保存に失敗しました: {str(e)}")

    def get_last_notification(self):
        """前回の通知を取得"""
        if not self.last_notification_file.exists():
            return None

        try:
            with open(self.last_notification_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError) as e:
            logging.error(f"{self.name} - 前回の通知の読み込みに失敗しました: {str(e)}")
            return None

    def format_notification_content(self, notification):
        """通知内容をフォーマット"""
        if not notification:
            return "不明", "無効な通知データ"
            
        # getメソッドを使用して値を取得し、Noneを防ぐためにデフォルト値を提供
        project = notification.get('project', {}) or {}
        project_name = project.get('name', '不明なプロジェクト')
        
        issue = notification.get('issue', {}) or {}
        issue_key = issue.get('issueKey', '')
        issue_summary = issue.get('summary', '')

        comment = notification.get('comment', {}) or {}
        comment_content = comment.get('content', '')
        
        if comment_content:
            comment_lines = comment_content.split('\n')
            comment_content = comment_lines[0] if comment_lines else ""
            if len(comment_content) > 100:
                comment_content = comment_content[:97] + "..."

        title = f"{self.name} - {project_name}"
        if issue_key:
            title += f" - {issue_key}"
            
        content = issue_summary or "件名なし"
        if comment_content:
            content += f"\n{comment_content}"

        return title, content

    def show_notification(self, notification):
        """Windows通知を表示"""
        if self.disabled:
            return
            
        try:
            title, content = self.format_notification_content(notification)

            toast = Notification(
                app_id="Backlog通知監視",
                title=title,
                msg=content,
                duration="long"
            )

            # 通知音
            toast.set_audio(audio.Default, loop=False)

            # 通知を表示
            toast.show()

            logging.info(f"{self.name} - 通知表示: {title} - {content}")
        except Exception as e:
            logging.error(f"{self.name} - 通知表示中のエラー: {str(e)}")

def check_notifications(notifier):
    """単一のBacklogアカウントの通知をチェック"""
    if notifier.disabled:
        return
        
    try:
        notifications = notifier.get_notifications()
        if not notifications:
            logging.debug(f"{notifier.name} - 通知を取得できなかったか、新しい通知がありません")
            return
            
        # notificationsがリスト型であることを確認
        if not isinstance(notifications, list):
            logging.error(f"{notifier.name} - 返された通知がリスト型ではありません: {type(notifications)}")
            return
            
        last_notification = notifier.get_last_notification()

        try:
            # 最初の新しい未読の通知を見つける
            new_notification = next(
                (n for n in notifications 
                if n and not last_notification or 
                   'id' in n and n['id'] > last_notification.get('id', -1) and 
                   'alreadyRead' in n and not n['alreadyRead']), 
                None
            )
        except Exception as e:
            logging.error(f"{notifier.name} - 通知データの処理中にエラー: {str(e)}")
            return

        if new_notification:
            notifier.show_notification(new_notification)
            notifier.save_last_notification(new_notification)

    except Exception as e:
        logging.error(f"{notifier.name} - 通知チェック中のエラー: {str(e)}")

def main():
    # プロセス名の設定
    try:
        import setproctitle
        setproctitle.setproctitle('Backlog通知監視')
    except ImportError:
        logging.info("setproctitleがインストールされていません")

    # すべてのBacklog通知機能を作成
    notifiers = [BacklogNotifier(cred) for cred in BACKLOG_CREDENTIALS]
    active_notifiers = [n for n in notifiers if not n.disabled]
    
    if not active_notifiers:
        logging.warning("有効なBacklogアカウントがありません")
        return
        
    logging.info(f"{len(active_notifiers)} 個のBacklogアカウントの監視を開始...")

    while True:
        try:
            for notifier in active_notifiers:
                check_notifications(notifier)

            time.sleep(CHECK_INTERVAL)

        except KeyboardInterrupt:
            logging.info("プログラムが中断されました")
            break
        except Exception as e:
            logging.error(f"メインループエラー: {str(e)}")
            time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    main()