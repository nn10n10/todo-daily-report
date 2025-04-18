import sys
from datetime import datetime, timedelta
from PyQt5.QtWidgets import (
    QApplication, QWidget, QMainWindow, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTextEdit, QPushButton, QLabel, QTableWidgetItem,
    QCalendarWidget, QSplitter, QDialog, QLineEdit, QFormLayout,
    QDateEdit, QComboBox, QCheckBox, QMessageBox, QInputDialog,
    QGroupBox, QScrollArea, QAbstractItemView, QHeaderView, QListWidget, QListWidgetItem
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import  QColor
# 日報生成ツールのインポートを追加
from backlogdaily import BacklogDailyReportApp
# BacklogServiceのインポートを追加
from backlogServer import BacklogService
from settingDialog import BacklogSettingsDialog

class Task:
    """タスクを表すクラス"""
    # QDoubleSpinBoxを追加 (クラス定義の外だが、EditTaskDialog内で使用するため)
    from PyQt5.QtWidgets import QDoubleSpinBox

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

# --- AddTaskDialog ---
class AddTaskDialog(QDialog):
    # QDoubleSpinBoxを追加
    from PyQt5.QtWidgets import QDoubleSpinBox

    def __init__(self, parent=None, projects=None):
        super().__init__(parent)
        self.setWindowTitle('新しいタスクを追加')
        self.setMinimumWidth(400)
        self.projects = projects or []
        self.setup_ui()

    def setup_ui(self):
        layout = QFormLayout(self)

        self.title_edit = QLineEdit()
        layout.addRow('タイトル*:', self.title_edit) # 必須マーク

        # --- 予定期間 ---
        period_layout = QHBoxLayout()
        self.start_date_edit = QDateEdit()
        self.start_date_edit.setCalendarPopup(True)
        self.start_date_edit.setDate(QDate.currentDate())
        self.start_date_edit.setDisplayFormat('yyyy/MM/dd')
        self.due_date_edit = QDateEdit() # 名前変更: date_edit -> due_date_edit
        self.due_date_edit.setCalendarPopup(True)
        self.due_date_edit.setDate(QDate.currentDate())
        self.due_date_edit.setDisplayFormat('yyyy/MM/dd')
        period_layout.addWidget(self.start_date_edit)
        period_layout.addWidget(QLabel("～"))
        period_layout.addWidget(self.due_date_edit)
        layout.addRow('予定期間:', period_layout)
        # ----------------

        # --- 状態選択を追加 ---
        self.status_combo = QComboBox()
        self.status_combo.addItems(['未着手', '進行中', '完了'])
        layout.addRow('状態:', self.status_combo)

        self.repeat_combo = QComboBox()
        self.repeat_combo.addItems(['なし', '毎日', '毎週', '毎月'])
        layout.addRow('繰り返し:', self.repeat_combo)

        self.project_combo = QComboBox()
        self.project_combo.addItem('なし')
        self.project_combo.addItems(self.projects)
        self.project_combo.setEditable(True)
        layout.addRow('プロジェクト:', self.project_combo)

        self.description_edit = QTextEdit()
        layout.addRow('説明:', self.description_edit)

        # --- 予定時間を追加 ---
        self.estimated_time_spin = self.QDoubleSpinBox() # QDoubleSpinBoxを使用
        self.estimated_time_spin.setSuffix(" h") # 単位表示
        self.estimated_time_spin.setDecimals(1) # 小数点以下1桁
        self.estimated_time_spin.setSingleStep(0.5) # 0.5時間刻み
        self.estimated_time_spin.setRange(0, 999) # 範囲設定
        layout.addRow('予定時間:', self.estimated_time_spin)

        button_layout = QHBoxLayout()
        self.cancel_button = QPushButton('キャンセル')
        self.cancel_button.clicked.connect(self.reject)
        self.add_button = QPushButton('追加')
        self.add_button.clicked.connect(self.accept)
        button_layout.addWidget(self.cancel_button)
        button_layout.addWidget(self.add_button)
        layout.addRow('', button_layout)

    def get_task_data(self):
        repeat_map = {
            'なし': None,
            '毎日': 'daily',
            '毎週': 'weekly',
            '毎月': 'monthly'
        }

        project = self.project_combo.currentText()
        if project == 'なし':
            project = ''

        return {
            'title': self.title_edit.text(),
            'start_date': self.start_date_edit.date().toString('yyyy/MM/dd'), # 開始日を取得
            'due_date': self.due_date_edit.date().toString('yyyy/MM/dd'), # 終了日(期限日)を取得
            'status': self.status_combo.currentText(), # 状態を取得
            'repeat': repeat_map[self.repeat_combo.currentText()],
            'description': self.description_edit.toPlainText(),
            'project': project,
            'estimated_time': self.estimated_time_spin.value() # 予定時間を取得
        }

# --- EditTaskDialog ---
class EditTaskDialog(AddTaskDialog):
    def __init__(self, parent=None, projects=None, task=None):
        super().__init__(parent, projects)
        self.setWindowTitle('タスクを編集')
        self.task = task
        self.fill_task_data()
        self.add_button.setText('更新') # ボタンテキスト変更

    def fill_task_data(self):
        if not self.task:
            return

        self.title_edit.setText(self.task.title)

        # --- 予定期間を設定 ---
        try:
            if self.task.start_date:
                start_date_parts = self.task.start_date.split('/')
                self.start_date_edit.setDate(QDate(int(start_date_parts[0]), int(start_date_parts[1]), int(start_date_parts[2])))
            else:
                self.start_date_edit.setDate(QDate.currentDate()) # なければ今日
        except (ValueError, IndexError, AttributeError):
             print(f"警告: 不正な開始日付形式 '{getattr(self.task, 'start_date', 'N/A')}'。今日の日付を使用します。")
             self.start_date_edit.setDate(QDate.currentDate())

        try:
            if self.task.due_date:
                due_date_parts = self.task.due_date.split('/')
                self.due_date_edit.setDate(QDate(int(due_date_parts[0]), int(due_date_parts[1]), int(due_date_parts[2])))
            else:
                self.due_date_edit.setDate(QDate.currentDate()) # なければ今日
        except (ValueError, IndexError, AttributeError):
            print(f"警告: 不正な終了日付(期限日)形式 '{getattr(self.task, 'due_date', 'N/A')}'。今日の日付を使用します。")
            self.due_date_edit.setDate(QDate.currentDate())
        # ---------------------

        # --- 状態を設定 ---
        self.status_combo.setCurrentText(self.task.status)

        repeat_map_inv = {
            None: 'なし',
            'daily': '毎日',
            'weekly': '毎週',
            'monthly': '毎月'
        }
        self.repeat_combo.setCurrentText(repeat_map_inv.get(self.task.repeat, 'なし'))

        if self.task.project:
            # プロジェクトがリストに存在するか確認
            project_items = [self.project_combo.itemText(i) for i in range(self.project_combo.count())]
            if self.task.project not in project_items:
                # 存在しない場合は追加 (編集時に新しいプロジェクトが作成された場合など)
                self.project_combo.addItem(self.task.project)
            self.project_combo.setCurrentText(self.task.project)
        else:
            self.project_combo.setCurrentText('なし')

        self.description_edit.setPlainText(self.task.description)

        # --- 予定時間を設定 ---
        # EditTaskDialog は AddTaskDialog を継承しているので QDoubleSpinBox は使えるはず
        # ただし、AddTaskDialog に estimated_time_spin を追加する必要がある
        if hasattr(self, 'estimated_time_spin') and hasattr(self.task, 'estimated_time'):
            self.estimated_time_spin.setValue(self.task.estimated_time)


# --- TaskManager ---
class TaskManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('タスク管理ツール')
        self.setGeometry(100, 100, 1200, 700)
        self.tasks = []
        self.current_filter = 'すべてのタスク'
        self.projects = []
        # QTableWidget のセルウィジェットの変更シグナル接続を管理するための辞書
        self._checkbox_connections = {}
        
        # BacklogServiceの初期化
        try:
            self.backlog_service = BacklogService()
            self.backlog_connected = True
        except Exception as e:
            self.backlog_connected = False
            print(f"Backlog接続エラー: {str(e)}")

        # サンプルデータ (画像に合わせて更新)
        self.add_sample_tasks()

        self.setup_ui()
        self.update_task_list()
        
    def setup_ui(self):
        main_widget = QWidget()
        main_layout = QHBoxLayout()

        # --- 左サイドバー (変更なし) ---
        nav_layout = QVBoxLayout()
        nav_layout.addWidget(QLabel('📌 ナビゲーション'))
        self.nav_buttons = {}
        nav_items = {
            '今日のタスク': self.filter_today_tasks,
            'すべてのタスク': self.filter_all_tasks,
            '未完了タスク': self.filter_incomplete_tasks, # 未完了フィルタを追加
            '完了したタスク': self.filter_completed_tasks,
            'カレンダー': self.show_calendar_view
        }
        for label, func in nav_items.items():
            button = QPushButton(label)
            button.clicked.connect(func)
            nav_layout.addWidget(button)
            self.nav_buttons[label] = button
            
        # Backlog関連のボタンを追加
        nav_layout.addWidget(QLabel('🔄 Backlog 連携'))
        refresh_backlog_btn = QPushButton('Backlogタスク更新')
        refresh_backlog_btn.clicked.connect(self.fetch_backlog_tasks)
        nav_layout.addWidget(refresh_backlog_btn)
        
        backlog_settings_btn = QPushButton('Backlog設定')
        backlog_settings_btn.clicked.connect(self.open_backlog_settings)
        nav_layout.addWidget(backlog_settings_btn)
        
        nav_layout.addWidget(QLabel('📂 プロジェクト'))
        self.project_list = QListWidget() # QListWidgetのまま
        self.project_list.itemClicked.connect(self.filter_by_project)
        nav_layout.addWidget(self.project_list)
        self.update_project_list()
        add_project_btn = QPushButton('➕ プロジェクト追加')
        add_project_btn.clicked.connect(self.add_project)
        nav_layout.addWidget(add_project_btn)
        
        # 日報生成ボタンを追加
        daily_report_btn = QPushButton('📝 日報生成')
        daily_report_btn.clicked.connect(self.open_daily_report)
        daily_report_btn.setStyleSheet("background-color: #f0f0f0; font-weight: bold;")
        nav_layout.addWidget(daily_report_btn)
        
        nav_layout.addStretch()
        nav_widget = QWidget()
        nav_widget.setLayout(nav_layout)
        # --- 左サイドバーここまで ---

        # --- メイン（タスクリスト） ---
        task_layout = QVBoxLayout()
        control_layout = QHBoxLayout()
        self.filter_label = QLabel('🗃️ すべてのタスク')
        control_layout.addWidget(self.filter_label)
        control_layout.addStretch()
        add_task_btn = QPushButton('➕ 新しいタスク')
        add_task_btn.clicked.connect(self.add_task)
        control_layout.addWidget(add_task_btn)
        task_layout.addLayout(control_layout)

        # --- QTableWidgetに変更 ---
        self.task_list = QTableWidget()
        self.task_list.setColumnCount(5)
        self.task_list.setHorizontalHeaderLabels(['完了', 'タイトル', '期限日', '状態', '繰り返し'])
        self.task_list.setSelectionBehavior(QAbstractItemView.SelectRows) # 行選択モード
        self.task_list.setEditTriggers(QAbstractItemView.NoEditTriggers) # 直接編集不可
        self.task_list.verticalHeader().setVisible(False) # 垂直ヘッダー非表示
        # 列幅の調整 (必要に応じて)
        header = self.task_list.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents) # 完了列
        header.setSectionResizeMode(1, QHeaderView.Stretch)         # タイトル列をストレッチ
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents) # 期限日列
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents) # 状態列
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents) # 繰り返し列

        self.task_list.currentItemChanged.connect(self.display_task_detail_from_selection) # 選択変更時の詳細表示
        # self.task_list.cellClicked.connect(self.handle_cell_click) # セルクリック時の処理 (オプション)
        task_layout.addWidget(self.task_list)
        task_widget = QWidget()
        task_widget.setLayout(task_layout)
        # --- メインここまで ---

        # --- 右サイド（詳細表示 - 変更なし） ---
        detail_layout = QVBoxLayout()
        detail_layout.addWidget(QLabel('📋 タスク詳細'))
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        self.detail_widget = QWidget()
        self.detail_layout = QVBoxLayout(self.detail_widget)
        self.detail_title = QLabel()
        self.detail_title.setWordWrap(True)
        self.detail_title.setStyleSheet("font-size: 14pt; font-weight: bold;")
        self.detail_layout.addWidget(self.detail_title)

        # --- 予定期間表示 ---
        self.detail_planned_period = QLabel()
        self.detail_layout.addWidget(self.detail_planned_period)
        # -------------------

        # --- 状態表示を追加 ---
        self.detail_status = QLabel()
        self.detail_layout.addWidget(self.detail_status)
        self.detail_repeat = QLabel()
        self.detail_layout.addWidget(self.detail_repeat)
        self.detail_project = QLabel()
        self.detail_layout.addWidget(self.detail_project)

        # --- 時間表示を追加 ---
        time_layout = QHBoxLayout()
        self.detail_estimated_time = QLabel()
        self.detail_actual_time_label = QLabel("実績時間:")
        # 実績時間入力用の QDoubleSpinBox をインポートして使用
        from PyQt5.QtWidgets import QDoubleSpinBox
        self.detail_actual_time_spin = QDoubleSpinBox()
        self.detail_actual_time_spin.setSuffix(" h")
        self.detail_actual_time_spin.setDecimals(1)
        self.detail_actual_time_spin.setSingleStep(0.5)
        self.detail_actual_time_spin.setRange(0, 999)
        time_layout.addWidget(self.detail_estimated_time)
        time_layout.addStretch()
        time_layout.addWidget(self.detail_actual_time_label)
        time_layout.addWidget(self.detail_actual_time_spin)
        self.detail_layout.addLayout(time_layout)
        # ---------------------

        # --- 実績期間入力 ---
        actual_period_group = QGroupBox("実績期間:")
        actual_period_layout = QHBoxLayout()
        self.actual_start_date_edit = QDateEdit()
        self.actual_start_date_edit.setCalendarPopup(True)
        self.actual_start_date_edit.setDisplayFormat('yyyy/MM/dd')
        self.actual_start_date_edit.setFixedWidth(120) # 幅調整
        self.actual_end_date_edit = QDateEdit()
        self.actual_end_date_edit.setCalendarPopup(True)
        self.actual_end_date_edit.setDisplayFormat('yyyy/MM/dd')
        self.actual_end_date_edit.setFixedWidth(120) # 幅調整
        actual_period_layout.addWidget(QLabel("開始:"))
        actual_period_layout.addWidget(self.actual_start_date_edit)
        actual_period_layout.addWidget(QLabel("終了:"))
        actual_period_layout.addWidget(self.actual_end_date_edit)
        actual_period_layout.addStretch()
        actual_period_group.setLayout(actual_period_layout)
        self.detail_layout.addWidget(actual_period_group)
        # -------------------

        desc_group = QGroupBox("説明:")
        desc_layout = QVBoxLayout()
        self.detail_description = QLabel()
        self.detail_description.setWordWrap(True)
        desc_layout.addWidget(self.detail_description)
        desc_group.setLayout(desc_layout)
        self.detail_layout.addWidget(desc_group)
        comments_group = QGroupBox("コメント・メモ (進捗記録):")
        comments_layout = QVBoxLayout()
        self.comments_list = QTextEdit()
        self.comments_list.setReadOnly(True)
        comments_layout.addWidget(self.comments_list)
        comment_input_layout = QHBoxLayout()
        self.comment_input = QLineEdit()
        # ボタンテキストと接続先を変更
        add_comment_btn = QPushButton("コメント追加 (実績時間/期間も保存)")
        add_comment_btn.setObjectName("add_comment_btn") # オブジェクト名を設定
        add_comment_btn.clicked.connect(self.add_comment_and_save_actuals) # 新しいメソッドに接続
        comment_input_layout.addWidget(self.comment_input)
        comment_input_layout.addWidget(add_comment_btn)
        comments_layout.addLayout(comment_input_layout)
        comments_group.setLayout(comments_layout)
        self.detail_layout.addWidget(comments_group)
        button_layout = QHBoxLayout()
        self.edit_button = QPushButton("編集")
        self.edit_button.clicked.connect(self.edit_task)
        # --- 状態変更ボタンを追加 ---
        self.status_change_button = QPushButton("状態変更...")
        self.status_change_button.clicked.connect(self.change_selected_task_status)
        self.delete_button = QPushButton("削除")
        self.delete_button.clicked.connect(self.delete_task)
        button_layout.addWidget(self.edit_button)
        button_layout.addWidget(self.status_change_button)
        button_layout.addWidget(self.delete_button)
        self.detail_layout.addLayout(button_layout)
        self.detail_layout.addStretch()
        scroll_area.setWidget(self.detail_widget)
        detail_layout.addWidget(scroll_area)
        detail_panel_widget = QWidget() # 右パネル全体をウィジェットに
        detail_panel_widget.setLayout(detail_layout)
        # --- 右サイドここまで ---

        # スプリッター
        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(nav_widget)
        splitter.addWidget(task_widget)
        splitter.addWidget(detail_panel_widget) # 右パネルウィジェットを追加
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        splitter.setStretchFactor(2, 2)

        main_layout.addWidget(splitter)
        main_widget.setLayout(main_layout)
        self.setCentralWidget(main_widget)
        self.clear_detail_panel()
        
    # 日報生成ツールを開く関数を更新
    def open_daily_report(self):
        """日報生成ツールを開く"""
        try:
            # 選択されたタスクを取得
            selected_tasks = []
            for row in range(self.task_list.rowCount()):
                # 選択状態の行を確認
                if self.task_list.item(row, 0) and self.task_list.item(row, 0).isSelected():
                    # タスクのインデックスを取得
                    task_index = self.task_list.item(row, 1).data(Qt.UserRole)
                    if 0 <= task_index < len(self.tasks):
                        selected_tasks.append(self.tasks[task_index])
            
            # 選択されたタスクがなければ確認
            if not selected_tasks:
                reply = QMessageBox.question(
                    self, 
                    "タスク選択",
                    "タスクが選択されていません。現在表示されているすべてのタスクを使用しますか？",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No
                )
                
                if reply == QMessageBox.Yes:
                    # 現在表示されているすべてのタスクを使用
                    for row in range(self.task_list.rowCount()):
                        task_index = self.task_list.item(row, 1).data(Qt.UserRole)
                        if 0 <= task_index < len(self.tasks):
                            selected_tasks.append(self.tasks[task_index])
                else:
                    # 空のリストでダイアログを開く
                    pass
            
            # BacklogDailyReportAppのインスタンスを作成して表示
            self.daily_report_app = BacklogDailyReportApp(selected_tasks)
            self.daily_report_app.show()
        except Exception as e:
            QMessageBox.critical(self, "エラー", f"日報生成ツールの起動に失敗しました。\n\nエラー詳細: {str(e)}")

    def fetch_backlog_tasks(self):
        """Backlogからタスクを取得して更新"""
        if not self.backlog_connected:
            QMessageBox.warning(self, "Backlog接続エラー", "Backlogサービスに接続できません。設定を確認してください。")
            return

        try:
            backlog_tasks = self.backlog_service.get_tasks()
            # 既存のBacklogタスクのissue_keyをセットで保持
            existing_backlog_keys = {task.issue_key for task in self.tasks if task.source == 'backlog' and task.issue_key}
            added_count = 0
            updated_count = 0 # 更新されたタスク数をカウント（オプション）

            for task_data in backlog_tasks:
                issue_key = task_data.get('issue_key') # 安全にキーを取得
                if not issue_key:
                    print(f"警告: issue_key がないBacklogタスクデータが見つかりました: {task_data.get('title')}")
                    continue # issue_keyがないタスクはスキップ

                # 既存タスクを検索 (更新のため)
                existing_task = next((task for task in self.tasks if task.issue_key == issue_key), None)

                if existing_task:
                    # --- 既存タスクを更新 ---
                    # ここで更新するフィールドを決定する
                    # 例: タイトル、期限日、ステータス、説明、プロジェクトを更新
                    needs_update = False
                    if existing_task.title != task_data['title']:
                        existing_task.title = task_data['title']
                        needs_update = True
                    if existing_task.due_date != task_data['due_date']:
                        existing_task.due_date = task_data['due_date']
                        needs_update = True
                    if existing_task.status != task_data['status']:
                        existing_task.status = task_data['status']
                        needs_update = True
                    if existing_task.description != task_data['description']:
                        existing_task.description = task_data['description']
                        needs_update = True
                    if existing_task.project != task_data['project']:
                        old_project = existing_task.project
                        new_project = task_data['project']
                        existing_task.project = new_project
                        # プロジェクトリストの更新ロジック (編集時と同様)
                        if new_project and new_project not in self.projects:
                            self.projects.append(new_project)
                        if old_project and not any(t.project == old_project for t in self.tasks if t != existing_task):
                             try:
                                 self.projects.remove(old_project)
                             except ValueError: pass
                        needs_update = True
                    # URLも更新するなら追加
                    if existing_task.source_url != task_data['url']:
                         existing_task.source_url = task_data['url']
                         needs_update = True

                    if needs_update:
                        updated_count += 1
                    # -------------------------

                elif issue_key not in existing_backlog_keys:
                    # --- 新規タスクを追加 ---
                    new_task = Task(
                        title=task_data['title'],
                        due_date=task_data['due_date'],
                        status=task_data['status'],
                        repeat=None,
                        description=task_data['description'],
                        project=task_data['project'],
                        source='backlog',
                        issue_key=issue_key,
                        backlog_project_id=task_data.get('project_id'), # project_idも安全に取得
                        source_url=task_data['url']
                    )
                    self.tasks.append(new_task)
                    added_count += 1
                    if new_task.project and new_task.project not in self.projects:
                        self.projects.append(new_task.project)
            self.update_project_list()
            self.update_task_list()
            # 更新メッセージを改善
            message = f"Backlogタスクの同期が完了しました。\n\n"
            message += f"新規追加: {added_count}件\n"
            message += f"更新: {updated_count}件"
            QMessageBox.information(self, "Backlogタスク同期完了", message)
        except Exception as e:
            QMessageBox.critical(self, "Backlog更新エラー", f"Backlogタスクの取得に失敗しました。\n\nエラー詳細: {str(e)}")

    def open_backlog_settings(self):
        """Backlog設定ダイアログを開く"""
        dialog = BacklogSettingsDialog(self)
        dialog.exec_()

    def update_task_list(self):
        """QTableWidget にタスクリストを表示/更新する"""
        # --- フィルタリングロジック (変更なし) ---
        if self.current_filter == '今日のタスク':
            filtered_tasks = self.get_today_tasks()
            self.filter_label.setText('🗓️ 今日のタスク')
        elif self.current_filter == '未完了タスク':
             filtered_tasks = [task for task in self.tasks if not task.completed]
             self.filter_label.setText('🏃 未完了タスク')
        elif self.current_filter == '完了したタスク':
            filtered_tasks = [task for task in self.tasks if task.completed]
            self.filter_label.setText('✅ 完了したタスク')
        elif self.current_filter.startswith('プロジェクト:'):
            project = self.current_filter.replace('プロジェクト:', '').strip()
            filtered_tasks = [task for task in self.tasks if task.project == project]
            self.filter_label.setText(f'📂 プロジェクト: {project}')
        else:  # すべてのタスク
            filtered_tasks = self.tasks
            self.filter_label.setText('🗃️ すべてのタスク')

        # --- ソート: 状態（未完了優先）、期限日 ---
        filtered_tasks.sort(key=lambda x: (x.completed, x.due_date))

        # --- テーブル更新 ---
        self.task_list.setRowCount(0) # テーブルをクリア
        # シグナルの一時的なブロック (再帰呼び出し防止)
        self.task_list.blockSignals(True)
        # 以前の接続をクリア (重要: メモリリークや意図しない動作を防ぐ)
        for row, connections in list(self._checkbox_connections.items()):
            try:
                cb = self.task_list.cellWidget(row, 0)
                if cb:
                    for signal, handler in connections:
                        cb.stateChanged.disconnect(handler)
            except RuntimeError: # ウィジェットが既に削除されている場合など
                pass
        self._checkbox_connections.clear()


        for task in filtered_tasks:
            row_position = self.task_list.rowCount()
            self.task_list.insertRow(row_position)

            # --- 0: 完了 (チェックボックス) ---
            checkbox = QCheckBox()
            checkbox.setChecked(task.completed)
            # チェックボックスの状態変更をハンドルするラムダ関数を作成
            # row_position と task の元のインデックスをキャプチャ
            original_task_index = self.tasks.index(task)
            handler = lambda state, r=row_position, idx=original_task_index: self.handle_checkbox_change(state, r, idx)
            checkbox.stateChanged.connect(handler)
            # 接続を保存して後で切断できるようにする
            if row_position not in self._checkbox_connections:
                self._checkbox_connections[row_position] = []
            self._checkbox_connections[row_position].append((checkbox.stateChanged, handler))

            # チェックボックスを中央揃えにするためのコンテナウィジェット
            widget = QWidget()
            layout = QHBoxLayout(widget)
            layout.addWidget(checkbox)
            layout.setAlignment(Qt.AlignCenter)
            layout.setContentsMargins(0,0,0,0)
            widget.setLayout(layout)
            self.task_list.setCellWidget(row_position, 0, widget)


            # --- 1: タイトル ---
            title_item = QTableWidgetItem(task.title)
            title_item.setData(Qt.UserRole, original_task_index) # 元のリストでのインデックスを保存
            self.task_list.setItem(row_position, 1, title_item)

            # --- 2: 期限日 ---
            due_date_item = QTableWidgetItem(task.due_date)
            self.task_list.setItem(row_position, 2, due_date_item)

            # --- 3: 状態 ---
            status_item = QTableWidgetItem(task.status)
            self.task_list.setItem(row_position, 3, status_item)

            # --- 4: 繰り返し ---
            repeat_item = QTableWidgetItem(task.repeat_display_text())
            self.task_list.setItem(row_position, 4, repeat_item)

            # --- 行のスタイル (完了済みタスクはグレーアウト) ---
            if task.completed:
                for col in range(1, self.task_list.columnCount()): # チェックボックス以外の列
                    item = self.task_list.item(row_position, col)
                    if item:
                        item.setForeground(QColor(150, 150, 150))
                        # item.setBackground(QColor(240, 240, 240)) # 背景色も変える場合

        # シグナルのブロックを解除
        self.task_list.blockSignals(False)

        # 詳細パネルを更新 (現在の選択に基づいて)
        self.display_task_detail_from_selection()

    def handle_checkbox_change(self, state, row, task_index):
        """テーブル内のチェックボックスの状態が変更されたときに呼び出される"""
        if task_index < 0 or task_index >= len(self.tasks):
            print(f"エラー: 不正なタスクインデックス {task_index} (行 {row})")
            self.update_task_list() # リストを再同期
            return

        try:
            task = self.tasks[task_index]
            is_checked = (state == Qt.Checked)

            # タスクの状態を更新 (completed セッター経由で status も更新)
            task.completed = is_checked

            # テーブルの表示を更新 (状態列、文字色)
            status_item = self.task_list.item(row, 3)
            if status_item:
                status_item.setText(task.status)

            color = QColor(150, 150, 150) if is_checked else QColor(0, 0, 0)
            for col in range(1, self.task_list.columnCount()):
                item = self.task_list.item(row, col)
                if item:
                    item.setForeground(color)

            # 詳細パネルがこのタスクを表示している場合、詳細パネルも更新
            current_row = self.task_list.currentRow()
            if current_row == row:
                self.display_task_detail(task)

            # フィルタによってはリストの再構築が必要な場合がある
            if self.current_filter in ['未完了タスク', '完了したタスク', '今日のタスク']:
                 # QTimer.singleShot(0, self.update_task_list) # 遅延更新 (オプション)
                 self.update_task_list() # 即時更新

        except IndexError:
             print(f"エラー: チェックボックス変更処理中にインデックス {task_index} が範囲外になりました。")
             self.update_task_list() # リストを再同期

    def display_task_detail_from_selection(self):
        """テーブルで現在選択されている行に基づいて詳細パネルを表示する"""
        current_row = self.task_list.currentRow()
        if current_row < 0:
            self.clear_detail_panel()
            return

        task_index_item = self.task_list.item(current_row, 1) # タイトル列にインデックスを保存した
        if task_index_item is None:
             print(f"エラー: 行 {current_row} のタイトルアイテムが見つかりません。")
             self.clear_detail_panel()
             return

        task_index = task_index_item.data(Qt.UserRole)
        if task_index is None or task_index < 0 or task_index >= len(self.tasks):
            print(f"エラー: 行 {current_row} から無効なタスクインデックス {task_index} を取得しました。")
            self.clear_detail_panel()
            # リストの不整合の可能性があるため更新
            self.update_task_list()
            return

        try:
            task = self.tasks[task_index]
            self.display_task_detail(task)
        except IndexError:
            print(f"エラー: インデックス {task_index} でタスクの取得に失敗しました。")
            self.clear_detail_panel()
            self.update_task_list()

    def display_task_detail(self, task):
        """指定されたタスクオブジェクトの詳細を表示する"""
        self.detail_title.setText(task.title)
        self.detail_planned_period.setText(f"期限日: {task.due_date}")
        self.detail_status.setText(f"状態: {task.status}") # 状態を表示
        repeat_text = "繰り返し: " + task.repeat_text() if task.repeat else "繰り返し: なし"
        self.detail_repeat.setText(repeat_text)
        project_text = f"プロジェクト: {task.project}" if task.project else "プロジェクト: なし"
        self.detail_project.setText(project_text)
        self.detail_description.setText(task.description or "説明はありません")
        
        # 予定時間を表示
        self.detail_estimated_time.setText(f"予定時間: {task.estimated_time:.1f} h")
        
        # 実績時間を設定
        if hasattr(self, 'detail_actual_time_spin'):
            self.detail_actual_time_spin.setValue(task.actual_time)
            
        # 実績期間の日付を設定 (予定期間のデフォルト値を使用)
        try:
            # 実績開始日を設定：タスクに実績開始日がある場合はそれを使用、なければ予定開始日を使用
            if hasattr(self, 'actual_start_date_edit'):
                if task.actual_start_date:
                    # 既存の実績開始日があれば使用
                    date_parts = task.actual_start_date.split('/')
                    self.actual_start_date_edit.setDate(QDate(int(date_parts[0]), int(date_parts[1]), int(date_parts[2])))
                elif task.start_date:
                    # 実績開始日がなければ予定開始日を設定
                    date_parts = task.start_date.split('/')
                    self.actual_start_date_edit.setDate(QDate(int(date_parts[0]), int(date_parts[1]), int(date_parts[2])))
                else:
                    # どちらもなければ今日の日付
                    self.actual_start_date_edit.setDate(QDate.currentDate())
                    
            # 実績終了日を設定：タスクに実績終了日がある場合はそれを使用、なければ予定終了日(期限日)を使用
            if hasattr(self, 'actual_end_date_edit'):
                if task.actual_end_date:
                    # 既存の実績終了日があれば使用
                    date_parts = task.actual_end_date.split('/')
                    self.actual_end_date_edit.setDate(QDate(int(date_parts[0]), int(date_parts[1]), int(date_parts[2])))
                elif task.due_date:
                    # 実績終了日がなければ予定終了日を設定
                    date_parts = task.due_date.split('/')
                    self.actual_end_date_edit.setDate(QDate(int(date_parts[0]), int(date_parts[1]), int(date_parts[2])))
                else:
                    # どちらもなければ今日の日付
                    self.actual_end_date_edit.setDate(QDate.currentDate())
        except (ValueError, IndexError, AttributeError) as e:
            print(f"警告: 日付の設定中にエラーが発生しました: {e}")
            # エラーが発生した場合は今日の日付を設定
            if hasattr(self, 'actual_start_date_edit'):
                self.actual_start_date_edit.setDate(QDate.currentDate())
            if hasattr(self, 'actual_end_date_edit'):
                self.actual_end_date_edit.setDate(QDate.currentDate())

        if task.comments:
            self.comments_list.setPlainText("\n".join(task.comments))
        else:
            self.comments_list.setPlainText("コメントはありません")

        # コントロールを有効化
        self.edit_button.setEnabled(True)
        self.status_change_button.setEnabled(True) # 状態変更ボタンを有効化
        self.delete_button.setEnabled(True)
        self.comment_input.setEnabled(True)
        # ボタン名で検索 (より安全)
        add_comment_btn = self.detail_widget.findChild(QPushButton, "add_comment_btn")
        if add_comment_btn: add_comment_btn.setEnabled(True)

    def clear_detail_panel(self):
        """詳細パネルの内容をクリアし、コントロールを無効化する"""
        self.detail_title.setText("タスクを選択してください")
        self.detail_planned_period.setText("")
        self.detail_status.setText("") # 状態をクリア
        self.detail_repeat.setText("")
        self.detail_project.setText("")
        self.detail_description.setText("")
        self.comments_list.setPlainText("")
        self.comment_input.clear()
        # コントロールを無効化
        self.edit_button.setEnabled(False)
        self.status_change_button.setEnabled(False) # 状態変更ボタンを無効化
        self.delete_button.setEnabled(False)
        self.comment_input.setEnabled(False)
        add_comment_btn = self.detail_widget.findChild(QPushButton, "add_comment_btn")
        if add_comment_btn: add_comment_btn.setEnabled(False)

    def add_task(self):
        """新しいタスクを追加するダイアログを表示し、タスクリストに追加する"""
        dialog = AddTaskDialog(self, self.projects)
        if dialog.exec_():
            task_data = dialog.get_task_data()
            if not task_data['title'].strip():
                 QMessageBox.warning(self, "入力エラー", "タスクのタイトルは必須です。")
                 return

            new_task = Task(
                title=task_data['title'].strip(),
                start_date=task_data['start_date'], # 開始日を追加
                due_date=task_data['due_date'],     # 終了日(期限日)
                status=task_data['status'],
                repeat=task_data['repeat'],
                description=task_data['description'],
                project=task_data['project'],
                estimated_time=task_data['estimated_time'] # 予定時間を追加
                # 実績関連は新規追加時には設定しない
            )
            self.tasks.append(new_task)

            if new_task.project and new_task.project not in self.projects:
                self.projects.append(new_task.project)
                self.update_project_list() # プロジェクトリストも更新

            self.update_task_list() # テーブルを更新

            # 新しく追加されたタスクを選択状態にする (オプション)
            new_task_index = len(self.tasks) - 1
            for row in range(self.task_list.rowCount()):
                 item = self.task_list.item(row, 1) # タイトル列のアイテム
                 if item and item.data(Qt.UserRole) == new_task_index:
                     self.task_list.setCurrentCell(row, 0) # 行を選択
                     break

    def edit_task(self):
        """選択されているタスクを編集するダイアログを表示する"""
        current_row = self.task_list.currentRow()
        if current_row < 0:
            return

        task_index_item = self.task_list.item(current_row, 1)
        if task_index_item is None: return # 安全策
        task_index = task_index_item.data(Qt.UserRole)

        try:
            task = self.tasks[task_index]
        except IndexError:
            print(f"エラー: 編集のためのインデックス {task_index} が不正です。")
            self.update_task_list()
            return

        dialog = EditTaskDialog(self, self.projects, task)
        if dialog.exec_():
            task_data = dialog.get_task_data()
            if not task_data['title'].strip():
                 QMessageBox.warning(self, "入力エラー", "タスクのタイトルは必須です。")
                 return

            # タスクデータを更新
            task.title = task_data['title'].strip()
            task.start_date = task_data['start_date'] # 開始日を更新
            task.due_date = task_data['due_date']     # 終了日(期限日)を更新
            task.status = task_data['status'] # ステータスを更新
            task.repeat = task_data['repeat']
            task.description = task_data['description']
            task.estimated_time = task_data['estimated_time'] # 予定時間を更新
            # 実績関連は編集ダイアログでは更新しない (詳細パネルで行う)

            old_project = task.project
            new_project = task_data['project']
            task.project = new_project

            # プロジェクトリストの更新が必要かチェック
            project_changed = old_project != new_project
            needs_project_list_update = False
            if project_changed:
                 if new_project and new_project not in self.projects:
                     self.projects.append(new_project)
                     needs_project_list_update = True
                 if old_project and not any(t.project == old_project for t in self.tasks):
                      try:
                          self.projects.remove(old_project)
                          needs_project_list_update = True
                      except ValueError: pass # 無視

            if needs_project_list_update:
                self.update_project_list()

            self.update_task_list() # テーブル全体を更新するのが最も簡単

            # 編集された行を再選択
            for row in range(self.task_list.rowCount()):
                 item = self.task_list.item(row, 1)
                 if item and item.data(Qt.UserRole) == task_index:
                     self.task_list.setCurrentCell(row, 0)
                     break

    def change_selected_task_status(self):
        """選択されているタスクの状態を変更するドロップダウンを表示"""
        current_row = self.task_list.currentRow()
        if current_row < 0:
            return

        task_index_item = self.task_list.item(current_row, 1)
        if task_index_item is None: return
        task_index = task_index_item.data(Qt.UserRole)

        try:
            task = self.tasks[task_index]
        except IndexError:
            print(f"エラー: 状態変更のためのインデックス {task_index} が不正です。")
            self.update_task_list()
            return

        statuses = ["未着手", "進行中", "完了"]
        current_status_index = statuses.index(task.status) if task.status in statuses else 0

        new_status, ok = QInputDialog.getItem(
            self,
            "状態を変更",
            "新しい状態を選択してください:",
            statuses,
            current_status_index,
            False  # 編集不可
        )

        if ok and new_status and new_status != task.status:
            task.status = new_status
            # テーブルの該当行を更新
            # チェックボックスの状態も同期させる
            cb_widget = self.task_list.cellWidget(current_row, 0)
            if cb_widget:
                # コンテナウィジェットからチェックボックスを取得
                cb = cb_widget.findChild(QCheckBox)
                if cb:
                    # チェックボックスの状態変更シグナルを一時的に切断
                    connections = self._checkbox_connections.get(current_row, [])
                    for signal, handler in connections:
                        try:
                            cb.stateChanged.disconnect(handler)
                        except TypeError: pass # 接続されていない場合など
                    # チェックボックスの状態を設定
                    cb.setChecked(task.completed)
                    # シグナルを再接続
                    for signal, handler in connections:
                        try:
                            cb.stateChanged.connect(handler)
                        except TypeError: pass

            # 状態テキストを更新
            status_item = self.task_list.item(current_row, 3)
            if status_item:
                status_item.setText(task.status)

            # 文字色を更新
            color = QColor(150, 150, 150) if task.completed else QColor(0, 0, 0)
            for col in range(1, self.task_list.columnCount()):
                item = self.task_list.item(current_row, col)
                if item:
                    item.setForeground(color)

            # 詳細パネルを更新
            self.display_task_detail(task)

            # フィルタによってはリストの再構築が必要な場合がある
            if self.current_filter in ['未完了タスク', '完了したタスク', '今日のタスク']:
                 self.update_task_list()

    def delete_task(self):
        """選択されているタスクを削除する"""
        current_row = self.task_list.currentRow()
        if current_row < 0:
            return

        task_index_item = self.task_list.item(current_row, 1)
        if task_index_item is None: return
        task_index = task_index_item.data(Qt.UserRole)

        try:
            task = self.tasks[task_index]
        except IndexError:
            print(f"エラー: 削除のためのインデックス {task_index} が不正です。")
            self.update_task_list()
            return

        reply = QMessageBox.question(
            self, 'タスク削除',
            f'タスク "{task.title}" を削除しますか？\nこの操作は元に戻せません。',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            project_to_check = task.project
            # タスクリストから削除
            del self.tasks[task_index]

            # プロジェクトリストの更新が必要かチェック
            needs_project_update = False
            if project_to_check:
                 if not any(t.project == project_to_check for t in self.tasks):
                     try:
                         self.projects.remove(project_to_check)
                         needs_project_update = True
                     except ValueError: pass

            if needs_project_update:
                self.update_project_list()

            # テーブルから行を削除する前にインデックスを更新する必要があるか確認
            # QTableWidget では行を削除すると、それ以降の行の物理的なインデックスが変わるが、
            # 各アイテムに保存した元の task index (UserRole) は変わらない。
            # そのため、UserRole を更新する必要はないが、次の update_task_list で再構築される。
            # ここで即時反映させるために行を削除する。
            self.task_list.removeRow(current_row)

            # 削除後に選択がなくなったか、別の行が選択されたかで詳細パネルを更新
            if self.task_list.rowCount() == 0 or self.task_list.currentRow() < 0:
                 self.clear_detail_panel()
            else:
                 # 削除後、通常は次の行（または前の行）が選択される
                 self.display_task_detail_from_selection()

            # UserRole のインデックスがずれる可能性があるため、安全のためにリスト全体を更新するのが最も堅牢
            # self.update_task_list() # removeRow の代わりにこちらを使う選択肢もある

    def add_comment_and_save_actuals(self):
        """詳細パネルで入力されたコメント、実績時間、実績期間を選択中のタスクに保存する"""
        current_row = self.task_list.currentRow()
        if current_row < 0:
            return
        task_index_item = self.task_list.item(current_row, 1)
        if task_index_item is None: return
        task_index = task_index_item.data(Qt.UserRole)

        try:
            task = self.tasks[task_index]

            # 実績時間を保存 (ウィジェットが存在するか確認)
            if hasattr(self, 'detail_actual_time_spin'):
                actual_time = self.detail_actual_time_spin.value()
                task.actual_time = actual_time

            # 実績期間を保存 (ウィジェットが存在するか確認)
            if hasattr(self, 'actual_start_date_edit') and hasattr(self, 'actual_end_date_edit'):
                actual_start_qdate = self.actual_start_date_edit.date()
                actual_end_qdate = self.actual_end_date_edit.date()
                # QDateが有効かチェックしてから文字列に変換
                task.actual_start_date = actual_start_qdate.toString('yyyy/MM/dd') if actual_start_qdate.isValid() else None
                task.actual_end_date = actual_end_qdate.toString('yyyy/MM/dd') if actual_end_qdate.isValid() else None

            # コメントを追加 (空でも実績保存のために実行)
            comment_text = self.comment_input.text().strip()
            if comment_text:
                task.add_comment(comment_text) # Taskクラスのadd_commentを呼ぶ
                self.comment_input.clear()

            # コメント表示を更新 (ウィジェットが存在するか確認)
            if hasattr(self, 'comments_list'):
                self.comments_list.setPlainText("\n".join(task.comments))

            # 必要であれば、ここでタスクリストの表示を更新
            # self.update_task_list()

            # 保存したことをユーザーにフィードバック（任意）
            # print(f"実績を保存しました: 時間={task.actual_time}, 開始={task.actual_start_date}, 終了={task.actual_end_date}")

        except IndexError:
            print(f"エラー: コメント/実績保存のためのインデックス {task_index} が不正です。")
        except AttributeError as e:
            print(f"エラー: 必要な属性またはウィジェットが見つかりません: {e}")

    def add_project(self):
        """新しいプロジェクトを追加する"""
        project_name, ok = QInputDialog.getText(
            self, '新しいプロジェクト',
            'プロジェクト名を入力してください:'
        )
        if ok and project_name:
            project_name = project_name.strip()
            if project_name and project_name not in self.projects:
                self.projects.append(project_name)
                self.update_project_list() # サイドバーのリストを更新
            elif project_name in self.projects:
                 QMessageBox.information(self, "情報", f"プロジェクト '{project_name}' は既に存在します。")
            elif not project_name:
                 QMessageBox.warning(self, "入力エラー", "プロジェクト名は空にできません。")

    def update_project_list(self):
        """サイドバーのプロジェクトリストを更新する"""
        self.project_list.clear()
        # 'なし' や空文字列を除外してソート
        valid_projects = sorted([p for p in self.projects if p])
        self.project_list.addItems(valid_projects)

    def add_sample_tasks(self):
        """サンプルタスクを追加する (テスト用)"""
        # 日付フォーマット: YYYY/MM/DD
        today_dt = datetime.now()
        today = today_dt.strftime("%Y/%m/%d")
        yesterday = (today_dt - timedelta(days=1)).strftime("%Y/%m/%d")
        tomorrow = (today_dt + timedelta(days=1)).strftime("%Y/%m/%d")
        next_week_dt = today_dt + timedelta(days=7)
        next_week = next_week_dt.strftime("%Y/%m/%d")
        past_date_dt = today_dt - timedelta(days=2)
        past_date = past_date_dt.strftime("%Y/%m/%d")
        past_date_start = (past_date_dt - timedelta(days=3)).strftime("%Y/%m/%d") # 例: 過去の開始日

        # 今日期限のタスク (開始日、時間、実績期間も追加)
        self.tasks.append(Task(title='重要な会議の資料を準備する', due_date=today, start_date=yesterday, repeat=None,
                               description='経営会議用のプレゼン資料を作成し、上司にレビューを依頼する', status='進行中', project='ビジネス',
                               estimated_time=3.0, actual_time=1.5, actual_start_date=yesterday, actual_end_date=today))
        self.tasks.append(Task(title='週次レポートを提出する', due_date=today, start_date=today, repeat='weekly',
                               description='先週の進捗状況をまとめたレポートを部門長に提出する', status='完了', project='レポート作業',
                               estimated_time=2.0, actual_time=2.5, actual_start_date=today, actual_end_date=today))

        # 明日期限のタスク
        self.tasks.append(Task(title='クライアントとの打ち合わせ', due_date=tomorrow, start_date=tomorrow, repeat=None,
                               description='新規プロジェクトの提案について議論する', status='未着手', project='クライアント対応',
                               estimated_time=1.5)) # 実績はまだない

        # 1週間以内のタスク
        self.tasks.append(Task(title='月次予算の策定', due_date=next_week, start_date=today, repeat='monthly',
                               description='来月の部門予算を確定させる', status='未着手', project='財務',
                               estimated_time=8.0))
        self.tasks.append(Task(title='チームビルディング活動', due_date=next_week, start_date=tomorrow, repeat=None,
                               description='チームの結束力を高めるためのアクティビティを計画する', status='未着手', project='チーム管理',
                               estimated_time=4.0))

        # すでに過ぎた期限のタスク
        self.tasks.append(Task(title='バグ修正を完了する', due_date=past_date, start_date=past_date_start, repeat=None,
                               description='先週のリリースで発見された重大なバグの修正', status='進行中', project='開発',
                               estimated_time=5.0, actual_time=6.0, actual_start_date=past_date_start, actual_end_date=None)) # まだ完了していない
        
        # プロジェクトリストを更新
        for task in self.tasks:
            if task.project and task.project not in self.projects:
                self.projects.append(task.project)

    # --- フィルターメソッド ---
    def filter_today_tasks(self):
        self.current_filter = '今日のタスク'
        self.update_task_list()
        self.project_list.clearSelection()

    def filter_all_tasks(self):
        self.current_filter = 'すべてのタスク'
        self.update_task_list()
        self.project_list.clearSelection()

    def filter_incomplete_tasks(self):
        self.current_filter = '未完了タスク'
        self.update_task_list()
        self.project_list.clearSelection()

    def filter_completed_tasks(self):
        self.current_filter = '完了したタスク'
        self.update_task_list()
        self.project_list.clearSelection()

    def filter_by_project(self, item):
        project = item.text()
        self.current_filter = f'プロジェクト:{project}'
        self.update_task_list()
        # ナビゲーションボタンの選択をクリア
        for button in self.nav_buttons.values():
             button.setStyleSheet("") # スタイルをリセット

    def get_today_tasks(self):
        """今日が期限または期限切れの未完了タスクを取得"""
        today = datetime.now().strftime("%Y/%m/%d")
        return [
            task for task in self.tasks
            if not task.completed and task.due_date <= today
        ]

    # --- カレンダービュー (変更なし、ただし表示を少し調整) ---
    def show_calendar_view(self):
        calendar_dialog = QDialog(self)
        calendar_dialog.setWindowTitle('カレンダービュー')
        calendar_dialog.setMinimumSize(600, 500) # サイズ調整

        layout = QVBoxLayout(calendar_dialog)
        calendar = QCalendarWidget()
        layout.addWidget(calendar)

        date_task_list = QListWidget()
        date_label = QLabel('日付を選択してください')

        def date_clicked(date):
            selected_date = date.toString('yyyy/MM/dd')
            date_label.setText(f'🗓️ {selected_date} のタスク:') # 絵文字追加

            date_tasks = [task for task in self.tasks if task.due_date == selected_date]
            date_tasks.sort(key=lambda x: (x.completed, x.title))

            date_task_list.clear()
            if date_tasks:
                 for task in date_tasks:
                      status_icon = "✅" if task.completed else "☐" # アイコン変更
                      item_text = f"{status_icon} [{task.status}] {task.title}" # 状態も表示
                      item = QListWidgetItem(item_text)
                      if task.completed:
                          item.setForeground(QColor(150, 150, 150))
                      date_task_list.addItem(item)
            else:
                 date_task_list.addItem("この日のタスクはありません。")

        calendar.clicked.connect(date_clicked)
        layout.addWidget(date_label)
        layout.addWidget(date_task_list)
        close_button = QPushButton('閉じる')
        close_button.clicked.connect(calendar_dialog.accept)
        layout.addWidget(close_button)
        calendar_dialog.exec_()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    # アプリケーションのスタイルを設定 (オプション)
    # app.setStyle('Fusion')
    window = TaskManager()
    window.show()
    sys.exit(app.exec_())