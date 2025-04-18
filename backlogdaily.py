import sys
from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, 
                            QHBoxLayout, QPushButton, QListWidget, QListWidgetItem,
                            QTextEdit, QMessageBox, QGroupBox, QLineEdit, QAbstractItemView)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor

from backlogServer import BacklogService


class BacklogDailyReportApp:
    """Backlogの日報を生成するアプリケーション"""
    def __init__(self, selected_tasks=None):
        """
        アプリケーションの初期化
        selected_tasks: TaskManagerから渡された選択済みタスクのリスト（オプション）
        """
        self.backlog_service = None
        self.selected_tasks = selected_tasks or []  # 外部から渡されたタスク
        self.task_list = []  # Backlogから取得したタスク
        self.initialized = False
        
        # UIの初期化
        self.setup_ui()
        
        # データの初期化
        try:
            # BacklogServiceの初期化
            self.backlog_service = BacklogService()
            self.backlog_projects = BacklogService.get_project_list()
            
            if not self.selected_tasks:
                # 外部から渡されたタスクがない場合はBacklogからタスクを取得
                self.load_tasks()
                
            self.initialized = True
        except Exception as e:
            QMessageBox.critical(None, "初期化エラー", f"Backlog接続の初期化に失敗しました: {str(e)}")
            
    def setup_ui(self):
        # ウィンドウの設定
        self.window = QWidget()
        self.window.setWindowTitle("Backlog日報生成")
        self.window.setGeometry(100, 100, 800, 600)
        
        # メインレイアウト
        main_layout = QVBoxLayout()
        
        # 選択されたタスクが外部から渡された場合は表示
        if self.selected_tasks:
            self.setup_selected_tasks_ui(main_layout)
        else:
            # タスク選択用のUIを構築
            self.setup_task_selection_ui(main_layout)
        
        # プレビュー
        preview_group = QGroupBox("プレビュー")
        preview_layout = QVBoxLayout()
        self.preview_text = QTextEdit()
        self.preview_text.setReadOnly(True)
        preview_layout.addWidget(self.preview_text)
        preview_group.setLayout(preview_layout)
        main_layout.addWidget(preview_group)
        
        # ボタン
        button_layout = QHBoxLayout()
        self.refresh_button = QPushButton("プレビュー更新")
        self.refresh_button.clicked.connect(self.update_preview)
        self.copy_button = QPushButton("クリップボードにコピー")
        self.copy_button.clicked.connect(self.copy_to_clipboard)
        button_layout.addWidget(self.refresh_button)
        button_layout.addWidget(self.copy_button)
        main_layout.addLayout(button_layout)
        
        self.window.setLayout(main_layout)
        
        # 初期プレビュー更新
        QTimer.singleShot(100, self.update_preview)
        
    def setup_selected_tasks_ui(self, main_layout):
        """TaskManagerから渡されたタスクを表示するUIを設定"""
        tasks_group = QGroupBox("選択されたタスク")
        tasks_layout = QVBoxLayout()
        
        self.task_display = QTextEdit()
        self.task_display.setReadOnly(True)
        
        # 選択済みタスクの表示
        task_text = ""
        for task in self.selected_tasks:
            source_indicator = f"[{task.source.upper()}]" if hasattr(task, 'source') else ""
            status_indicator = f"[{task.status}]" if hasattr(task, 'status') else ""
            issue_key = f"({task.issue_key})" if hasattr(task, 'issue_key') and task.issue_key else ""
            
            task_text += f"• {source_indicator} {status_indicator} {task.title} {issue_key}\n"
        
        self.task_display.setText(task_text)
        tasks_layout.addWidget(self.task_display)
        tasks_group.setLayout(tasks_layout)
        main_layout.addWidget(tasks_group)
    
    def setup_task_selection_ui(self, main_layout):
        """タスクを選択するためのUIを設定"""
        # タスク選択リスト
        tasks_group = QGroupBox("タスク選択")
        tasks_layout = QVBoxLayout()
        
        # 更新ボタンと検索
        control_layout = QHBoxLayout()
        reload_button = QPushButton("タスク再読込")
        reload_button.clicked.connect(self.load_tasks)
        control_layout.addWidget(reload_button)
        
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("タスクを検索...")
        self.filter_edit.textChanged.connect(self.filter_tasks)
        control_layout.addWidget(self.filter_edit)
        tasks_layout.addLayout(control_layout)
        
        # タスクリスト
        self.task_list_widget = QListWidget()
        self.task_list_widget.setSelectionMode(QAbstractItemView.MultiSelection)
        tasks_layout.addWidget(self.task_list_widget)
        
        tasks_group.setLayout(tasks_layout)
        main_layout.addWidget(tasks_group)
        
    def load_tasks(self):
        """Backlogからタスクを取得して表示"""
        if not self.backlog_service:
            QMessageBox.warning(None, "接続エラー", "Backlogサービスが初期化されていません。")
            return
            
        try:
            self.task_list = self.backlog_service.get_my_tasks()
            self.update_task_list_widget()
        except Exception as e:
            QMessageBox.critical(None, "タスク取得エラー", f"Backlogからタスクを取得できませんでした: {str(e)}")
            
    def update_task_list_widget(self):
        """タスクリストウィジェットを更新"""
        if not hasattr(self, 'task_list_widget'):
            return  # タスク選択UIが表示されていない場合
            
        self.task_list_widget.clear()
        
        for task in self.task_list:
            status = task.get('status', '')
            issue_key = task.get('issueKey', '')
            title = task.get('summary', 'タイトルなし')
            
            # 状態によって見た目を変える
            item = QListWidgetItem(f"[{status}] {title} ({issue_key})")
            
            # 完了したタスクはグレー表示
            if status in ['完了', '処理済み']:
                item.setForeground(QColor(150, 150, 150))
                
            # オリジナルのタスクデータを保存
            item.setData(Qt.UserRole, task)
            
            self.task_list_widget.addItem(item)
            
    def filter_tasks(self):
        """タスクリストをフィルタリング"""
        if not hasattr(self, 'task_list_widget'):
            return  # タスク選択UIが表示されていない場合
            
        search_text = self.filter_edit.text().lower()
        
        for i in range(self.task_list_widget.count()):
            item = self.task_list_widget.item(i)
            task_text = item.text().lower()
            
            # 検索テキストが空、またはタスクテキストに含まれる場合は表示
            item.setHidden(search_text and search_text not in task_text)
            
    def get_selected_tasks(self):
        """現在選択されているタスクのリストを取得"""
        if self.selected_tasks:
            # 外部から渡されたタスクがある場合はそれを使用
            return self.selected_tasks
            
        selected_tasks = []
        if hasattr(self, 'task_list_widget'):
            # UIから選択されたタスクを取得
            for item in self.task_list_widget.selectedItems():
                task_data = item.data(Qt.UserRole)
                selected_tasks.append(task_data)
                
        return selected_tasks
        
    def update_preview(self):
        """日報のプレビューを更新"""
        selected_tasks = self.get_selected_tasks()
        
        if not selected_tasks:
            self.preview_text.setText("タスクが選択されていません。タスクを選択するか、再読込してください。")
            return
            
        # 日報を生成
        report = self.generate_report(selected_tasks)
        self.preview_text.setText(report)
        
    def generate_report(self, tasks):
        import datetime
        
        today = datetime.datetime.now().strftime('%Y/%m/%d')
        
        report = "■本日の作業\n"
        
        backlog_tasks = []
        local_tasks = []
        
        def format_date(date_str):
            if not date_str:
                return ''
            try:
                return datetime.datetime.strptime(date_str, '%Y-%m-%dT%H:%M:%SZ').strftime('%Y/%m/%d')
            except ValueError:
                return date_str
        
        for task in tasks:           
            if isinstance(task, dict):
                # Backlogタスク - 期間と時間を取得
                task_info = {
                    'title': task.get('summary', 'タイトルなし'),
                    'issue_key': task.get('issueKey', ''),
                    'start_date': format_date(task.get('startDate', '')), # 予定開始日
                    'due_date': format_date(task.get('dueDate', '')),     # 予定終了日(期限日)
                    # Backlog APIから実績期間を取得する必要があるか確認。なければNone or ''
                    'actual_start_date': format_date(task.get('actualStartDate', '')), # 仮。API仕様による
                    'actual_end_date': format_date(task.get('actualEndDate', '')),     # 仮。API仕様による
                    'progress': task.get('progress', '順調'),
                    'comment': task.get('comment', ''),
                    'estimated_time': float(task.get('estimatedHours', 0) or 0), # 予定時間
                    'actual_time': float(task.get('actualHours', 0) or 0),       # 実績時間
                    'source': 'backlog'
                }
            else:
                # Taskオブジェクトから期間と時間を取得 (属性が存在しない場合も考慮)
                task_info = {
                    'title': getattr(task, 'title', 'タイトルなし'),
                    'issue_key': getattr(task, 'issue_key', ''),
                    'start_date': getattr(task, 'start_date', ''), # 予定開始日
                    'due_date': getattr(task, 'due_date', ''),     # 予定終了日(期限日)
                    'actual_start_date': getattr(task, 'actual_start_date', ''), # 実績開始日
                    'actual_end_date': getattr(task, 'actual_end_date', ''),     # 実績終了日
                    'progress': getattr(task, 'progress', '順調'),
                    'comment': getattr(task, 'comment', ''),
                    'estimated_time': float(getattr(task, 'estimated_time', 0.0)), # 予定時間
                    'actual_time': float(getattr(task, 'actual_time', 0.0)),       # 実績時間
                    'source': getattr(task, 'source', 'local').lower()
                }
            
            if task_info['source'] == 'backlog':
                backlog_tasks.append(task_info)
            else:
                local_tasks.append(task_info)
        
        if backlog_tasks:
            for i, task in enumerate(backlog_tasks, 1):
                # 予定期間のフォーマット
                planned_period = f"{task['start_date'] or '?'} ～ {task['due_date'] or '?'}"
                # 実績期間のフォーマット
                actual_period = f"{task['actual_start_date'] or '?'} ～ {task['actual_end_date'] or '?'}"
                if actual_period == "? ～ ?":
                    actual_period = "未設定" # 両方なければ未設定

                report += f"    {i}.{task['issue_key']} {task['title']}\n"
                report += f"　　　　進捗状況：{task['progress']}\n"
                report += f"　　　　予定期間：{planned_period}\n"
                report += f"　　　　実績期間：{actual_period}\n" # 実績期間を追加
                report += f"　　　　予定時間：{task['estimated_time']:.1f} h\n" # 予定時間を追加
                report += f"　　　　実績時間：{task['actual_time']:.1f} h\n"   # 実績時間を追加
                report += f"　　　　遅れ要因：特になし\n"
                report += f"　　　　コメント：{task['comment']}\n\n"
        
        report += "\n\n\n"
        
        
        if local_tasks:
            report += "●間接業務  \n"
            for i, task in enumerate(local_tasks, 1):
                # 予定期間のフォーマット
                planned_period = f"{task['start_date'] or '?'} ～ {task['due_date'] or '?'}"
                # 実績期間のフォーマット
                actual_period = f"{task['actual_start_date'] or '?'} ～ {task['actual_end_date'] or '?'}"
                if actual_period == "? ～ ?":
                    actual_period = "未設定" # 両方なければ未設定

                task_text = f"{task['title']}" if not task['issue_key'] else f"{task['issue_key']} {task['title']}"

                report += f"    {i}.{task_text}\n"
                report += f"　　　　進捗状況：{task['progress']}\n"
                report += f"　　　　予定期間：{planned_period}\n"
                report += f"　　　　実績期間：{actual_period}\n" # 実績期間を追加
                report += f"　　　　予定時間：{task['estimated_time']:.1f} h\n" # 予定時間を追加
                report += f"　　　　実績時間：{task['actual_time']:.1f} h\n"   # 実績時間を追加
                report += f"　　　　遅れ要因：特になし\n"
                report += f"　　　　コメント：{task['comment']}\n\n"
        
        return report
    
    def copy_to_clipboard(self):
        """レポートをクリップボードにコピー"""
        clipboard = QApplication.clipboard()
        clipboard.setText(self.preview_text.toPlainText())
        QMessageBox.information(None, "コピー完了", "日報テキストをクリップボードにコピーしました。")
            
    def show(self):
        """ウィンドウを表示"""
        self.window.show()


def main():
    app = QApplication(sys.argv)
    window = BacklogDailyReportApp()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()