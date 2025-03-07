import requests
from settings import BACKLOG_BASE_URL, BACKLOG_API_KEY
from typing import List, Dict

class BacklogService:
    def __init__(self):
        self.base_url = BACKLOG_BASE_URL.rstrip('/')  # Remove trailing slash if present
        self.api_key = BACKLOG_API_KEY
        
        if not self.base_url or not self.api_key:
            raise ValueError("settings.py で BACKLOG_BASE_URL と BACKLOG_API_KEY を設定してください")
        
        # Validate connection
        self.validate_connection()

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
            'description': task.get('description', '')
        } for task in all_tasks]
        
        return processed_tasks

    def get_myself(self) -> Dict:
        """現在のユーザー情報を取得"""
        url = f"{self.base_url}/api/v2/users/myself"
        params = {'apiKey': self.api_key}
        
        response = requests.get(url, params=params)
        response.raise_for_status()
        return response.json()
