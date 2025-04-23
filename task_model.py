from datetime import datetime

class Task:
    """タスクを表すクラス"""

    def __init__(self, title, due_date, repeat=None, description='', status='未着手', project='',
                 estimated_time=0.0, actual_time=0.0, # 時間属性
                 start_date=None, actual_start_date=None, actual_end_date=None, # 期間属性を追加
                 source='local', issue_key=None, backlog_project_id=None, source_url=None):
        self.title = title
        # due_date は予定期間の終了日とする
        self.due_date = due_date
        # start_date は予定期間の開始日
        self.start_date = start_date if start_date else due_date # 開始日がなければ終了日と同じにする
        self.repeat = repeat  # None, "daily", "weekly", "monthly"
        self.description = description
        # status: "未着手", "進行中", "完了"
        if status not in ["未着手", "進行中", "完了"]:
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

    def add_comment(self, comment):
        timestamp = datetime.now().strftime("%Y/%m/%d %H:%M")
        self.comments.append(f"{timestamp}: {comment}")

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