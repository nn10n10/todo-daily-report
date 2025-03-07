import requests
import os
import sys
import importlib
from typing import List, Dict

class BacklogService:
    def __init__(self, base_url=None, api_key=None):
        # 直接認証情報が渡された場合はそれを使用
        self.base_url = base_url.rstrip('/') if base_url else None
        self.api_key = api_key
        
        # 認証情報が渡されなかった場合はsettings.pyから読み込み
        if not self.base_url or not self.api_key:
            self._load_settings()
            
        if not self.base_url or not self.api_key:
            raise ValueError("バックログのURL及びAPIキーを設定してください")
        
        # 接続を検証
        self.validate_connection()

    def _load_settings(self):
        """settings.pyから設定を読み込む"""
        try:
            # 既存のモジュールをリロード
            if 'settings' in sys.modules:
                importlib.reload(sys.modules['settings'])
            else:
                sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                import settings
            
            # まず新しい形式を確認
            if hasattr(sys.modules['settings'], 'BACKLOG_CREDENTIALS') and \
               isinstance(sys.modules['settings'].BACKLOG_CREDENTIALS, list) and \
               len(sys.modules['settings'].BACKLOG_CREDENTIALS) > 0:
                
                first_cred = sys.modules['settings'].BACKLOG_CREDENTIALS[0]
                self.base_url = first_cred.get('base_url')
                self.api_key = first_cred.get('api_key')
            
        except (ImportError, AttributeError) as e:
            raise ValueError(f"settings.pyをロードできませんでした: {str(e)}")

    @staticmethod
    def get_all_instances():
        """全ての設定されたバックログインスタンスを取得"""
        instances = []
        
        try:
            # モジュールをリロード
            if 'settings' in sys.modules:
                importlib.reload(sys.modules['settings'])
            else:
                sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                import settings
            
            # 新しい形式の設定を確認
            if hasattr(settings, 'BACKLOG_CREDENTIALS') and \
               isinstance(settings.BACKLOG_CREDENTIALS, list):
                
                for cred in settings.BACKLOG_CREDENTIALS:
                    if 'base_url' in cred and 'api_key' in cred:
                        try:
                            instance = BacklogService(cred['base_url'], cred['api_key'])
                            instances.append(instance)
                        except Exception:
                            # 個別のインスタンス初期化失敗は無視
                            pass
                  
                try:
                    instance = BacklogService(settings.BACKLOG_BASE_URL, settings.BACKLOG_API_KEY)
                    instances.append(instance)
                except Exception:
                    pass
        
        except ImportError:
            pass
        
        return instances

    def validate_connection(self):
        """接続と認証が正しいか検証する"""
        try:
            self.get_myself()
        except requests.exceptions.RequestException as e:
            raise ConnectionError(f"Backlogに接続できません: {str(e)}\nURLとAPI Keyが正しいか確認してください。")

    def get_my_tasks(self) -> List[Dict]:
        """自分に割り当てられたタスクを取得"""
        # 自分の情報を取得
        myself = self.get_myself()
        if not myself:
            raise Exception("ユーザー情報を取得できません")

        # APIのURLを構築
        url = f"{self.base_url}/api/v2/issues"
        
        # サーバー側でフィルタリングするために、assigneeIdパラメータを設定
        params = {
            'apiKey': self.api_key,
            'assigneeId[]': myself['id'],  # 自分に割り当てられたタスクのみを取得
            'sort': 'updated',
            'order': 'desc',
            'count': 100  # 1ページあたりの最大数
        }

        all_tasks = []
        page = 1
        
        while True:
            # ページングパラメータを設定
            params['offset'] = (page - 1) * 100
            
            # リクエストを送信
            response = requests.get(url, params=params)
            response.raise_for_status()
            
            page_tasks = response.json()
            if not page_tasks:  # 結果が空なら終了
                break
                
            all_tasks.extend(page_tasks)
            
            # 結果が100件未満なら、これが最後のページ
            if len(page_tasks) < 100:
                break
                
            page += 1
        
        # タスクの重要な情報のみ返す
        processed_tasks = [{
            'summary': task['summary'], 
            'issueKey': task['issueKey'],
            'status': task['status']['name'],
            'description': task.get('description', ''),
            'startDate': task.get('startDate', ''),
            'dueDate': task.get('dueDate', ''),
            'source_url': self.base_url  # タスクのソースURLを追加
        } for task in all_tasks]
        
        return processed_tasks

    def get_myself(self) -> Dict:
        """現在のユーザー情報を取得"""
        url = f"{self.base_url}/api/v2/users/myself"
        params = {'apiKey': self.api_key}
        
        response = requests.get(url, params=params)
        response.raise_for_status()
        return response.json()
