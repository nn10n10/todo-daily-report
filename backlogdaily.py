import sys
import datetime
import re
import os
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QPushButton, QListWidget, QListWidgetItem,
                            QCheckBox, QTextEdit, QLabel, QMessageBox, QSplitter,
                            QFrame, QStatusBar, QProgressBar, QComboBox, QLineEdit,
                            QGridLayout, QDialog, QDialogButtonBox, QTableWidget,
                            QTableWidgetItem, QHeaderView, QAbstractItemView)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QIcon, QFont

from backlogServer import BacklogService
# Backlog APIのインポート

class SettingsDialog(QDialog):
    """バックログの設定を管理するダイアログ"""
class SettingsDialog(QDialog):
    """バックログの設定を管理するダイアログ"""
    def __init__(self, parent=None):
        super(SettingsDialog, self).__init__(parent)
        self.settings_pairs = []
        self.initUI()
        self.task_details = {}  # タスク詳細情報を保存する辞書
        self.loadSettings()
        
    def initUI(self):
        self.setWindowTitle('バックログ設定')
        self.setMinimumWidth(600)
        self.setMinimumHeight(300)
        
        layout = QVBoxLayout(self)
        
        # 説明ラベル
        label = QLabel('バックログのURLとAPIキーの設定（複数設定可能）:')
        label.setFont(QFont('Arial', 11))
        layout.addWidget(label)
        
        # 設定テーブル
        self.table = QTableWidget(0, 5)  # 行数0, 列数5 (名前, URL, APIキー, 無効チェックボックス, 削除ボタン用)
        self.table.setHorizontalHeaderLabels(['Name', 'Backlog URL', 'API Key', '無効', ''])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Fixed)
        self.table.setColumnWidth(3, 60)
        self.table.setColumnWidth(4, 60)
        layout.addWidget(self.table)
        
        # 追加ボタン
        add_button = QPushButton('設定を追加')
        add_button.clicked.connect(self.addNewRow)
        layout.addWidget(add_button)
        
        # OKとキャンセルボタン
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.saveSettings)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
        self.setLayout(layout)

        
    def loadSettings(self):
        """settings.pyから設定を読み込む"""
        # settings.pyのパスを取得
        settings_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'settings.py')
        
        if not os.path.exists(settings_path):
            return
            
        with open(settings_path, 'r', encoding='utf-8') as file:
            content = file.read()
        
        # BACKLOG_CREDENTIALSリストを抽出
        # リスト全体を文字列として取得
        credentials_pattern = r'BACKLOG_CREDENTIALS\s*=\s*\[(.*?)\]'
        credentials_match = re.search(credentials_pattern, content, re.DOTALL)
        
        if not credentials_match:
            return
        
        credentials_str = credentials_match.group(1)
        
        # 各資格情報エントリを抽出
        entry_pattern = r'\{\s*\'name\'\s*:\s*"([^"]*)"\s*,\s*\'base_url\'\s*:\s*"([^"]*)"\s*,\s*\'api_key\'\s*:\s*"([^"]*)"\s*(?:,\s*\'disabled\'\s*:\s*(True|False))?\s*\}'
        entries = re.findall(entry_pattern, credentials_str)
        
        # 設定ペアをクリアして新しいデータで更新
        self.settings_pairs = []
        
        for entry in entries:
            name, url, key = entry[0], entry[1], entry[2]
            disabled = True if entry[3] == 'True' else False
            self.settings_pairs.append((name, url, key, disabled))
        
        # テーブルに表示
        self.updateTable()
    
    def updateTable(self):
        """テーブルを現在の設定で更新"""
        self.table.setRowCount(len(self.settings_pairs))
        
        for row, (name, url, key, disabled) in enumerate(self.settings_pairs):
            # 名前
            name_item = QTableWidgetItem(name)
            self.table.setItem(row, 0, name_item)
            
            # URL
            url_item = QTableWidgetItem(url)
            self.table.setItem(row, 1, url_item)
            
            # APIキー
            key_item = QTableWidgetItem(key)
            self.table.setItem(row, 2, key_item)
            
            # 無効チェックボックス
            checkbox = QCheckBox()
            checkbox.setChecked(disabled)
            checkbox_widget = QWidget()
            checkbox_layout = QHBoxLayout(checkbox_widget)
            checkbox_layout.addWidget(checkbox)
            checkbox_layout.setAlignment(Qt.AlignCenter)
            checkbox_layout.setContentsMargins(0, 0, 0, 0)
            self.table.setCellWidget(row, 3, checkbox_widget)
            
            # 削除ボタン
            delete_button = QPushButton('削除')
            delete_button.clicked.connect(lambda _, r=row: self.deleteRow(r))
            
            self.table.setCellWidget(row, 4, delete_button)
    
    def addNewRow(self):
        """新しい設定行を追加"""
        self.settings_pairs.append(("", "", "", False))
        self.updateTable()
        
    def deleteRow(self, row):
        """指定した行を削除"""
        if 0 <= row < len(self.settings_pairs):
            self.settings_pairs.pop(row)
            self.updateTable()
    
    def saveSettings(self):
        """設定を取得してsettings.pyに保存"""
        # テーブルから現在の値を取得
        self.settings_pairs = []
        for row in range(self.table.rowCount()):
            name = self.table.item(row, 0).text().strip()
            url = self.table.item(row, 1).text().strip()
            key = self.table.item(row, 2).text().strip()
            disabled = self.table.cellWidget(row, 3).findChild(QCheckBox).isChecked()
            
            if name and url and key:  # すべてのフィールドが入力されている場合のみ追加
                self.settings_pairs.append((name, url, key, disabled))
        
        if not self.settings_pairs:
            QMessageBox.warning(self, '警告', '少なくとも1つの有効な設定が必要です。')
            return
        
        # settings.pyに書き込み
        settings_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'settings.py')
        
        try:
            with open(settings_path, 'w', encoding='utf-8') as file:
                file.write("# Multiple Backlog credentials\n")
                file.write("BACKLOG_CREDENTIALS = [\n")
                
                for i, (name, url, key, disabled) in enumerate(self.settings_pairs):
                    file.write("    {\n")
                    file.write(f"        'name': \"{name}\",\n")
                    file.write(f"        'base_url': \"{url}\",\n")
                    file.write(f"        'api_key': \"{key}\",\n")
                    file.write(f"        'disabled': {disabled}\n")
                    
                    # 最後のエントリ以外はカンマを追加
                    if i < len(self.settings_pairs) - 1:
                        file.write("    },\n")
                    else:
                        file.write("    }\n")
                
                file.write("    # Add more credential sets as needed\n")
                file.write("]\n")
            
            QMessageBox.information(self, '成功', '設定が保存されました。')
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, 'エラー', f'設定の保存に失敗しました: {str(e)}')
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


class BacklogDailyReportApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.backlog_service = None
        self.tasks = []
        self.task_details = {}  # タスク詳細情報を保存する辞書
        self.initUI()
        self.load_project_list()
        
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
        
        # プロジェクト選択と設定ボタンレイアウト
        project_settings_layout = QHBoxLayout()
        
        # プロジェクト選択コンボボックス
        project_label = QLabel('プロジェクト:')
        project_label.setFont(QFont('Arial', 11))
        project_settings_layout.addWidget(project_label)
        
        self.project_combo = QComboBox()
        self.project_combo.setFont(QFont('Arial', 11))
        self.project_combo.setMinimumWidth(200)
        self.project_combo.currentIndexChanged.connect(self.on_project_changed)
        project_settings_layout.addWidget(self.project_combo)
        
        project_settings_layout.addStretch()
        
        # 設定ボタン
        self.settings_button = QPushButton('設定')
        self.settings_button.setFont(QFont('Arial', 11))
        self.settings_button.clicked.connect(self.open_settings)
        project_settings_layout.addWidget(self.settings_button)
        
        main_layout.addLayout(project_settings_layout)
        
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
    
    def load_project_list(self):
        """settings.pyからプロジェクト情報を読み込む"""
        try:
            # BacklogServiceを通じて有効なプロジェクトのリストを取得
            from backlogServer import BacklogService
            projects = BacklogService.get_project_list()
            
            if not projects:
                QMessageBox.warning(self, '警告', '利用可能なBacklogプロジェクトが見つかりません。\n設定から追加してください。')
                return
            
            # コンボボックスをクリアして新しいプロジェクトを追加
            self.project_combo.blockSignals(True)  # シグナル一時停止
            self.project_combo.clear()
            
            for project in projects:
                self.project_combo.addItem(project['name'], project)
            
            self.project_combo.blockSignals(False)  # シグナル再開
            
            # デフォルトで最初のプロジェクトを選択
            if self.project_combo.count() > 0:
                self.connect_to_backlog()
        
        except Exception as e:
            QMessageBox.critical(self, 'エラー', f'プロジェクトリストの読み込みに失敗しました: {str(e)}')
    
    def on_project_changed(self, index):
        """プロジェクト選択が変更された時の処理"""
        if index >= 0:  # 有効なインデックスの場合
            self.connect_to_backlog()
    
    def open_settings(self):
        """設定ダイアログを開く"""
        dialog = SettingsDialog(self)
        result = dialog.exec_()
        
        if result == QDialog.Accepted:
            # 設定が更新されたらプロジェクトリストを更新
            self.load_project_list()
    
    def connect_to_backlog(self):
        """Backlogサービスに接続"""
        try:
            if self.project_combo.count() == 0:
                self.statusBar.showMessage('Backlog接続: プロジェクトが設定されていません', 5000)
                return
            
            selected_index = self.project_combo.currentIndex()
            if selected_index < 0:
                return
                
            selected_project = self.project_combo.itemData(selected_index)
            
            self.statusBar.showMessage(f'Backlog「{selected_project["name"]}」に接続中...')
            self.backlog_service = BacklogService(selected_project['name'])
            self.statusBar.showMessage(f'Backlog「{selected_project["name"]}」に接続しました', 3000)
            self.fetch_tasks()
        except ValueError as e:
            QMessageBox.critical(self, '設定エラー', str(e))
            self.statusBar.showMessage('設定エラー: Backlogの設定を確認してください', 5000)
        except ConnectionError as e:
            QMessageBox.critical(self, '接続エラー', str(e))
            self.statusBar.showMessage('接続エラー: Backlogに接続できません', 5000)
        except Exception as e:
            QMessageBox.critical(self, 'エラー', f'予期しないエラー: {str(e)}')
            self.statusBar.showMessage('Backlogへの接続に失敗しました', 3000)
            
    def fetch_tasks(self):
        """タスクを取得してリストに表示"""
        try:
            self.statusBar.showMessage('タスクを取得中...')
            self.tasks = self.backlog_service.get_my_tasks()
            
            if not self.tasks:
                self.statusBar.showMessage('タスクが見つかりませんでした', 5000)
                return
                
            self.update_task_list()
            self.statusBar.showMessage(f'{len(self.tasks)}件のタスクを取得しました', 3000)
        except Exception as e:
            detail_message = (
                f"タスクの取得に失敗しました:\n\n{str(e)}\n\n"
                "以下を確認してください:\n"
                "1. インターネット接続\n"
                "2. Backlog URLが正しいか\n"
                "3. APIキーが正しいか\n"
                "4. APIキーに必要な権限があるか"
            )
            QMessageBox.warning(self, 'タスク取得エラー', detail_message)
            self.statusBar.showMessage('タスクの取得に失敗しました', 5000)
    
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

    def collect_task_details(self, tasks):
        """选择されたタスクの詳細情報を収集"""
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
            current_text = self.report_text.toPlainText()
            
            if current_text.strip():
                # 既存のレポートがある場合、既存のレポートに追加
                
                # 1. 既存のレポートの最後のタスク番号を取得
                import re
                task_numbers = re.findall(r'(\d+)．', current_text)
                last_task_number = 0
                if task_numbers:
                    last_task_number = int(task_numbers[-1])
                
                # 2. 既存のレポートのフォーマット
                tasks_report = ""
                for i, task in enumerate(selected_tasks, last_task_number + 1):
                    task_key = task['issueKey']
                    
                    # 予定日程の取得
                    start_date = task.get('startDate', '')
                    if start_date:  
                        start_date = datetime.datetime.strptime(start_date, '%Y-%m-%dT%H:%M:%SZ').strftime('%Y/%m/%d')
                    due_date = task.get('dueDate', '')
                    if due_date:  
                        due_date = datetime.datetime.strptime(due_date, '%Y-%m-%dT%H:%M:%SZ').strftime('%Y/%m/%d')
                    planned_dates = f"{start_date}-{due_date}" if (start_date or due_date) else "未設定"
                    
                    # タスク詳細の取得
                    details = self.task_details.get(task_key, {})
                    progress = details.get('progress', '')
                    comment = details.get('comment', '')
                    
                    today = datetime.datetime.now().strftime('%Y/%m/%d')
                    tasks_report += f"{i}．{task['summary']}\n"
                    tasks_report += f"　　　　予定　　：{planned_dates}\n"
                    tasks_report += f"　　　　実績　　：{start_date}-{today}\n"
                    tasks_report += f"　　　　進捗状況：{progress}\n"
                    
                    if comment:
                        tasks_report += f"　　　　コメント：{comment}\n"
                    else:
                        tasks_report += f"　　　　コメント：\n"
                    
                    tasks_report += "\n"
                
                # "■ 本日の作業内容" の後にタスクリストを挿入
                work_content_match = re.search(r'(■\s*本日の作業内容\n)([\s\S]*?)(■\s*間接業務|$)', current_text)
                
                if work_content_match:
                    before_work = current_text[:work_content_match.start(2)]
                    after_work = current_text[work_content_match.end(2):]
                    
                    # 既存のタスクリストの後に新しいタスクを追加
                    self.report_text.setText(before_work + work_content_match.group(2) + tasks_report + after_work)
                else:
                    # "■ 本日の作業内容" が見つからない場合、単純に追加
                    self.report_text.append("\n" + tasks_report)
            else:
                # 新しいレポートを作成
                report = self.create_report_text(selected_tasks)
                self.report_text.setText(report)
                
            self.statusBar.showMessage('日報が生成されました', 3000)
            
    def create_report_text(self, tasks):
        """日報テキストの作成"""
        today = datetime.datetime.now().strftime('%Y/%m/%d')
        
        report = f"【作業日報】{today}\n\n"
        report += "■ 本日の作業内容\n"
        
        for i, task in enumerate(tasks, 1):
            task_key = task['issueKey']
            
            # 予定日程の取得
            start_date = task.get('startDate', '')
            if start_date:  
                start_date = datetime.datetime.strptime(start_date, '%Y-%m-%dT%H:%M:%SZ').strftime('%Y/%m/%d')
            due_date = task.get('dueDate', '')
            if due_date:  
                due_date = datetime.datetime.strptime(due_date, '%Y-%m-%dT%H:%M:%SZ').strftime('%Y/%m/%d')
            planned_dates = f"{start_date}-{due_date}" if (start_date or due_date) else "未設定"
            
            # タスク詳細の取得
            details = self.task_details.get(task_key, {})
            progress = details.get('progress', '')
            comment = details.get('comment', '')
            
            report += f"{i}．{task['summary']}\n"
            report += f"　　　　予定　　：{planned_dates}\n"
            report += f"　　　　実績　　：{start_date}-{today}\n"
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