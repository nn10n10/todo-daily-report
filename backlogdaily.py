import sys
import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QPushButton, QListWidget, QListWidgetItem,
                            QCheckBox, QTextEdit, QLabel, QMessageBox, QSplitter,
                            QFrame, QStatusBar, QProgressBar, QComboBox, QLineEdit,
                            QGridLayout, QDialog, QDialogButtonBox)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QIcon, QFont

from backlogServer import BacklogService
# Backlog APIのインポート

class TaskItem(QWidget):
    """チェックボックスとタスク情報を持つカスタムウィジェット"""
    def __init__(self, task, parent=None):
        super(TaskItem, self).__init__(parent)
        self.task = task
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(5, 2, 5, 2)
        
        self.checkbox = QCheckBox()
        self.checkbox.setFont(QFont('Arial', 11))
        layout.addWidget(self.checkbox)
        
        # 計画日付の表示処理
        start_date = task.get('startDate', None)
        due_date = task.get('dueDate', None)
        date_info = ""
        
        if start_date and due_date:
            date_info = f" ({start_date}〜{due_date})"
        elif due_date:
            date_info = f" (〜{due_date})"
        elif start_date:
            date_info = f" ({start_date}〜)"
        
        task_info = f"{task['summary']} ({task['issueKey']} - {task['status']}){date_info}"
        self.label = QLabel(task_info)
        self.label.setFont(QFont('Arial', 11))
        layout.addWidget(self.label)
        
        self.setLayout(layout)


class TaskDetailsDialog(QDialog):
    """タスクの詳細情報を入力するダイアログ"""
    def __init__(self, task, parent=None):
        super(TaskDetailsDialog, self).__init__(parent)
        self.task = task
        self.initUI()
        
    def initUI(self):
        self.setWindowTitle('タスク詳細')
        self.setMinimumWidth(400)
        
        layout = QGridLayout(self)
        
        # タスク名
        layout.addWidget(QLabel('タスク名:'), 0, 0)
        task_name = QLabel(self.task['summary'])
        task_name.setWordWrap(True)
        layout.addWidget(task_name, 0, 1)
        
        # 予定日程
        layout.addWidget(QLabel('予定:'), 1, 0)
        start_date = self.task.get('startDate', '')
        due_date = self.task.get('dueDate', '')
        planned_dates = f"{start_date}-{due_date}" if start_date or due_date else "未設定"
        layout.addWidget(QLabel(planned_dates), 1, 1)
        
        # 実績
        layout.addWidget(QLabel('実績:'), 2, 0)
        self.actual_dates = QLineEdit()
        today = datetime.datetime.now().strftime('%m/%d')
        self.actual_dates.setText(f"{today}-")
        layout.addWidget(self.actual_dates, 2, 1)
        
        # 進捗状況
        layout.addWidget(QLabel('進捗状況:'), 3, 0)
        self.progress_combo = QComboBox()
        self.progress_combo.addItems(['順調', '遅延', '完了'])
        layout.addWidget(self.progress_combo, 3, 1)
        
        # コメント
        layout.addWidget(QLabel('コメント:'), 4, 0)
        self.comment_text = QTextEdit()
        self.comment_text.setMaximumHeight(100)
        layout.addWidget(self.comment_text, 4, 1)
        
        # ボタン
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons, 5, 0, 1, 2)
        
        self.setLayout(layout)
    
    def get_details(self):
        return {
            'actual_dates': self.actual_dates.text(),
            'progress': self.progress_combo.currentText(),
            'comment': self.comment_text.toPlainText()
        }


class BacklogDailyReportApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.backlog_service = None
        self.tasks = []
        self.task_details = {}  # タスク詳細情報を保存する辞書
        self.initUI()
        self.connect_to_backlog()
        
    def initUI(self):
        """UIの初期化"""
        self.setWindowTitle('Backlog日報ジェネレーター')
        self.setGeometry(100, 100, 1000, 700)  # ウィンドウサイズを少し大きく
        
        # デフォルトフォントサイズを設定
        default_font = QFont('Arial', 11)
        QApplication.setFont(default_font)
        
        # メインウィジェットとレイアウト
        main_widget = QWidget()
        main_layout = QVBoxLayout()
        
        # タイトルラベル
        title_label = QLabel('Backlog日報ジェネレーター')
        title_label.setFont(QFont('Arial', 20, QFont.Bold))  # タイトルフォントサイズを20に拡大
        title_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title_label)
        
        # タスクセクションのラベル
        tasks_label = QLabel('タスク一覧（チェックを入れて日報に含めるタスクを選択）:')
        tasks_label.setFont(QFont('Arial', 12))  # フォントサイズを12に拡大
        main_layout.addWidget(tasks_label)
        
        # タスクリスト
        self.task_list = QListWidget()
        self.task_list.setMinimumHeight(250)  # 高さを増やす
        self.task_list.setFont(QFont('Arial', 11))  # リストのフォントサイズを設定
        main_layout.addWidget(self.task_list)
        
        # ボタン
        button_layout = QHBoxLayout()
        
        button_font = QFont('Arial', 11)  # ボタン用フォント
        
        self.refresh_button = QPushButton('タスクを更新')
        self.refresh_button.setFont(button_font)
        self.refresh_button.clicked.connect(self.fetch_tasks)
        button_layout.addWidget(self.refresh_button)
        
        self.select_all_button = QPushButton('全て選択')
        self.select_all_button.setFont(button_font)
        self.select_all_button.clicked.connect(self.select_all_tasks)
        button_layout.addWidget(self.select_all_button)
        
        self.deselect_all_button = QPushButton('選択解除')
        self.deselect_all_button.setFont(button_font)
        self.deselect_all_button.clicked.connect(self.deselect_all_tasks)
        button_layout.addWidget(self.deselect_all_button)
        
        self.generate_button = QPushButton('日報を生成')
        self.generate_button.setFont(button_font)
        self.generate_button.clicked.connect(self.generate_report)
        button_layout.addWidget(self.generate_button)
        
        main_layout.addLayout(button_layout)
        
        # レポートセクションのラベル
        report_label = QLabel('生成された日報（編集可能）:')
        report_label.setFont(QFont('Arial', 12))  # フォントサイズを12に拡大
        main_layout.addWidget(report_label)
        
        # レポートテキストエリア
        self.report_text = QTextEdit()
        self.report_text.setMinimumHeight(250)  # 高さを増やす
        self.report_text.setFont(QFont('Arial', 12))  # レポートのフォントサイズを12に拡大
        main_layout.addWidget(self.report_text)
        
        # コピーボタン
        self.copy_button = QPushButton('クリップボードにコピー')
        self.copy_button.setFont(button_font)
        self.copy_button.clicked.connect(self.copy_to_clipboard)
        main_layout.addWidget(self.copy_button)
        
        # ステータスバー
        self.statusBar = QStatusBar()
        self.statusBar.setFont(QFont('Arial', 10))  # ステータスバーのフォントサイズ
        self.setStatusBar(self.statusBar)
        
        main_widget.setLayout(main_layout)
        self.setCentralWidget(main_widget)
    
    def connect_to_backlog(self):
        """Backlogサービスに接続"""
        try:
            self.backlog_service = BacklogService()
            self.statusBar.showMessage('Backlogに接続しました', 3000)
            self.fetch_tasks()
        except Exception as e:
            QMessageBox.critical(self, 'エラー', f'Backlogへの接続に失敗しました: {str(e)}')
            
    def fetch_tasks(self):
        """タスクを取得してリストに表示"""
        try:
            self.statusBar.showMessage('タスクを取得中...')
            self.tasks = self.backlog_service.get_my_tasks()
            
            self.update_task_list()
            self.statusBar.showMessage(f'{len(self.tasks)}件のタスクを取得しました', 3000)
        except Exception as e:
            QMessageBox.warning(self, 'エラー', f'タスクの取得に失敗しました: {str(e)}')
            self.statusBar.showMessage('タスクの取得に失敗しました', 3000)
    
    def update_task_list(self):
        """タスクリストの更新"""
        self.task_list.clear()
        for task in self.tasks:
            item = QListWidgetItem()
            task_widget = TaskItem(task)
            item.setSizeHint(task_widget.sizeHint())
            
            self.task_list.addItem(item)
            self.task_list.setItemWidget(item, task_widget)
    
    def select_all_tasks(self):
        """全てのタスクを選択"""
        for i in range(self.task_list.count()):
            item = self.task_list.item(i)
            widget = self.task_list.itemWidget(item)
            widget.checkbox.setChecked(True)
    
    def deselect_all_tasks(self):
        """全てのタスクの選択を解除"""
        for i in range(self.task_list.count()):
            item = self.task_list.item(i)
            widget = self.task_list.itemWidget(item)
            widget.checkbox.setChecked(False)
    
    def generate_report(self):
        """選択されたタスクから日報を生成"""
        selected_tasks = []
        
        for i in range(self.task_list.count()):
            item = self.task_list.item(i)
            widget = self.task_list.itemWidget(item)
            if widget.checkbox.isChecked():
                selected_tasks.append(widget.task)
        
        if not selected_tasks:
            QMessageBox.information(self, '情報', 'タスクが選択されていません。日報に含めるタスクを選択してください。')
            return
        
        # 選択されたタスクごとに詳細情報を取得
        success = self.collect_task_details(selected_tasks)
        if success:
            report = self.create_report_text(selected_tasks)
            self.report_text.setText(report)
            self.statusBar.showMessage('日報が生成されました', 3000)
    
    def collect_task_details(self, tasks):
        """選択されたタスクの詳細情報を収集"""
        for task in tasks:
            # すでに詳細が入力されている場合はスキップ
            if task['issueKey'] in self.task_details:
                continue
                
            dialog = TaskDetailsDialog(task, self)
            result = dialog.exec_()
            
            if result == QDialog.Accepted:
                self.task_details[task['issueKey']] = dialog.get_details()
            else:
                return False  # キャンセルされた場合
        
        return True
    
    def create_report_text(self, tasks):
        """日報テキストの作成"""
        today = datetime.datetime.now().strftime('%Y年%m月%d日')
        
        report = f"【作業日報】{today}\n\n"
        report += "■ 本日の作業内容\n"
        
        for i, task in enumerate(tasks, 1):
            task_key = task['issueKey']
            
            # 予定日程の取得
            start_date = task.get('startDate', '')
            due_date = task.get('dueDate', '')
            planned_dates = f"{start_date}-{due_date}" if (start_date or due_date) else "未設定"
            
            # タスク詳細の取得
            details = self.task_details.get(task_key, {})
            actual_dates = details.get('actual_dates', '')
            progress = details.get('progress', '')
            comment = details.get('comment', '')
            
            report += f"{i}．{task['summary']}\n"
            report += f"　　　　予定　　：{planned_dates}\n"
            report += f"　　　　実績　　：{actual_dates}\n"
            report += f"　　　　進捗状況：{progress}\n"
            
            if comment:
                report += f"　　　　コメント：{comment}\n"
            else:
                report += f"　　　　コメント：\n"
            
            report += "\n"
        
        report += "■ 間接業務\n"
        report += "1. \n"
        
        report += "\n■ 課題・懸念事項\n"
        report += "特になし\n"
        
        return report
    
    def copy_to_clipboard(self):
        """レポートをクリップボードにコピー"""
        clipboard = QApplication.clipboard()
        clipboard.setText(self.report_text.toPlainText())
        self.statusBar.showMessage('クリップボードにコピーしました', 3000)


def main():
    app = QApplication(sys.argv)
    window = BacklogDailyReportApp()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()