from datetime import datetime, date
import traceback # エラー追跡用
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTextEdit, QPushButton, QLabel, QTableWidgetItem,
    QSplitter, QDialog, QLineEdit, QDateEdit, QCheckBox, QMessageBox, QInputDialog,
    QGroupBox, QScrollArea, QAbstractItemView, QHeaderView, QListWidget, QListWidgetItem,
    QDoubleSpinBox, QMenu, QAction # QMenu, QAction を追加
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QColor

# ローカルモジュールのインポート
from models.task_model import Task
from ui.dialogs.task_dialogs import AddTaskDialog, EditTaskDialog
from backlogdaily import BacklogDailyReportApp
from services.backlog_service import BacklogService
from ui.dialogs.setting_dialog import BacklogSettingsDialog
from ui.dialogs.reminder_dialog import ReminderSettingsDialog
from services.reminder_service import ReminderService
# --- データベースマネージャーのインポート ---
import database.database_manager as db_manager
import database.reminder_manager as reminder_manager

# --- TaskManager リマインダー機能のインポート ---
from task_manager_reminder import open_reminder_settings, on_reminder_triggered, update_reminder_settings, cleanup_reminder_service, validate_and_prepare_tasks_for_reminder

# --- Helper function for date formatting ---
def format_backlog_date(date_str):
    """Backlogの日付文字列 (YYYY/MM/DDTHH:MM:SSZ, YYYY-MM-DDTHH:MM:SSZ, or YYYY-MM-DD) を YYYY/MM/DD にフォーマットする"""
    if not date_str:
        return ""
    parsed = False
    dt = None # dt を初期化
    # 1. Try parsing YYYY/MM/DDTHH:MM:SSZ format
    try:
        dt = datetime.strptime(date_str, '%Y/%m/%dT%H:%M:%SZ')
        parsed = True
    except ValueError:
        pass # Try next format

    # 2. Try parsing ISO 8601 format (YYYY-MM-DDTHH:MM:SSZ) if not parsed yet
    if not parsed:
        try:
            dt = datetime.strptime(date_str, '%Y-%m-%dT%H:%M:%SZ')
            parsed = True
        except ValueError:
            pass # Try next format

    # 3. Try parsing YYYY-MM-DD format if not parsed yet
    if not parsed:
        try:
            dt = datetime.strptime(date_str, '%Y-%m-%d')
            parsed = True
        except ValueError:
            pass # Parsing failed for all known formats

    # If parsed successfully, format and return
    if parsed and dt:
        return dt.strftime('%Y-%m-%d')
    else:
        # If parsing failed for all formats, print warning and return original
        print(f"警告: 認識できない日付形式です: {date_str}。元の値を保持します。")
        return date_str # または None を返すなど、エラー処理方針による

# --- TaskManager ---
class TaskManager(QMainWindow):
    def __init__(self):
        super().__init__()
        # メニューバーの作成
        self.setup_menu_bar()
        
        # 中央ウィジェット
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # メインレイアウト
        main_layout = QVBoxLayout(central_widget)
        
        self.setWindowTitle('タスク管理ツール')
        self.setGeometry(100, 100, 1200, 700)
        # self.tasks = [] # DBからロードするのでコメントアウト
        self.current_filter = 'すべてのタスク'
        # self.projects = [] # load_tasks_from_db で初期化するのでコメントアウト
        # QTableWidget のセルウィジェットの変更シグナル接続を管理するための辞書
        self._checkbox_connections = {}

        # BacklogServiceの初期化
        try:
            self.backlog_service = BacklogService()
            self.backlog_connected = True
        except Exception as e:
            self.backlog_connected = False
            print(f"Backlog接続エラー: {str(e)}")

        # --- データベース初期化 ---
        db_manager.init_db()
        # --- タスクをDBからロード ---
        self.load_tasks_from_db() # tasks と projects をロード
        # 遅延タスクの状態をチェックし更新        self.check_and_update_delayed_tasks()
          # --- リマインダーサービスの初期化 ---
        # タスクの検証と準備
        self.validate_and_prepare_tasks_for_reminder()
          # データベースからリマインダー設定を読み込む
        reminder_settings = reminder_manager.get_reminder_settings()
        from services.reminder_service import ReminderSettings
        # カスタム設定も読み込む
        from services.reminder_service import load_custom_reminder_settings
        custom_timing = load_custom_reminder_settings()
        
        settings = ReminderSettings(
            enabled=reminder_settings['enabled'],
            default_timing=reminder_settings['default_timing'],
            custom_timing=custom_timing
        )
          # リマインダーサービスの初期化
        print(f"リマインダーサービスを初期化します。設定: enabled={reminder_settings['enabled']}, default_timing={reminder_settings['default_timing']}, カスタム設定数: {len(custom_timing)}件")
        self.reminder_service = ReminderService(self.tasks)
        self.reminder_service.update_settings(settings)  # 読み込んだ設定で更新
        self.reminder_service.start()
        # リマインダーシグナルとスロットを接続
        self.reminder_service.connect_reminder_signal(self.on_reminder_triggered)
        print("リマインダーサービスの初期化が完了しました")
        self.setup_ui()
        self.update_task_list() # UIにロードしたタスクを表示

    # リマインダー関連メソッドを追加
    open_reminder_settings = open_reminder_settings
    on_reminder_triggered = on_reminder_triggered
    validate_and_prepare_tasks_for_reminder = validate_and_prepare_tasks_for_reminder
    
    def closeEvent(self, event):
        """アプリケーション終了時のイベント処理"""
        # リマインダーサービスのクリーンアップ
        cleanup_reminder_service(self)
        super().closeEvent(event)

    def setup_ui(self):
        """UIのセットアップ"""
        self.setWindowTitle('タスク管理ツール')
        
        # メニューバーの作成
        self.setup_menu_bar()
        
        # 中央ウィジェット
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # メインレイアウト
        main_layout = QVBoxLayout(central_widget)

        # --- 左サイドバー (変更なし) ---
        nav_layout = QVBoxLayout()
        nav_layout.addWidget(QLabel('📌 ナビゲーション'))
        self.nav_buttons = {}
        nav_items = {
            '今日のタスク': self.filter_today_tasks,
            'すべてのタスク': self.filter_all_tasks,
            '未完了タスク': self.filter_incomplete_tasks, # 未完了フィルタを追加
            '完了したタスク': self.filter_completed_tasks,
        }
        for label, func in nav_items.items():
            button = QPushButton(label)
            button.clicked.connect(func)
            nav_layout.addWidget(button)
            self.nav_buttons[label] = button        # Backlog関連のボタンを追加
        nav_layout.addWidget(QLabel('🔄 Backlog 連携'))
        refresh_backlog_btn = QPushButton('Backlogタスク更新')
        refresh_backlog_btn.clicked.connect(self.fetch_backlog_tasks)
        nav_layout.addWidget(refresh_backlog_btn)

        backlog_settings_btn = QPushButton('Backlog設定')
        backlog_settings_btn.clicked.connect(self.open_backlog_settings)
        nav_layout.addWidget(backlog_settings_btn)
        
        # リマインダー設定ボタンを追加
        nav_layout.addWidget(QLabel('⏰ リマインド設定'))
        reminder_settings_btn = QPushButton('リマインド設定')
        reminder_settings_btn.clicked.connect(self.open_reminder_settings)
        nav_layout.addWidget(reminder_settings_btn)

        nav_layout.addWidget(QLabel('📂 プロジェクト'))
        self.project_list = QListWidget() # QListWidgetのまま
        self.project_list.setContextMenuPolicy(Qt.CustomContextMenu) # 右クリックメニューを有効化
        self.project_list.customContextMenuRequested.connect(self.show_project_context_menu) # 右クリックシグナルを接続
        self.project_list.itemClicked.connect(self.filter_by_project)
        nav_layout.addWidget(self.project_list)
        self.update_project_list() # Load後なのでここで呼ぶ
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
        self.task_list.setSelectionMode(QAbstractItemView.ExtendedSelection) # 複数選択モードを有効化
        self.task_list.setEditTriggers(QAbstractItemView.NoEditTriggers) # 直接編集不可
        self.task_list.verticalHeader().setVisible(False) # 垂直ヘッダー非表示
        # 右クリックメニューのためにcontextMenuEventを設定
        self.task_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.task_list.customContextMenuRequested.connect(self.show_task_context_menu)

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
        # QTextEdit から QListWidget に変更
        self.comments_list = QListWidget()
        self.comments_list.setContextMenuPolicy(Qt.CustomContextMenu)  # 右クリックメニューを有効化
        self.comments_list.customContextMenuRequested.connect(self.show_comment_context_menu)  # 右クリックメニューハンドラを接続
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
        central_widget.setLayout(main_layout)
        self.setCentralWidget(central_widget)       
        self.clear_detail_panel()
        
    def setup_menu_bar(self):
        """メニューバーをセットアップする"""
        menu_bar = self.menuBar()

        # ファイルメニュー
        file_menu = menu_bar.addMenu('ファイル')
        
        # Backlog設定
        settings_action = QAction('Backlog設定', self)
        settings_action.triggered.connect(self.open_backlog_settings)
        file_menu.addAction(settings_action)
        
        # リマインダー設定
        reminder_settings_action = QAction('リマインダー設定', self)
        reminder_settings_action.triggered.connect(self.open_reminder_settings)
        file_menu.addAction(reminder_settings_action)
        
        # 区切り線
        file_menu.addSeparator()
        
        # 終了
        exit_action = QAction('終了', self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # デバッグメニュー
        debug_menu = menu_bar.addMenu("デバッグ")
        
        # ログ表示アクション
        log_action = QAction("ログを表示", self)
        log_action.triggered.connect(self.show_log)
        debug_menu.addAction(log_action)
        
        # 設定表示アクション
        settings_action = QAction("設定を表示", self)
        settings_action.triggered.connect(self.show_settings)
        debug_menu.addAction(settings_action)
        
        # リマインダー手動チェック
        check_reminder_action = QAction('リマインダーチェックを実行', self)
        check_reminder_action.triggered.connect(self.debug_reminder_check)
        debug_menu.addAction(check_reminder_action)
        
        # リマインダー状態確認
        reminder_status_action = QAction('リマインダー状態確認', self)
        reminder_status_action.triggered.connect(self.show_reminder_status)
        debug_menu.addAction(reminder_status_action)

    def load_tasks_from_db(self):
        """データベースからタスクをロードし、プロジェクトリストを更新する"""
        self.tasks = db_manager.get_all_tasks()
        # ロードしたタスクからプロジェクトリストを再構築
        self.projects = sorted(list(set(task.project for task in self.tasks if task.project)))
        print(f"ロードされたプロジェクト: {self.projects}")
        # setup_ui 内の update_project_list() 呼び出しは load 後に行われるため、
        # ここで明示的に呼ぶ必要はない。

    def check_and_update_delayed_tasks(self):
            """
            今日日付が予定期間の終了日を超過しており、かつ未完了のタスクの状態を「遅延」に更新する。
            """
            today = date.today()
            updated_count = 0
            tasks_to_update_in_db = []

            for task in self.tasks:
                # 未完了かつ、完了以外のステータス（未着手、進行中など）であり、かつ遅延ではないタスクを対象とする
                if not task.completed and task.status != '遅延':
                    # due_date が datetime.date または datetime.datetime オブジェクトであることを確認
                    if isinstance(task.due_date, (date, datetime)):
                        # 日付部分のみを比較
                        if task.due_date.date() < today:
                            # 状態を「遅延」に更新
                            task.status = '遅延'
                            tasks_to_update_in_db.append(task)
                            updated_count += 1
                    # due_date が文字列の場合の処理（必要であれば追加）
                    # 現在の load_tasks_from_db は datetime オブジェクトに変換しているため、ここでは不要と判断

            # データベースをまとめて更新
            if tasks_to_update_in_db:
                print(f"遅延タスクを更新中: {len(tasks_to_update_in_db)}件")
                for task in tasks_to_update_in_db:
                    if not db_manager.update_task(task):
                        print(f"警告: タスク '{task.title}' (ID: {task.db_id}) の遅延状態へのDB更新に失敗しました。")
                print("遅延タスクの更新完了。")

            return updated_count

    # 日報生成ツールを開く関数を更新
    def open_daily_report(self):
        """日報生成ツールを開く"""
        try:
            # 選択されたタスクを取得
            selected_tasks = []
            selected_rows = self.task_list.selectionModel().selectedRows()

            if selected_rows:
                for index in selected_rows:
                    row = index.row()
                    # タスクのインデックスを取得 (UserRoleから)
                    task_index_item = self.task_list.item(row, 1) # タイトル列にインデックスを保存している
                    if task_index_item:
                        task_index = task_index_item.data(Qt.UserRole)
                        # UserRoleから取得したインデックスが有効かチェック
                        if task_index is not None and 0 <= task_index < len(self.tasks):
                             selected_tasks.append(self.tasks[task_index])
                        else:
                             print(f"警告: 日報生成で無効なタスクインデックス {task_index} (行: {row})")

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
                        task_index_item = self.task_list.item(row, 1)
                        if task_index_item:
                            task_index = task_index_item.data(Qt.UserRole)
                            if task_index is not None and 0 <= task_index < len(self.tasks):
                                selected_tasks.append(self.tasks[task_index])
                else:
                    # 空のリストでダイアログを開く
                    pass

            # BacklogDailyReportAppのインスタンスを作成して表示
            self.daily_report_app = BacklogDailyReportApp(selected_tasks)
            self.daily_report_app.show()
        except Exception as e:
            QMessageBox.critical(self, "エラー", f"日報生成ツールの起動に失敗しました。\n\nエラー詳細: {str(e)}")
            traceback.print_exc() # 詳細なエラーをコンソールに出力

    def fetch_backlog_tasks(self):
        """Backlogからタスクを取得して更新"""
        if not self.backlog_connected:
            QMessageBox.warning(self, "Backlog接続エラー", "Backlogサービスに接続できません。設定を確認してください。")
            return

        try:
            backlog_tasks_data = self.backlog_service.get_tasks()
            # 既存のBacklogタスクのissue_keyをセットで保持
            existing_backlog_keys = {task.issue_key for task in self.tasks if task.source == 'backlog' and task.issue_key}
            added_count = 0
            updated_count = 0

            for task_data in backlog_tasks_data:
                issue_key = task_data.get('issue_key')
                if not issue_key:
                    print(f"警告: issue_key がないBacklogタスクデータが見つかりました: {task_data.get('title')}")
                    continue

                # 既存タスクをメモリ内で検索
                existing_task = next((task for task in self.tasks if task.issue_key == issue_key), None)

                # --- 日付とその他のデータを準備 ---
                formatted_due_date_str = format_backlog_date(task_data.get('due_date'))
                # _dict_to_task を使って日付文字列を datetime オブジェクトに変換
                temp_task_for_parsing = db_manager._dict_to_task({
                    'due_date': formatted_due_date_str,
                    'start_date': None, # 他の日付も必要なら追加
                    'actual_start_date': None,
                    'actual_end_date': None,
                    'creation_date': None,
                    'repeat': None, # 'repeat' キーを追加
                    # ダミーの必須フィールド
                    'id': -1, 'title': '', 'status': '', 'estimated_time': 0, 'actual_time': 0
                })
                new_due_date_obj = temp_task_for_parsing.due_date
                new_title = task_data['title']
                new_status = task_data['status']
                new_description = task_data['description']
                new_project = task_data['project']
                new_url = task_data['url']
                new_project_id = task_data.get('project_id')

                if existing_task:
                    # --- 既存タスクを更新 ---
                    needs_update = False
                    if existing_task.title != new_title:
                        existing_task.title = new_title
                        needs_update = True
                    if existing_task.due_date != new_due_date_obj:
                        existing_task.due_date = new_due_date_obj
                        needs_update = True
                    if existing_task.status != new_status:
                        existing_task.status = new_status
                        needs_update = True
                    if existing_task.description != new_description:
                        existing_task.description = new_description
                        needs_update = True
                    if existing_task.project != new_project:
                        old_project = existing_task.project
                        existing_task.project = new_project
                        # プロジェクトリストの更新はDB更新成功後に行う
                        needs_update = True
                    if existing_task.source_url != new_url:
                         existing_task.source_url = new_url
                         needs_update = True
                    # Backlog Project ID も更新する場合
                    if existing_task.backlog_project_id != new_project_id:
                        existing_task.backlog_project_id = new_project_id
                        needs_update = True

                    if needs_update:
                        # --- DB更新 ---
                        if db_manager.update_task(existing_task):
                            updated_count += 1
                            # プロジェクトリストの更新 (メモリ上)
                            if existing_task.project != new_project: # プロジェクトが変わった場合のみ
                                if new_project and new_project not in self.projects:
                                    self.projects.append(new_project)
                                    self.projects.sort()
                                if old_project and not any(t.project == old_project for t in self.tasks if t != existing_task):
                                     try:
                                         self.projects.remove(old_project)
                                     except ValueError: pass
                        else:
                            print(f"警告: タスク '{existing_task.title}' ({issue_key}) のDB更新に失敗しました。")
                            # 必要であればメモリ上の変更を元に戻す処理を追加
                    # -------------------------

                elif issue_key not in existing_backlog_keys:
                    # --- 新規タスクを追加 ---
                    new_task = Task(
                        title=new_title,
                        due_date=new_due_date_obj,
                        status=new_status,
                        repeat=None,
                        description=new_description,
                        project=new_project,
                        source='backlog',
                        issue_key=issue_key,
                        backlog_project_id=new_project_id,
                        source_url=new_url
                        # estimated_time など、Backlog API から取得できる他の属性も設定
                    )
                    # --- DBに追加 (重複チェックは add_task 内で行われる) ---
                    new_task_id = db_manager.add_task(new_task)
                    if new_task_id:
                        new_task.db_id = new_task_id # DB IDをセット
                        self.tasks.append(new_task) # メモリ上のリストにも追加
                        added_count += 1
                        if new_task.project and new_task.project not in self.projects:
                            self.projects.append(new_task.project)
                            self.projects.sort() # プロジェクトリストをソート

            # Backlog同期後はUIを更新
            self.update_project_list() # プロジェクトリストUI更新
            self.update_task_list() # タスクリストUI更新
            # 更新メッセージを改善
            message = f"Backlogタスクの同期が完了しました。\n\n"
            message += f"新規追加: {added_count}件\n"
            message += f"更新: {updated_count}件"
            QMessageBox.information(self, "Backlogタスク同期完了", message)

        except Exception as e:
            # エラーの詳細を出力
            print("Backlogタスクの取得または処理中にエラーが発生しました:")
            traceback.print_exc() # スタックトレースを出力
            QMessageBox.critical(self, "Backlog更新エラー", f"Backlogタスクの取得または処理に失敗しました。\n\nエラー詳細: {str(e)}")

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
            project_name = self.current_filter.replace('プロジェクト:', '').strip()
            
            filtered_tasks = []
            for task in self.tasks:
                if task.project == project_name:
                    filtered_tasks.append(task)
                    continue
                
                if task.project and task.project.lower() == project_name.lower():
                    filtered_tasks.append(task)
                    continue
                
                if task.project and ''.join(task.project.split()) == ''.join(project_name.split()):
                    filtered_tasks.append(task)
                    continue
                            

            self.filter_label.setText(f'📂 プロジェクト: {project_name}')
        else: # すべてのタスク
            filtered_tasks = self.tasks
            self.filter_label.setText('🗃️ すべてのタスク')

        # --- ソートロジック (変更)以下は同じ ---
        def sort_key(task):
            # 完了タスクは最後に表示
            completion_order = 1 if task.completed else 0
            # 期限日がないタスクは最後に表示
            if task.due_date is None:
                due_date_order = datetime.max
            elif isinstance(task.due_date, (datetime, date)):
                due_date_order = task.due_date
            else:
                # 文字列など他の型の場合は、文字列として扱う
                # 他の日付よりも後に表示されるようにする
                due_date_order = datetime.max
            # タイトルでソート
            title_order = task.title if task.title else ""
            return (completion_order, due_date_order, title_order)

        filtered_tasks.sort(key=sort_key)

        # --- QTableWidget の更新 ---
        self.task_list.setRowCount(len(filtered_tasks))
        # 既存のシグナル接続を解除
        for row, col in self._checkbox_connections:
             try:
                 self.task_list.cellWidget(row, col).stateChanged.disconnect(self._checkbox_connections[(row, col)])
             except (TypeError, RuntimeError):
                 pass # 既に接続が解除されているか、ウィジェットが存在しない場合

        for row, task in enumerate(filtered_tasks):
            # 完了チェックボックス
            checkbox = QCheckBox()
            checkbox.setChecked(task.completed)
            # ラムダ式でタスクのインデックスを渡す
            # 接続を管理するために、接続オブジェクトを保存
            connection = lambda state, r=row, t_idx=self.tasks.index(task): self.handle_checkbox_change(state, r, t_idx)
            checkbox.stateChanged.connect(connection)
            self._checkbox_connections[(row, 0)] = connection # 接続を保存
            self.task_list.setCellWidget(row, 0, checkbox)

            # タイトル (UserRoleにタスクの元のインデックスを保存)
            title_item = QTableWidgetItem(task.title)
            title_item.setData(Qt.UserRole, self.tasks.index(task)) # 元のリストでのインデックスを保存
            self.task_list.setItem(row, 1, title_item)

            # 期限日
            due_date_str = ''
            if task.due_date:
                if isinstance(task.due_date, (datetime, date)):
                    due_date_str = task.due_date.strftime('%Y/%m/%d')
                elif isinstance(task.due_date, str):
                    due_date_str = task.due_date
                else:
                    print(f"警告: タスク '{task.title}' の期限日が不正な型です: {type(task.due_date)}")
            due_date_item = QTableWidgetItem(due_date_str)
            self.task_list.setItem(row, 2, due_date_item)

            # 状態
            status_item = QTableWidgetItem(task.status)
            self.task_list.setItem(row, 3, status_item)

            # 繰り返し
            repeat_item = QTableWidgetItem(task.repeat_display_text())
            self.task_list.setItem(row, 4, repeat_item)

            # 完了したタスクの行を灰色にする
            if task.completed:
                for col in range(self.task_list.columnCount()):
                    item = self.task_list.item(row, col)
                    if item:
                        item.setForeground(QColor(150, 150, 150)) # 灰色に設定
                    # チェックボックスウィジェットは個別にスタイル設定が必要ならここに追加        # 現在表示しているタスクを記憶
        current_task = self.current_detail_task
        
        # 選択状態をクリア
        self.task_list.clearSelection()
        
        # 詳細パネルをクリア (current_task が None のときのみ)
        if not current_task:
            self.clear_detail_panel()
            
        self._checkbox_connections.clear() # 辞書をクリア
        print("タスクリストUIを更新しました。")
        
        # 現在表示しているタスクがあれば詳細パネルを再表示
        if current_task:
            # データベースから最新状態を取得するため、同じIDのタスクを探す
            for task in self.tasks:
                if hasattr(task, 'db_id') and hasattr(current_task, 'db_id') and task.db_id == current_task.db_id:
                    self.display_task_detail(task)
                    break
                    
        # リマインダーサービスのタスクリストを更新
        update_reminder_settings(self)
    def handle_checkbox_change(self, state, row, task_index):
        """タスクリストのチェックボックスの状態変更を処理する"""
        # task_index は self.tasks リスト内での元のインデックス
        if 0 <= task_index < len(self.tasks):
            task = self.tasks[task_index]
            is_completed = state == Qt.Checked
            task.completed = is_completed
            
            # 繰り返しタスクの処理: 完了した場合、新しいタスクを作成する
            if is_completed and task.repeat:
                # 次回の繰り返し日を取得
                next_due_date = task.get_next_repeat_date()
                if next_due_date:
                    # 完了したタスクを保存
                    db_manager.update_task(task)
                    
                    # 新しい繰り返しタスクのためにコメントを付ける
                    task.add_comment(f"次回の繰り返しタスクを作成: {next_due_date.strftime('%Y/%m/%d')}")
                    
                    # 完了したタスクのステータスを「完了」のままにする
                    # 新しい繰り返しタスクを作成（同じプロパティを持つが、日付は次回に更新）
                    new_task = Task(
                        title=task.title,
                        due_date=next_due_date,
                        repeat=task.repeat,
                        description=task.description,
                        status='未着手',  # 新しいタスクは「未着手」にする
                        project=task.project,
                        estimated_time=task.estimated_time,
                        actual_time=0.0,  # 実績時間はリセット
                        start_date=task.start_date,  # 開始日は同じにする（必要に応じて調整）
                        source=task.source,
                        issue_key=task.issue_key,
                        backlog_project_id=task.backlog_project_id,
                        source_url=task.source_url
                    )
                    
                    # 新しいタスクをデータベースに追加
                    new_task_id = db_manager.add_task(new_task)
                    if new_task_id:
                        new_task.db_id = new_task_id
                        self.tasks.append(new_task)
                        print(f"繰り返しタスク '{task.title}' の次回タスクを作成しました。期限: {next_due_date.strftime('%Y/%m/%d')}")
                    else:
                        print(f"警告: 繰り返しタスク '{task.title}' の次回タスク作成に失敗しました。")
            
            # 通常のタスク（繰り返しなし）か、繰り返しタスクのステータス変更のみの場合
            elif not (is_completed and task.repeat):
                if db_manager.update_task(task):
                    print(f"タスク '{task.title}' の完了状態を更新しました: {task.completed}")
                else:
                    print(f"警告: タスク '{task.title}' の完了状態のDB更新に失敗しました。")
            
            # UIを更新して完了タスクを灰色にするなどの表示を反映
            self.update_task_list()
        else:
            print(f"警告: 無効なタスクインデックス {task_index} でチェックボックス変更が発生しました。")


    def display_task_detail_from_selection(self):
        """タスクリストで選択されたタスクの詳細を表示する"""
        # 現在選択されている行を取得
        current_row = self.task_list.currentRow()
        
        # 選択された行がない場合は詳細パネルをクリア
        if current_row < 0:
            self.clear_detail_panel()
            return
            
        # タイトル列のアイテムからタスクのインデックスを取得
        title_item = self.task_list.item(current_row, 1)
        if not title_item:
            self.clear_detail_panel()
            return
            
        # UserRoleに保存した元のインデックスを取得
        task_index = title_item.data(Qt.UserRole)
        
        # インデックスが有効かチェック
        if task_index is not None and 0 <= task_index < len(self.tasks):
            # 対応するタスクを取得して詳細パネルに表示
            task = self.tasks[task_index]
            self.display_task_detail(task)
            print(f"タスク詳細表示: '{task.title}' (インデックス: {task_index})")
        else:
            print(f"警告: 無効なタスクインデックス {task_index} が選択されました（行: {current_row}）")
            self.clear_detail_panel()


    def display_task_detail(self, task):
        """指定されたタスクの詳細を右サイドパネルに表示する"""
        self.detail_title.setText(task.title)
        # 予定期間の表示を更新
        planned_period_text = ""
        if task.start_date and task.due_date:
            # 開始日と期限日の両方がある場合
            start_date_str = task.start_date.strftime('%Y/%m/%d') if hasattr(task.start_date, 'strftime') else str(task.start_date)
            due_date_str = task.due_date.strftime('%Y/%m/%d') if hasattr(task.due_date, 'strftime') else str(task.due_date)
            planned_period_text = f"予定期間: {start_date_str} - {due_date_str}"
        elif task.due_date:
            # 期限日のみある場合
            due_date_str = task.due_date.strftime('%Y/%m/%d') if hasattr(task.due_date, 'strftime') else str(task.due_date)
            planned_period_text = f"期限日: {due_date_str}"
        elif task.start_date:
            # 開始日のみある場合
            start_date_str = task.start_date.strftime('%Y/%m/%d') if hasattr(task.start_date, 'strftime') else str(task.start_date)
            planned_period_text = f"開始日: {start_date_str}"
        self.detail_planned_period.setText(planned_period_text)

        self.detail_status.setText(f"状態: {task.status}")
        self.detail_repeat.setText(f"繰り返し: {task.repeat_display_text()}")
        self.detail_project.setText(f"プロジェクト: {task.project if task.project else 'なし'}")

        # --- 以下は元のコードと同じ ---
        # 時間表示を更新
        estimated_text = f"予定時間: {task.estimated_time} h" if task.estimated_time is not None else "予定時間: 未設定"
        self.detail_estimated_time.setText(estimated_text)
        self.detail_actual_time_spin.setValue(task.actual_time if task.actual_time is not None else 0.0)

        # 実績期間の表示と編集
        self.actual_start_date_edit.setDate(task.actual_start_date if task.actual_start_date else QDate.currentDate())
        
        # タスクが完了している場合のみ終了日を有効にする
        if task.completed:
            self.actual_end_date_edit.setEnabled(True)
            self.actual_end_date_edit.setDate(task.actual_end_date if task.actual_end_date else QDate.currentDate())
        else:
            # 未完了タスクは終了日を無効にし、空にする
            self.actual_end_date_edit.setEnabled(False)
            self.actual_end_date_edit.setDate(QDate())
        
        # 日付がNoneの場合は無効な日付を設定して表示をクリア
        if task.actual_start_date is None:
             self.actual_start_date_edit.setDate(QDate())

        self.detail_description.setText(task.description)
        
        # コメント表示を更新 - QListWidgetを使用
        self.comments_list.clear()
        for comment in task.comments:
            # コメントの表示形式を作成
            timestamp_str = comment['timestamp'].strftime('%Y/%m/%d %H:%M')
            comment_text = f"{timestamp_str} - {comment['text']}"
            
            # リストアイテムを作成
            item = QListWidgetItem(comment_text)
            # UserRoleにコメントIDを保存（操作時に使用）
            item.setData(Qt.UserRole, comment.get('id'))
            self.comments_list.addItem(item)

        # 編集・削除ボタンを有効化
        self.edit_button.setEnabled(True)
        self.status_change_button.setEnabled(True)
        self.delete_button.setEnabled(True)
        # コメント入力関連を有効化
        self.comment_input.setEnabled(True)
        self.findChild(QPushButton, "add_comment_btn").setEnabled(True) # オブジェクト名でボタンを取得
        self.detail_actual_time_spin.setEnabled(True)
        self.actual_start_date_edit.setEnabled(True)

        # 現在表示しているタスクを保持
        self.current_detail_task = task


    def clear_detail_panel(self):
        """右サイドの詳細パネルをクリアする"""
        self.detail_title.setText("タスクが選択されていません")
        self.detail_planned_period.setText("")
        self.detail_status.setText("")
        self.detail_repeat.setText("")
        self.detail_project.setText("")
        self.detail_estimated_time.setText("")
        self.detail_actual_time_spin.setValue(0.0)
        self.actual_start_date_edit.setDate(QDate()) # 無効な日付を設定
        self.actual_end_date_edit.setDate(QDate())   # 無効な日付を設定
        self.detail_description.setText("")
        self.comments_list.clear()
        self.comment_input.clear()

        # 編集・削除ボタンを無効化
        self.edit_button.setEnabled(False)
        self.status_change_button.setEnabled(False)
        self.delete_button.setEnabled(False)
        # コメント入力関連を無効化
        self.comment_input.setEnabled(False)
        add_comment_btn = self.findChild(QPushButton, "add_comment_btn")
        if add_comment_btn:
             add_comment_btn.setEnabled(False)
        self.detail_actual_time_spin.setEnabled(False)
        self.actual_start_date_edit.setEnabled(False)
        self.actual_end_date_edit.setEnabled(False)

        self.current_detail_task = None # 現在表示しているタスクをクリア
    def add_task(self):
        """新しいタスクを追加するダイアログを表示する"""
        dialog = AddTaskDialog(self.projects, self)
        if dialog.exec_() == QDialog.Accepted:
            new_task_data = dialog.get_task_data()
            # 新しいTaskオブジェクトを作成
            new_task = Task(
                title=new_task_data['title'],
                due_date=new_task_data['due_date'],
                repeat=new_task_data['repeat'],
                description=new_task_data['description'],
                status=new_task_data['status'],
                project=new_task_data['project'],
                estimated_time=new_task_data['estimated_time'],                start_date=new_task_data['start_date'], # 開始日を追加
                reminder_enabled=new_task_data['reminder_enabled'],
                reminder_days=new_task_data['reminder_days']
            )
            # データベースに追加
            new_task_id = db_manager.add_task(new_task)
            if new_task_id:
                new_task.db_id = new_task_id # DBから返されたIDをタスクオブジェクトに設定
                self.tasks.append(new_task) # メモリ上のリストに追加
                # 新しいプロジェクトが追加されたかチェックし、プロジェクトリストを更新
                if new_task.project and new_task.project not in self.projects:
                    self.projects.append(new_task.project)
                    self.projects.sort() # プロジェクトリストをソート
                    self.update_project_list() # プロジェクトリストUIを更新
                self.update_task_list() # タスクリストUIを更新
                QMessageBox.information(self, "成功", "タスクが追加されました。")
            else:
                QMessageBox.warning(self, "エラー", "タスクの追加に失敗しました。")


    def edit_task(self):
        """選択されたタスクを編集するダイアログを表示する"""
        selected_items = self.task_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "警告", "編集するタスクを選択してください。")
            return

        # 選択された行の最初のアイテムからタスクのインデックスを取得
        first_selected_item = selected_items[0]
        row = first_selected_item.row()
        title_item = self.task_list.item(row, 1) # タイトル列のアイテム
        if title_item:
            task_index = title_item.data(Qt.UserRole) # UserRoleに保存した元のインデックスを取得
            if task_index is not None and 0 <= task_index < len(self.tasks):
                task_to_edit = self.tasks[task_index]

                dialog = EditTaskDialog(task_to_edit, self.projects, self)
                if dialog.exec_() == QDialog.Accepted:
                    updated_task_data = dialog.get_task_data()                    # タスクオブジェクトの属性を更新
                    task_to_edit.title = updated_task_data['title']
                    task_to_edit.due_date = updated_task_data['due_date']
                    task_to_edit.repeat = updated_task_data['repeat']
                    task_to_edit.description = updated_task_data['description']
                    task_to_edit.status = updated_task_data['status']
                    old_project = task_to_edit.project # 更新前のプロジェクト名を保持
                    task_to_edit.project = updated_task_data['project']
                    task_to_edit.estimated_time = updated_task_data['estimated_time']                    
                    task_to_edit.start_date = updated_task_data['start_date'] # 開始日を更新
                    task_to_edit.reminder_enabled = updated_task_data['reminder_enabled'] # リマインダー設定を更新
                    task_to_edit.reminder_days = updated_task_data['reminder_days'] # リマインダー時間を更新

                    # データベースを更新
                    if db_manager.update_task(task_to_edit):
                        print(f"タスク '{task_to_edit.title}' を更新しました。")
                        # プロジェクトリストの更新チェック
                        if old_project != task_to_edit.project:
                            # 新しいプロジェクトが追加されたかチェック
                            if task_to_edit.project and task_to_edit.project not in self.projects:
                                self.projects.append(task_to_edit.project)
                                self.projects.sort()
                            # 元のプロジェクトに他のタスクがないかチェックし、なければリストから削除
                            if old_project and not any(t.project == old_project for t in self.tasks if t != task_to_edit):
                                try:
                                    self.projects.remove(old_project)
                                except ValueError:
                                    pass # 既にリストにない場合は何もしない
                            self.update_project_list() # プロジェクトリストUIを更新

                        self.update_task_list() # タスクリストUIを更新
                        # 詳細パネルも更新（編集したタスクが表示されている場合）
                        if self.current_detail_task and self.current_detail_task.db_id == task_to_edit.db_id:
                             self.display_task_detail(task_to_edit)
                        QMessageBox.information(self, "成功", "タスクが更新されました。")
                    else:
                        QMessageBox.warning(self, "エラー", "タスクの更新に失敗しました。")
            else:
                print(f"警告: 編集対象として無効なタスクインデックス {task_index} が選択されました。")
                QMessageBox.warning(self, "エラー", "選択されたタスクが見つかりませんでした。")
        else:
            self.clear_detail_panel()


    def change_selected_task_status(self):
        """選択されたタスクの状態を変更するダイアログを表示する"""
        selected_items = self.task_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "警告", "状態を変更するタスクを選択してください。")
            return

        # 選択された行の最初のアイテムからタスクのインデックスを取得
        first_selected_item = selected_items[0]
        row = first_selected_item.row()
        title_item = self.task_list.item(row, 1) # タイトル列のアイテム
        if title_item:
            task_index = title_item.data(Qt.UserRole) # UserRoleに保存した元のインデックスを取得
            if task_index is not None and 0 <= task_index < len(self.tasks):
                task_to_change = self.tasks[task_index]

                # 状態選択ダイアログを表示
                statuses = ['未着手', '進行中', '完了', '保留', '遅延'] # 利用可能な状態リスト
                current_status_index = statuses.index(task_to_change.status) if task_to_change.status in statuses else 0

                new_status, ok = QInputDialog.getItem(
                    self, "状態変更", f"タスク '{task_to_change.title}' の新しい状態を選択してください:",
                    statuses, current_status_index, False
                )

                if ok and new_status and new_status != task_to_change.status:
                    task_to_change.status = new_status
                    # データベースを更新
                    if db_manager.update_task(task_to_change):
                        print(f"タスク '{task_to_change.title}' の状態を '{new_status}' に変更しました。")
                        self.update_task_list() # UIを更新
                        # 詳細パネルも更新
                        if self.current_detail_task and self.current_detail_task.db_id == task_to_change.db_id:
                             self.display_task_detail(task_to_change)
                        QMessageBox.information(self, "成功", "タスクの状態が更新されました。")
                    else:
                        QMessageBox.warning(self, "エラー", "タスクの状態の更新に失敗しました。")
            else:
                print(f"警告: 状態変更対象として無効なタスクインデックス {task_index} が選択されました。")
                QMessageBox.warning(self, "エラー", "選択されたタスクが見つかりませんでした。")
        else:
            self.clear_detail_panel()


    def delete_task(self):
        """選択されているタスクを削除する"""
        selected_items = self.task_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "警告", "削除するタスクを選択してください。")
            return

        # 選択された行の最初のアイテムからタスクのインデックスを取得
        first_selected_item = selected_items[0]
        row = first_selected_item.row()
        title_item = self.task_list.item(row, 1) # タイトル列のアイテム
        if title_item:
            task_index = title_item.data(Qt.UserRole) # UserRoleに保存した元のインデックスを取得
            if task_index is not None and 0 <= task_index < len(self.tasks):
                task_to_delete = self.tasks[task_index]

                # 削除確認ダイアログ
                reply = QMessageBox.question(
                    self, '削除の確認',
                    f"タスク '{task_to_delete.title}' を削除しますか？",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No
                )

                if reply == QMessageBox.Yes:
                    # データベースから削除
                    if hasattr(task_to_delete, 'db_id') and task_to_delete.db_id is not None:
                        if db_manager.delete_task(task_to_delete.db_id):
                            print(f"タスク '{task_to_delete.title}' をデータベースから削除しました。")
                            # メモリ上のリストから削除
                            del self.tasks[task_index]
                            # プロジェクトリストの更新チェック
                            if task_to_delete.project and task_to_delete.project in self.projects:
                                # 同じプロジェクトを持つ他のタスクがないか確認
                                if not any(t.project == task_to_delete.project for t in self.tasks):
                                    try:
                                        self.projects.remove(task_to_delete.project)
                                        self.update_project_list() # プロジェクトリストUIを更新
                                    except ValueError:
                                        pass # 既にリストにない場合は何もしない

                            self.update_task_list() # タスクリストUIを更新
                            QMessageBox.information(self, "成功", "タスクが削除されました。")
                        else:
                            QMessageBox.warning(self, "エラー", "タスクの削除に失敗しました。")
                    else:
                        QMessageBox.warning(self, "エラー", "タスクにデータベースIDが設定されていません。")
            else:
                print(f"警告: 削除対象として無効なタスクインデックス {task_index} が選択されました。")
                QMessageBox.warning(self, "エラー", "選択されたタスクが見つかりませんでした。")
        else:
            self.clear_detail_panel()


    def add_comment_and_save_actuals(self):
        """コメントを追加し、実績時間と実績期間を保存する"""
        if not self.current_detail_task:
            QMessageBox.warning(self, "警告", "タスクを選択してください。")
            return

        comment_text = self.comment_input.text().strip()
        actual_time = self.detail_actual_time_spin.value()
        actual_start_date_q = self.actual_start_date_edit.date()
        actual_end_date_q = self.actual_end_date_edit.date()

        # QDateをdatetimeオブジェクトに変換 (無効な日付の場合はNone)
        actual_start_date = actual_start_date_q.toPyDate() if actual_start_date_q.isValid() else None
        
        # タスクが完了している場合のみ終了日を設定、そうでなければNoneにする
        if self.current_detail_task.completed and actual_end_date_q.isValid():
            actual_end_date = actual_end_date_q.toPyDate()
        else:
            actual_end_date = None

        # コメントまたは実績時間のどちらかがあれば保存処理を行う
        if comment_text or actual_time > 0 or actual_start_date is not None or actual_end_date is not None:
            # コメントを追加
            if comment_text:                # 新しいコメントをタスクに追加（仮のIDで）
                new_comment = self.current_detail_task.add_comment(comment_text)
                
                # コメントをデータベースに保存
                if hasattr(self.current_detail_task, 'db_id') and self.current_detail_task.db_id:
                    # コメントをデータベースに保存し、割り当てられたIDを取得
                    comment_id = db_manager.add_comment(self.current_detail_task.db_id, new_comment['text'], new_comment['timestamp'])
                    
                    # 返されたIDがある場合は、タスク内のコメントにIDを設定
                    if comment_id:
                        # 最後に追加したコメントを見つけて、IDを設定
                        if self.current_detail_task.comments:
                            self.current_detail_task.comments[-1]['id'] = comment_id
                        
                self.comment_input.clear() # 入力フィールドをクリア

            # 実績時間と実績期間を更新
            self.current_detail_task.actual_time = actual_time
            self.current_detail_task.actual_start_date = actual_start_date
            self.current_detail_task.actual_end_date = actual_end_date            # データベースを更新
            if db_manager.update_task(self.current_detail_task):
                print(f"タスク '{self.current_detail_task.title}' にコメントと実績を保存しました。")
                
                # タスクリストの表示を更新
                self.update_task_list()
                
                # 詳細パネルの表示を更新 (update_task_list 後に実行)
                self.display_task_detail(self.current_detail_task)
            else:
                QMessageBox.warning(self, "エラー", "コメントと実績の保存に失敗しました。")
        else:
            QMessageBox.information(self, "情報", "コメントまたは実績時間を入力してください。")


    def add_project(self):
        """新しいプロジェクトを追加するダイアログを表示する"""
        project_name, ok = QInputDialog.getText(self, 'プロジェクト追加', '新しいプロジェクト名を入力してください:')
        if ok and project_name:
            project_name = project_name.strip()
            if project_name and project_name not in self.projects:
                self.projects.append(project_name)
                self.projects.sort() # プロジェクトリストをソート
                self.update_project_list() # UIを更新
                QMessageBox.information(self, "成功", f"プロジェクト '{project_name}' が追加されました。")
            elif project_name in self.projects:
                QMessageBox.warning(self, "警告", f"プロジェクト '{project_name}' は既に存在します。")


    def update_project_list(self):
        """プロジェクトリストUIを更新する"""
        self.project_list.clear()
        # 「すべてのタスク」フィルタを追加
        all_tasks_item = QListWidgetItem('🗃️ すべてのタスク')
        self.project_list.addItem(all_tasks_item)

        for project in self.projects:
            item = QListWidgetItem(f'📂 {project}')
            self.project_list.addItem(item)
        print("プロジェクトリストUIを更新しました。")


    def filter_today_tasks(self):
        """今日のタスクでフィルタリングする"""
        self.current_filter = '今日のタスク'
        self.update_task_list()


    def filter_all_tasks(self):
        """すべてのタスクを表示するフィルタを適用する"""
        self.current_filter = 'すべてのタスク'
        self.update_task_list()

    def filter_incomplete_tasks(self):
        """未完了タスクでフィルタリングする"""
        self.current_filter = '未完了タスク'
        self.update_task_list()

    def filter_completed_tasks(self):
        """完了したタスクでフィルタリングする"""
        self.current_filter = '完了したタスク'
        self.update_task_list()


    def filter_by_project(self, item):
        """選択されたプロジェクトでフィルタリングする"""
        project_text = item.text()
        if project_text == '🗃️ すべてのタスク':
            self.current_filter = 'すべてのタスク'
        else:
            project_name = project_text.replace('📂 ', '').strip()
            self.current_filter = f'プロジェクト: {project_name}'
        self.update_task_list()


    def get_today_tasks(self):
        """今日のタスクリストを取得する"""
        today = date.today()
        today_tasks = []
        
        # 今日完了したタスクを確認するための日付文字列
        today_str = today.strftime('%Y/%m/%d')
        
        for task in self.tasks:
            # 1. 期限日が今日以前の未完了タスク
            if task.due_date and not task.completed:
                if isinstance(task.due_date, (datetime, date)):
                    if task.due_date.date() <= today:
                        today_tasks.append(task)
                        continue
                elif isinstance(task.due_date, str):
                    try:
                        due_date_obj = datetime.strptime(task.due_date, '%Y/%m/%d').date()
                        if due_date_obj <= today:
                            today_tasks.append(task)
                            continue
                    except ValueError:
                        print(f"警告: タスク '{task.title}' の期限日 '{task.due_date}' をdatetime型に変換できません。")
            
            # 2. 繰り返し設定があり、次回の繰り返し日が今日以前のタスク
            elif task.repeat and not task.completed:
                next_due_date = task.get_next_repeat_date()
                if next_due_date:
                    if isinstance(next_due_date, (datetime, date)):
                        if next_due_date.date() <= today:
                            today_tasks.append(task)
                            continue
                    elif isinstance(next_due_date, str):
                        try:
                            next_due_obj = datetime.strptime(next_due_date, '%Y/%m/%d').date()
                            if next_due_obj <= today:
                                today_tasks.append(task)
                                continue
                        except ValueError:
                            print(f"警告: タスク '{task.title}' の次回期限日 '{next_due_date}' をdatetime型に変換できません。")
            
            # 3. 今日の日付が予定期間内（開始日～期限日）にある場合
            if task.start_date and task.due_date:
                start_date_obj = None
                due_date_obj = None
                
                # 開始日を datetime オブジェクトに変換
                if isinstance(task.start_date, (datetime, date)):
                    start_date_obj = task.start_date.date() if isinstance(task.start_date, datetime) else task.start_date
                elif isinstance(task.start_date, str):
                    try:
                        start_date_obj = datetime.strptime(task.start_date, '%Y/%m/%d').date()
                    except ValueError:
                        pass  # 変換できない場合はスキップ
                
                # 期限日を datetime オブジェクトに変換
                if isinstance(task.due_date, (datetime, date)):
                    due_date_obj = task.due_date.date() if isinstance(task.due_date, datetime) else task.due_date
                elif isinstance(task.due_date, str):
                    try:
                        due_date_obj = datetime.strptime(task.due_date, '%Y/%m/%d').date()
                    except ValueError:
                        pass  # 変換できない場合はスキップ
                
                # 開始日と期限日の両方が有効で、今日がその期間内にある場合
                if start_date_obj and due_date_obj:
                    if start_date_obj <= today <= due_date_obj:
                        today_tasks.append(task)
                        continue
            
            # 4. 今日完了したタスク
            if task.completed:
                # 実績終了日がある場合、それが今日かチェック
                if task.actual_end_date:
                    if isinstance(task.actual_end_date, (datetime, date)):
                        if task.actual_end_date.date() == today:
                            today_tasks.append(task)
                            continue
                    elif isinstance(task.actual_end_date, str):
                        if task.actual_end_date.startswith(today_str):
                            today_tasks.append(task)
                            continue
                
                # 最新のコメントが今日付けのものがあるか確認
                if task.comments:
                    latest_comment = task.comments[-1]
                    if isinstance(latest_comment, dict) and 'timestamp' in latest_comment:
                        timestamp = latest_comment['timestamp']
                        if isinstance(timestamp, datetime) and timestamp.date() == today:
                            today_tasks.append(task)
                            continue
        
        return today_tasks

    def show_task_context_menu(self, position):
        """タスクリスト上での右クリックメニューを表示する"""
        menu = QMenu()

        # 選択されている行を取得
        selected_rows = self.task_list.selectionModel().selectedRows()

        if len(selected_rows) > 0:
            # 1件以上選択されている場合のアクション
            if len(selected_rows) == 1:
                # 1件のみ選択されている場合
                edit_action = QAction("編集", self)
                edit_action.triggered.connect(self.edit_task)
                menu.addAction(edit_action)

                status_action = QAction("状態変更...", self)
                status_action.triggered.connect(self.change_selected_task_status)
                menu.addAction(status_action)

                menu.addSeparator()

            # 複数選択時も含めて追加する削除アクション
            if len(selected_rows) == 1:
                delete_action = QAction("削除", self)
                delete_action.triggered.connect(self.delete_task)
            else:
                delete_action = QAction(f"選択した {len(selected_rows)} 件のタスクを削除", self)
                delete_action.triggered.connect(self.delete_multiple_tasks)

            menu.addAction(delete_action)

        # 右クリックされた位置にメニューを表示
        if not menu.isEmpty():
            menu.exec_(self.task_list.viewport().mapToGlobal(position))

    def show_project_context_menu(self, position):
        """プロジェクトリスト上での右クリックメニューを表示する"""
        item = self.project_list.itemAt(position)
        if item:
            menu = QMenu()

            # プロジェクト名を取得
            project_name = item.text().replace('📂 ', '').strip() # アイテムテキストからアイコンを除去

            # 「すべてのタスク」はリネーム・削除不可
            if project_name != 'すべてのタスク':
                # アクションの作成
                rename_action = QAction(f"プロジェクト '{project_name}' をリネーム", self)
                # ラムダ式を使って引数を渡す
                rename_action.triggered.connect(lambda: self.rename_project(item))

                delete_action = QAction(f"プロジェクト '{project_name}' を削除", self)
                # ラムダ式を使って引数を渡す
                delete_action.triggered.connect(lambda: self.delete_project(item))

                # アクションをメニューに追加
                menu.addAction(rename_action)
                menu.addAction(delete_action)

            # メニューを表示
            if not menu.isEmpty():
                 menu.exec_(self.project_list.mapToGlobal(position))


    def rename_project(self, item):
        """プロジェクトをリネームする"""
        old_project_name = item.text().replace('📂 ', '').strip()
        if old_project_name == 'すべてのタスク':
             return # 「すべてのタスク」はリネーム不可

        new_project_name, ok = QInputDialog.getText(
            self, 'プロジェクトのリネーム', f"プロジェクト '{old_project_name}' の新しい名前を入力してください:",
            QLineEdit.Normal, old_project_name
        )

        if ok and new_project_name and new_project_name.strip() != old_project_name:
            new_project_name = new_project_name.strip()
            if new_project_name in self.projects:
                QMessageBox.warning(self, "警告", f"プロジェクト '{new_project_name}' は既に存在します。")
                return

            # データベース内のタスクのプロジェクト名を更新
            updated_count = db_manager.rename_project(old_project_name, new_project_name)

            if updated_count >= 0: # 0件でも成功とみなす
                print(f"プロジェクト '{old_project_name}' を '{new_project_name}' にリネームしました。")
                # メモリ上のタスクリストを更新
                for task in self.tasks:
                    if task.project == old_project_name:
                        task.project = new_project_name

                # プロジェクトリストを更新
                try:
                    self.projects.remove(old_project_name)
                except ValueError:
                    pass # 既にリストにない場合は何もしない
                if new_project_name: # 新しいプロジェクト名が空でない場合のみ追加
                    self.projects.append(new_project_name)
                self.projects.sort()

                # UIを更新
                self.update_project_list()
                self.update_task_list() # タスクリストも更新して表示を反映
                QMessageBox.information(self, "成功", f"プロジェクト '{old_project_name}' は '{new_project_name}' にリネームされました。")
            else:
                QMessageBox.warning(self, "エラー", f"プロジェクト '{old_project_name}' のリネームに失敗しました。")


    def delete_project(self, item):
        """プロジェクトを削除する"""
        project_name = item.text().replace('📂 ', '').strip()
        if project_name == 'すべてのタスク':
             return # 「すべてのタスク」は削除不可

        # このプロジェクトに属するタスクがあるか確認
        tasks_in_project = [task for task in self.tasks if task.project == project_name]
        if tasks_in_project:
            reply = QMessageBox.question(
                self, 'プロジェクト削除の確認',
                f"プロジェクト '{project_name}' には {len(tasks_in_project)} 件のタスクがあります。\nプロジェクトとそれに属するすべてのタスクを削除しますか？",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
        else:
             reply = QMessageBox.question(
                self, 'プロジェクト削除の確認',
                f"プロジェクト '{project_name}' を削除しますか？",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )


        if reply == QMessageBox.Yes:
            # データベースからプロジェクトに属するタスクを削除
            deleted_count = db_manager.delete_tasks_by_project(project_name)

            if deleted_count >= 0: # 0件でも成功とみなす
                print(f"プロジェクト '{project_name}' とそれに属する {deleted_count} 件のタスクを削除しました。")
                # メモリ上のタスクリストから削除
                self.tasks = [task for task in self.tasks if task.project != project_name]

                # プロジェクトリストから削除
                try:
                    self.projects.remove(project_name)
                    self.update_project_list() # プロジェクトリストUIを更新
                except ValueError:
                    pass # 既にリストにない場合は何もしない

                self.update_task_list() # タスクリストUIを更新

                QMessageBox.information(self, "成功", f"プロジェクト '{project_name}' が削除されました。")
            else:
                QMessageBox.warning(self, "エラー", f"プロジェクト '{project_name}' の削除に失敗しました。")


    def delete_multiple_tasks(self):
        """複数選択されたタスクをまとめて削除する"""
        selected_rows = self.task_list.selectionModel().selectedRows()

        if not selected_rows:
            return

        # 選択されたタスクの情報収集
        selected_tasks = []
        task_indices = []

        for index in selected_rows:
            row = index.row()
            title_item = self.task_list.item(row, 1)
            if title_item:
                task_index = title_item.data(Qt.UserRole)
                if task_index is not None and 0 <= task_index < len(self.tasks):
                    selected_tasks.append(self.tasks[task_index])
                    task_indices.append(task_index)

        if not selected_tasks:
            return

        # 削除確認ダイアログ
        tasks_info = "\n".join([f"- {task.title}" for task in selected_tasks[:10]])
        if len(selected_tasks) > 10:
            tasks_info += f"\n...他 {len(selected_tasks) - 10} 件"

        reply = QMessageBox.question(
            self, '一括削除の確認',
            f"選択された {len(selected_tasks)} 件のタスクを削除しますか？\n\n{tasks_info}",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            # プロジェクトの更新チェック用のセット
            projects_to_check = {task.project for task in selected_tasks if task.project}

            # 削除処理
            deleted_count = 0
            failed_count = 0

            # インデックスは大きい順に処理（小さい順だとインデックスがズレる）
            for task_index in sorted(task_indices, reverse=True):
                task = self.tasks[task_index]

                if hasattr(task, 'db_id') and task.db_id is not None:
                    if db_manager.delete_task(task.db_id):
                        # DBから削除成功した場合、メモリからも削除
                        del self.tasks[task_index]
                        deleted_count += 1
                    else:
                        failed_count += 1
                else:
                    failed_count += 1

            # プロジェクトリストの更新チェック
            for project in projects_to_check:
                 if project and not any(t.project == project for t in self.tasks):
                      try:
                           self.projects.remove(project)
                      except ValueError: pass
            self.update_project_list() # プロジェクトリストUIを更新

            self.update_task_list() # タスクリストUIを更新

            if failed_count == 0:
                QMessageBox.information(self, "成功", f"{deleted_count} 件のタスクを削除しました。")
            else:
                QMessageBox.warning(self, "完了（一部失敗）", f"{deleted_count} 件のタスクを削除しましたが、{failed_count} 件の削除に失敗しました。")

    # リマインダー関連メソッドを追加
    open_reminder_settings = open_reminder_settings
    on_reminder_triggered = on_reminder_triggered
    
    def closeEvent(self, event):
        """アプリケーション終了時のイベント処理"""
        # リマインダーサービスのクリーンアップ
        cleanup_reminder_service(self)
        super().closeEvent(event)

    def show_comment_context_menu(self, position):
        """コメント一覧上での右クリックメニューを表示する"""
        item = self.comments_list.itemAt(position)
        if item:
            menu = QMenu()

            # 選択されたコメントの情報を取得
            comment_id = item.data(Qt.UserRole)
            
            # コメントIDがない場合は編集・削除不可
            if comment_id is not None:
                # アクションの作成
                edit_action = QAction("コメントを編集", self)
                edit_action.triggered.connect(lambda: self.edit_comment(item))

                delete_action = QAction("コメントを削除", self)
                delete_action.triggered.connect(lambda: self.delete_comment(item))

                # アクションをメニューに追加
                menu.addAction(edit_action)
                menu.addAction(delete_action)

            # メニューを表示
            if not menu.isEmpty():
                menu.exec_(self.comments_list.viewport().mapToGlobal(position))

    def edit_comment(self, item):
        """選択されたコメントを編集する"""
        if not item or not self.current_detail_task:
            return
            
        # コメントIDを取得
        comment_id = item.data(Qt.UserRole)
        if comment_id is None:
            QMessageBox.warning(self, "警告", "コメントIDが見つかりません。")
            return
            
        # 現在のコメント内容を取得
        current_text = ""
        for comment in self.current_detail_task.comments:
            if comment.get('id') == comment_id:
                current_text = comment.get('text', '')
                break
                
        # コメント編集ダイアログを表示
        new_text, ok = QInputDialog.getText(
            self, 'コメント編集', 'コメント内容を編集してください:',
            QLineEdit.Normal, current_text
        )
        
        if ok and new_text:
            # タスクオブジェクト内のコメントを更新
            comment_updated = self.current_detail_task.update_comment(comment_id, new_text)
            
            if comment_updated:
                # データベース内のコメントを更新
                if db_manager.update_comment(comment_id, new_text):
                    print(f"コメント ID {comment_id} の内容を更新しました。")
                    # 詳細パネルのコメント表示を更新
                    self.display_task_detail(self.current_detail_task)
                    QMessageBox.information(self, "成功", "コメントが更新されました。")
                else:
                    QMessageBox.warning(self, "エラー", "コメントの更新に失敗しました。")
            else:
                QMessageBox.warning(self, "エラー", "対象のコメントが見つかりません。")
                
    def delete_comment(self, item):
        """選択されたコメントを削除する"""
        if not item or not self.current_detail_task:
            return
            
        # コメントIDを取得
        comment_id = item.data(Qt.UserRole)
        if comment_id is None:
            QMessageBox.warning(self, "警告", "コメントIDが見つかりません。")
            return
            
        # 削除確認ダイアログ
        reply = QMessageBox.question(
            self, 'コメント削除の確認',
            "選択したコメントを削除しますか？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            # データベースからコメントを削除
            if db_manager.delete_comment(comment_id):
                # タスクオブジェクト内のコメントも削除
                if self.current_detail_task.delete_comment(comment_id):
                    print(f"コメント ID {comment_id} を削除しました。")
                    # 詳細パネルのコメント表示を更新
                    self.display_task_detail(self.current_detail_task)
                    QMessageBox.information(self, "成功", "コメントが削除されました。")
                else:
                    QMessageBox.warning(self, "エラー", "タスクオブジェクト内のコメント削除に失敗しました。")
            else:
                QMessageBox.warning(self, "エラー", "コメントの削除に失敗しました。")

    def show_log(self):
        """ログファイルを表示する"""
        import os
        log_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs', 'task_manager.log')
        if os.path.exists(log_file):
            try:
                with open(log_file, 'r', encoding='utf-8') as f:
                    log_content = f.read()
                
                # 最大で直近の100行のみ表示
                lines = log_content.splitlines()
                if len(lines) > 100:
                    log_content = "\n".join(lines[-100:])
                    
                from PyQt5.QtWidgets import QDialog, QTextEdit, QVBoxLayout
                dialog = QDialog(self)
                dialog.setWindowTitle("アプリケーションログ")
                dialog.resize(800, 600)
                
                text_edit = QTextEdit()
                text_edit.setReadOnly(True)
                text_edit.setText(log_content)
                
                layout = QVBoxLayout()
                layout.addWidget(text_edit)
                dialog.setLayout(layout)
                
                dialog.exec_()
            except Exception as e:
                QMessageBox.warning(self, "エラー", f"ログファイルの読み込みに失敗しました: {str(e)}")
        else:
            QMessageBox.warning(self, "エラー", "ログファイルが見つかりません")
    
    def show_settings(self):
        """データベースの設定を表示する"""
        settings = reminder_manager.get_reminder_settings()
        
        msg = f"リマインダー設定:\n\n"
        msg += f"有効: {'はい' if settings['enabled'] else 'いいえ'}\n"
        msg += f"デフォルト通知時間: {settings['default_timing']}日前\n\n"
        
        # タスクの状態を表示
        valid_tasks = 0
        tasks_with_due_date = 0
        completed_tasks = 0
        
        for task in self.tasks:
            if task.completed:
                completed_tasks += 1
            if task.due_date:
                tasks_with_due_date += 1
                if isinstance(task.due_date, datetime):
                    valid_tasks += 1
        
        msg += f"タスク統計:\n"
        msg += f"総タスク数: {len(self.tasks)}\n"
        msg += f"完了済みタスク: {completed_tasks}\n"
        msg += f"期限日ありタスク: {tasks_with_due_date}\n"
        msg += f"有効な日付形式のタスク: {valid_tasks}\n"
        
        QMessageBox.information(self, "アプリケーション設定", msg)

    def debug_reminder_check(self):
        """デバッグ用にリマインダーチェックを手動で実行する"""
        if not hasattr(self, 'reminder_service') or not self.reminder_service:
            QMessageBox.warning(self, "エラー", "リマインダーサービスが初期化されていません")
            return
            
        # タスクを処理する前に再検証
        self.validate_and_prepare_tasks_for_reminder()
        
        # チェック実行
        if hasattr(self.reminder_service, 'thread') and self.reminder_service.thread:
            try:
                # 手動でチェックを実行
                self.reminder_service.thread.check_reminders()
                QMessageBox.information(self, "実行完了", "リマインダーチェックを実行しました。詳細はログを確認してください。")
            except Exception as e:
                QMessageBox.warning(self, "エラー", f"リマインダーチェックの実行中にエラーが発生しました: {str(e)}")
        else:
            QMessageBox.warning(self, "エラー", "リマインダースレッドが初期化されていません")
    
    def show_reminder_status(self):
        """リマインダーサービスの状態を確認する"""
        from datetime import datetime
        
        if not hasattr(self, 'reminder_service'):
            QMessageBox.warning(self, "状態確認", "リマインダーサービスが初期化されていません")
            return
            
        msg = "リマインダーサービスの状態:\n\n"
        
        # 設定情報
        settings = self.reminder_service.settings
        msg += f"有効: {'はい' if settings.enabled else 'いいえ'}\n"
        msg += f"デフォルト通知時間: {settings.default_timing}日前\n\n"
        
        # タスク情報
        now = datetime.now()
        today = now.date()
        due_today = 0
        due_future = 0
        
        for task in self.tasks:
            if task.completed:
                continue
                
            if task.due_date:
                if isinstance(task.due_date, datetime):
                    due_date = task.due_date.date()
                    if due_date == today:
                        due_today += 1
                    elif due_date > today:
                        due_future += 1
                elif isinstance(task.due_date, date):
                    if task.due_date == today:
                        due_today += 1
                    elif task.due_date > today:
                        due_future += 1
        
        msg += f"本日期限のタスク: {due_today}件\n"
        msg += f"将来期限のタスク: {due_future}件\n\n"
        
        # スレッド状態
        thread_status = "起動中" if self.reminder_service.thread and self.reminder_service.thread.isRunning() else "停止中"
        msg += f"リマインダースレッド: {thread_status}\n"
        
        QMessageBox.information(self, "リマインダー状態", msg)
        
        # ログ表示も提案
        reply = QMessageBox.question(
            self, "ログ表示", "リマインダーの詳細ログを表示しますか？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.show_log()