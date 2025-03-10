import datetime
from PyQt5.QtWidgets import (QWidget, QHBoxLayout, QCheckBox, QTextEdit, QLabel, QComboBox, QGridLayout, QDialog, QDialogButtonBox)
from PyQt5.QtGui import QFont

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
        if start_date:  
            start_date = datetime.datetime.strptime(start_date, '%Y-%m-%dT%H:%M:%SZ').strftime('%Y/%m/%d')
        if due_date:  
            due_date = datetime.datetime.strptime(due_date, '%Y-%m-%dT%H:%M:%SZ').strftime('%Y/%m/%d')
        planned_dates = f"{start_date}-{due_date}" if start_date or due_date else "未設定"
        layout.addWidget(QLabel(planned_dates), 1, 1)
        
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
            'progress': self.progress_combo.currentText(),
            'comment': self.comment_text.toPlainText()
        }
