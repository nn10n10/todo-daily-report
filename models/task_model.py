from datetime import datetime

class Task:
    """タスクを表すクラス"""      
    def __init__(self, title, due_date, repeat=None, description='', status='未着手', project='',
                 estimated_time=0.0, actual_time=0.0, # 時間属性
                 start_date=None, actual_start_date=None, actual_end_date=None, # 期間属性を追加
                 source='local', issue_key=None, backlog_project_id=None, source_url=None,
                 reminder_enabled=True, reminder_days=None):  # リマインダー属性を追加
        self.title = title
        # due_date は予定期間の終了日とする
        self.due_date = due_date
        # start_date は予定期間の開始日
        self.start_date = start_date if start_date else due_date # 開始日がなければ終了日と同じにする
        self.repeat = repeat  # None, "daily", "weekly", "monthly"
        self.description = description
        # status: "未着手", "進行中", "完了", "遅延" を追加
        if status not in ["未着手", "進行中", "完了", "遅延"]:
            print(f"警告: 不正なステータス '{status}' が指定されました。'未着手' に設定します。")
            self.status = "未着手"
        else:
            self.status = status
        self.project = project
        self.estimated_time = float(estimated_time) if estimated_time else 0.0 # 予定時間 (時間単位)
        self.actual_time = float(actual_time) if actual_time else 0.0       # 実績時間 (時間単位)
        self.actual_start_date = actual_start_date # 実績開始日
        self.actual_end_date = actual_end_date     # 実績終了日
        self.comments = []
        self.creation_date = datetime.now().strftime("%Y/%m/%d")
        # Backlog関連の属性を追加
        self.source = source          # 'local' または 'backlog'
        self.issue_key = issue_key    # Backlogのissue key (BLG-123 など)
        self.backlog_project_id = backlog_project_id  # BacklogのプロジェクトID
        self.source_url = source_url  # Backlogのタスクへの直接リンクURL
        # リマインダー設定
        self.reminder_enabled = reminder_enabled  # リマインダーを有効にするかどうか
        self.reminder_days = reminder_days  # リマインドする日数（Noneの場合はグローバル設定を使用）

    @property
    def completed(self):
        """完了状態を返すプロパティ"""
        return self.status == '完了'
    
    @completed.setter
    def completed(self, value):
        """完了状態を設定するセッター (True/False)"""
        if value:
            self.status = '完了'
        elif self.status == '完了': # 完了から未完了に戻す場合
            # ここでは単純に「未着手」に戻すが、元の状態を記憶するなどの改善も可能
            self.status = '未着手'
        # else: 既に未着手 or 進行中の場合は False を設定しても変えない
    
    def add_comment(self, comment_text, comment_id=None):
        """コメントを追加する。メモリ上の comments リストに追加するだけ。
        DB への永続化は task_manager.py の add_comment_and_save_actuals などで行う。"""
        timestamp = datetime.now()
        new_comment = {
            'id': comment_id,  # DBから割り当てられたIDを保存（Noneの場合もある）
            'text': comment_text,
            'timestamp': timestamp
        }
        self.comments.append(new_comment)
        return new_comment
        
    def update_comment(self, comment_id, new_text):
        """指定されたIDのコメントを更新する"""
        for comment in self.comments:
            if comment.get('id') == comment_id:
                comment['text'] = new_text
                return True
        return False
        
    def delete_comment(self, comment_id):
        """指定されたIDのコメントを削除する"""
        for i, comment in enumerate(self.comments):
            if comment.get('id') == comment_id:
                del self.comments[i]
                return True
        return False

    def repeat_text(self):
        """繰り返し設定の日本語テキストを返す"""
        if self.repeat == "daily":
            return "毎日"
        elif self.repeat == "weekly":
            return "毎週"
        elif self.repeat == "monthly":
            return "毎月"
        else:
            return ""

    def repeat_display_text(self):
        """繰り返し列に表示するテキスト（アイコン付き）"""
        text = self.repeat_text()
        if text:
            return f"🔄 {text}" # 画像に合わせてアイコンを追加
        else:
            return "-" # 画像に合わせてハイフン

    def get_next_repeat_date(self):
        """繰り返し設定に基づいて次回の予定日を計算する
        
        Returns:
            datetime: 次回の予定日。繰り返し設定がない場合はNoneを返す
        """
        from datetime import datetime, timedelta, date
        
        if not self.repeat or not self.due_date:
            return None
            
        # due_dateが文字列の場合、datetime型に変換
        if isinstance(self.due_date, str):
            try:
                base_date = datetime.strptime(self.due_date, '%Y/%m/%d')
            except ValueError:
                try:
                    base_date = datetime.strptime(self.due_date, '%Y-%m-%d')
                except ValueError:
                    return None  # 正しく解析できない場合
        elif isinstance(self.due_date, datetime):
            base_date = self.due_date
        elif isinstance(self.due_date, date):
            base_date = datetime.combine(self.due_date, datetime.min.time())
        else:
            return None
        
        today = datetime.now()
        
        # 最初の期日を基準にする
        next_date = base_date
        
        # 今日以降の次回日付を計算
        while next_date < today:
            if self.repeat == "daily":
                next_date += timedelta(days=1)
            elif self.repeat == "weekly":
                next_date += timedelta(days=7)
            elif self.repeat == "monthly":
                # 月の加算は少し複雑
                year = next_date.year
                month = next_date.month + 1
                
                # 12月を超えた場合の処理
                if month > 12:
                    month = 1
                    year += 1
                    
                # 日付が存在するかチェック (例: 1/31 -> 2/28など)
                day = min(next_date.day, self._days_in_month(year, month))
                
                next_date = datetime(year, month, day)
        
        return next_date
        
    def _days_in_month(self, year, month):
        """指定された年月の日数を返す"""
        from calendar import monthrange
        return monthrange(year, month)[1]