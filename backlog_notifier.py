import requests
import requests
import json
import time
import logging
from pathlib import Path
import os
from winotify import Notification, audio

# Load configuration
config_path = Path('./config.json')
try:
    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
except (FileNotFoundError, json.JSONDecodeError):
    logging.error("Failed to load config.json. Ensure it exists and contains valid JSON.")
    exit(1)

API_KEY = config.get('API_KEY')
SPACE_NAME = config.get('SPACE_NAME')
CHECK_INTERVAL = config.get('CHECK_INTERVAL', 300)  # Default to 300 if not provided

# Configure logging
log_file_path = Path('backlog_notifications.log')
logger = logging.getLogger()
logger.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

# Check if file handler already exists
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

if os.name == 'nt':  # Windows
    import ctypes
    ctypes.windll.kernel32.SetConsoleTitleW('Backlog通知監視')

class BacklogNotifier:
    def __init__(self, api_key, space_name):
        self.api_key = api_key
        self.space_name = space_name
        self.last_notification_file = Path('last_notification.json')

    def get_notifications(self):
        """Backlogの通知を取得"""
        url = f"https://{self.space_name}.backlog.jp/api/v2/notifications"
        params = {
            'apiKey': self.api_key,
            'count': 10
        }

        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()  # Raises HTTPError for bad requests (4xx or 5xx)
            return response.json()
        except requests.exceptions.RequestException as e:
            logging.error(f"Request failed: {e}")
            return None
        except json.JSONDecodeError as e:
            logging.error(f"Failed to decode JSON: {e}")
            return None

    def save_last_notification(self, notification):
        """最後のID"""
        data = {
            'id': notification['id'],
        }
        with open(self.last_notification_file, 'w', encoding='utf-8') as f:
            json.dump(data, f)

    def get_last_notification(self):
        """前回の通知"""
        if not self.last_notification_file.exists():
            return None

        try:
            with open(self.last_notification_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return None

    def format_notification_content(self, notification):
        project_name = notification['project']['name']
        issue_key = notification.get('issue', {}).get('issueKey', '')
        issue_summary = notification.get('issue', {}).get('summary', '')

        comment_content = notification.get('comment', {}).get('content', '')
        if comment_content:
            comment_content = comment_content.split('\n')[0]
            if len(comment_content) > 100:
                comment_content = comment_content[:97] + "..."

        title = f"{project_name} - {issue_key}"
        content = f"{issue_summary}\n{comment_content}" if comment_content else issue_summary

        return title, content

    def show_notification(self, notification):
        """Windows通知"""
        try:
            title, content = self.format_notification_content(notification)

            toast = Notification(
                app_id="Backlog通知監視",
                title=title,
                msg=content,
                duration="long"
            )

            # 通知の音声
            toast.set_audio(audio.Default, loop=False)

            # 通知の表示
            toast.show()

            logging.info(f"通知表示: {title} - {content}")
        except Exception as e:
            logging.error(f"エラー発生: {str(e)}")

def main():
    # 设置进程描述
    try:
        import setproctitle
        setproctitle.setproctitle('Backlog通知監視')
    except ImportError:
        logging.info("setproctitleがインストールされていない")

    notifier = BacklogNotifier(API_KEY, SPACE_NAME)
    logging.info("通知の監視開始...")

    while True:
        try:
            notifications = notifier.get_notifications()
            last_notification = notifier.get_last_notification()

            # Find the first new, unread notification
            new_notification = next((n for n in notifications if not last_notification or n['id'] > last_notification.get('id', -1) and not n['alreadyRead']), None)

            if new_notification:
                notifier.show_notification(new_notification)
                notifier.save_last_notification(new_notification)

            time.sleep(CHECK_INTERVAL)

        except KeyboardInterrupt:
            logging.info("中止されました")
            break
        except Exception as e:
            logging.error(f"エラー発生: {str(e)}")
            time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    main()