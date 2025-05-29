from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTextEdit, QPushButton, QLabel, QTableWidgetItem,
    QSplitter, QDialog, QLineEdit, QDateEdit, QCheckBox, QMessageBox, QInputDialog,
    QGroupBox, QScrollArea, QAbstractItemView, QHeaderView, QListWidget, QListWidgetItem,
    QDoubleSpinBox, QMenu, QAction
)
from PyQt5.QtCore import Qt, QDate, QDateTime # QDateTime for compatibility if needed, QDate for new date handling
from PyQt5.QtGui import QColor # For styling completed tasks

from app.controllers.main_controller import MainController # Ensure this import is active

class MainWindow(QMainWindow):
    def __init__(self, controller: MainController): # Type hint for controller
        super().__init__()
        self.controller = controller
        # self.current_filter = 'すべてのタスク' # Filter state managed by controller
        # self.projects = [] # Data managed by controller
        # self.tasks = [] # Data managed by controller
        self._checkbox_connections = {} # To manage checkbox signal connections
        self.current_detail_task_id = None # Store ID of the task in detail panel

        self.setup_ui()
        # connect_signals is called at the end of setup_ui

    def setup_ui(self):
        """初始化主窗口UI组件"""
        self.setWindowTitle('タスク管理ツール')
        self.setGeometry(100, 100, 1200, 700)

        # --- Menu Bar ---
        self.setup_menu_bar()

        # --- Central Widget and Main Layout ---
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # --- Left Sidebar (Navigation) ---
        nav_widget = QWidget()
        nav_layout = QVBoxLayout() # Don't set parent widget yet

        nav_layout.addWidget(QLabel('📌 ナビゲーション'))
        self.nav_buttons = {}
        # Actual connections will be done in connect_signals
        nav_items = {
            '今日のタスク': "filter_today_tasks", # Store method names for controller
            'すべてのタスク': "filter_all_tasks",
            '未完了タスク': "filter_incomplete_tasks",
            '完了したタスク': "filter_completed_tasks",
        }
        for label, method_name in nav_items.items():
            button = QPushButton(label)
            # button.clicked.connect(getattr(self.controller, method_name)) # Example connection
            nav_layout.addWidget(button)
            self.nav_buttons[label] = button

        nav_layout.addWidget(QLabel('🔄 Backlog 連携'))
        self.refresh_backlog_btn = QPushButton('Backlogタスク更新')
        nav_layout.addWidget(self.refresh_backlog_btn)

        self.backlog_settings_btn = QPushButton('Backlog設定')
        nav_layout.addWidget(self.backlog_settings_btn)
        
        nav_layout.addWidget(QLabel('⏰ リマインド設定'))
        self.reminder_settings_btn = QPushButton('リマインド設定')
        nav_layout.addWidget(self.reminder_settings_btn)

        nav_layout.addWidget(QLabel('📂 プロジェクト'))
        self.project_list_widget = QListWidget() # Renamed to avoid conflict with self.projects list
        self.project_list_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        nav_layout.addWidget(self.project_list_widget)
        
        self.add_project_btn = QPushButton('➕ プロジェクト追加')
        nav_layout.addWidget(self.add_project_btn)

        self.daily_report_btn = QPushButton('📝 日報生成')
        self.daily_report_btn.setStyleSheet("background-color: #f0f0f0; font-weight: bold;")
        nav_layout.addWidget(self.daily_report_btn)

        nav_layout.addStretch()
        nav_widget.setLayout(nav_layout) # Set layout to widget here


        # --- Middle Panel (Task List) ---
        task_widget = QWidget()
        task_layout_main = QVBoxLayout() # Main layout for this panel

        # Control layout for filter label and add task button
        control_layout = QHBoxLayout()
        self.filter_label = QLabel('🗃️ すべてのタスク') # Will be updated by controller
        control_layout.addWidget(self.filter_label)
        control_layout.addStretch()
        self.add_task_btn_main = QPushButton('➕ 新しいタスク') # Renamed to avoid conflict
        control_layout.addWidget(self.add_task_btn_main)
        task_layout_main.addLayout(control_layout)

        # Task Table
        self.task_table_widget = QTableWidget()
        self.task_table_widget.setColumnCount(5)
        self.task_table_widget.setHorizontalHeaderLabels(['完了', 'タイトル', '期限日', '状態', '繰り返し'])
        self.task_table_widget.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.task_table_widget.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.task_table_widget.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.task_table_widget.verticalHeader().setVisible(False)
        self.task_table_widget.setContextMenuPolicy(Qt.CustomContextMenu)

        header = self.task_table_widget.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents) # 完了列
        header.setSectionResizeMode(1, QHeaderView.Stretch)         # タイトル列をストレッチ
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents) # 期限日列
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents) # 状態列
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents) # 繰り返し列
        task_layout_main.addWidget(self.task_table_widget)
        task_widget.setLayout(task_layout_main)


        # --- Right Sidebar (Task Details) ---
        detail_panel_widget = QWidget()
        detail_main_layout = QVBoxLayout() # Main layout for this panel
        detail_main_layout.addWidget(QLabel('📋 タスク詳細'))

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        self.detail_scroll_widget = QWidget() # Content widget for scroll area
        self.detail_scroll_layout = QVBoxLayout(self.detail_scroll_widget) # Layout for content widget

        self.detail_title = QLabel("タイトル (未選択)")
        self.detail_title.setWordWrap(True)
        self.detail_title.setStyleSheet("font-size: 14pt; font-weight: bold;")
        self.detail_scroll_layout.addWidget(self.detail_title)

        self.detail_planned_period = QLabel("予定期間:")
        self.detail_scroll_layout.addWidget(self.detail_planned_period)

        self.detail_status = QLabel("状態:")
        self.detail_scroll_layout.addWidget(self.detail_status)
        self.detail_repeat = QLabel("繰り返し:")
        self.detail_scroll_layout.addWidget(self.detail_repeat)
        self.detail_project = QLabel("プロジェクト:")
        self.detail_scroll_layout.addWidget(self.detail_project)

        # Time layout
        time_layout = QHBoxLayout()
        self.detail_estimated_time = QLabel("予定時間:")
        self.detail_actual_time_label = QLabel("実績時間:")
        self.detail_actual_time_spin = QDoubleSpinBox()
        self.detail_actual_time_spin.setSuffix(" h")
        self.detail_actual_time_spin.setDecimals(1)
        self.detail_actual_time_spin.setSingleStep(0.5)
        self.detail_actual_time_spin.setRange(0, 999)
        time_layout.addWidget(self.detail_estimated_time)
        time_layout.addStretch()
        time_layout.addWidget(self.detail_actual_time_label)
        time_layout.addWidget(self.detail_actual_time_spin)
        self.detail_scroll_layout.addLayout(time_layout)

        # Actual period
        actual_period_group = QGroupBox("実績期間:")
        actual_period_layout = QHBoxLayout()
        self.actual_start_date_edit = QDateEdit()
        self.actual_start_date_edit.setCalendarPopup(True)
        self.actual_start_date_edit.setDisplayFormat('yyyy/MM/dd')
        self.actual_start_date_edit.setFixedWidth(120)
        self.actual_end_date_edit = QDateEdit()
        self.actual_end_date_edit.setCalendarPopup(True)
        self.actual_end_date_edit.setDisplayFormat('yyyy/MM/dd')
        self.actual_end_date_edit.setFixedWidth(120)
        actual_period_layout.addWidget(QLabel("開始:"))
        actual_period_layout.addWidget(self.actual_start_date_edit)
        actual_period_layout.addWidget(QLabel("終了:"))
        actual_period_layout.addWidget(self.actual_end_date_edit)
        actual_period_layout.addStretch()
        actual_period_group.setLayout(actual_period_layout)
        self.detail_scroll_layout.addWidget(actual_period_group)

        # Description
        desc_group = QGroupBox("説明:")
        desc_layout = QVBoxLayout()
        self.detail_description = QLabel("説明内容")
        self.detail_description.setWordWrap(True)
        desc_layout.addWidget(self.detail_description)
        desc_group.setLayout(desc_layout)
        self.detail_scroll_layout.addWidget(desc_group)

        # Comments
        comments_group = QGroupBox("コメント・メモ (進捗記録):")
        comments_layout = QVBoxLayout()
        self.comments_list_widget = QListWidget()
        self.comments_list_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        comments_layout.addWidget(self.comments_list_widget)
        comment_input_layout = QHBoxLayout()
        self.comment_input = QLineEdit()
        self.add_comment_btn = QPushButton("コメント追加 (実績時間/期間も保存)")
        self.add_comment_btn.setObjectName("add_comment_btn")
        comment_input_layout.addWidget(self.comment_input)
        comment_input_layout.addWidget(self.add_comment_btn)
        comments_layout.addLayout(comment_input_layout)
        comments_group.setLayout(comments_layout)
        self.detail_scroll_layout.addWidget(comments_group)

        # Action Buttons
        detail_button_layout = QHBoxLayout()
        self.edit_task_btn = QPushButton("編集")
        self.status_change_btn = QPushButton("状態変更...")
        self.delete_task_btn = QPushButton("削除")
        detail_button_layout.addWidget(self.edit_task_btn)
        detail_button_layout.addWidget(self.status_change_btn)
        detail_button_layout.addWidget(self.delete_task_btn)
        self.detail_scroll_layout.addLayout(detail_button_layout)
        self.detail_scroll_layout.addStretch()

        scroll_area.setWidget(self.detail_scroll_widget)
        detail_main_layout.addWidget(scroll_area)
        detail_panel_widget.setLayout(detail_main_layout)

        # --- Splitter ---
        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(nav_widget)
        splitter.addWidget(task_widget)
        splitter.addWidget(detail_panel_widget)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        splitter.setStretchFactor(2, 2)

        main_layout.addWidget(splitter)
        self._connect_controller_signals() # Connect signals from controller to view slots
        self.connect_ui_signals() # Connect UI element signals to controller slots or internal view handlers

    def setup_menu_bar(self):
        """セットアップメニューバー"""
        menu_bar = self.menuBar()

        # ファイルメニュー
        file_menu = menu_bar.addMenu('ファイル')
        
        self.settings_action = QAction('Backlog設定', self)
        file_menu.addAction(self.settings_action)
        
        self.reminder_settings_action_menu = QAction('リマインダー設定', self) # Renamed to avoid conflict
        file_menu.addAction(self.reminder_settings_action_menu)
        
        file_menu.addSeparator()
        
        self.exit_action = QAction('終了', self)
        file_menu.addAction(self.exit_action)
        
        # デバッグメニュー
        debug_menu = menu_bar.addMenu("デバッグ")
        
        self.log_action = QAction("ログを表示", self)
        debug_menu.addAction(self.log_action)
        
        self.show_settings_action = QAction("設定を表示", self) # Renamed
        debug_menu.addAction(self.show_settings_action)
        
        self.check_reminder_action = QAction('リマインダーチェックを実行', self)
        debug_menu.addAction(self.check_reminder_action)
        
        self.reminder_status_action = QAction('リマインダー状態確認', self)
        debug_menu.addAction(self.reminder_status_action)

    def _connect_controller_signals(self):
        """Connect signals from the controller to the view's slots."""
        self.controller.task_list_updated.connect(self.update_task_list_display)
        self.controller.project_list_updated.connect(self.update_project_list_display)
        self.controller.task_detail_updated.connect(self.display_task_detail)
        self.controller.filter_label_updated.connect(self.update_filter_label)
        self.controller.error_occurred.connect(self.show_error)

    def connect_ui_signals(self): # Renamed from connect_signals
        """连接UI事件到控制器槽或内部处理器"""
        # Menu actions
        self.settings_action.triggered.connect(self.controller.open_backlog_settings)
        self.reminder_settings_action_menu.triggered.connect(self.controller.open_reminder_settings)
        self.exit_action.triggered.connect(self.close)
        self.log_action.triggered.connect(self.controller.show_log_dialog)
        self.show_settings_action.triggered.connect(self.controller.show_app_settings_dialog)
        self.check_reminder_action.triggered.connect(self.controller.debug_check_reminders)
        self.reminder_status_action.triggered.connect(self.controller.show_reminder_status_dialog)

        # Nav buttons
        for label, button in self.nav_buttons.items():
            if label == '今日のタスク':
                button.clicked.connect(self.controller.filter_today_tasks)
            elif label == 'すべてのタスク':
                button.clicked.connect(self.controller.filter_all_tasks)
            elif label == '未完了タスク':
                button.clicked.connect(self.controller.filter_incomplete_tasks)
            elif label == '完了したタスク':
                button.clicked.connect(self.controller.filter_completed_tasks)
        
        self.refresh_backlog_btn.clicked.connect(self.controller.fetch_backlog_tasks)
        self.backlog_settings_btn.clicked.connect(self.controller.open_backlog_settings)
        self.reminder_settings_btn.clicked.connect(self.controller.open_reminder_settings)
        
        self.project_list_widget.itemClicked.connect(self.on_project_selected)
        self.project_list_widget.customContextMenuRequested.connect(self.show_project_context_menu)
        self.add_project_btn.clicked.connect(self.controller.add_project_dialog)
        self.daily_report_btn.clicked.connect(self.controller.open_daily_report_tool)

        # Middle panel signals
        self.add_task_btn_main.clicked.connect(self.controller.add_task_dialog)
        self.task_table_widget.customContextMenuRequested.connect(self.show_task_context_menu)
        self.task_table_widget.currentItemChanged.connect(self.on_task_selection_changed)
        # Checkbox stateChanged is connected dynamically in update_task_list_display

        # Right panel signals
        self.comments_list_widget.customContextMenuRequested.connect(self.show_comment_context_menu)
        self.add_comment_btn.clicked.connect(self.on_add_comment_button_clicked)
        self.edit_task_btn.clicked.connect(self.on_edit_task_button_clicked)
        self.status_change_btn.clicked.connect(self.on_status_change_button_clicked)
        self.delete_task_btn.clicked.connect(self.on_delete_task_button_clicked)

    def on_task_selection_changed(self, current_item, previous_item):
        """Handles selection changes in the task table."""
        if current_item:
            row = current_item.row()
            task_id_item = self.task_table_widget.item(row, 1) # Title item stores ID in UserRole
            if task_id_item and task_id_item.data(Qt.UserRole) is not None:
                task_id = task_id_item.data(Qt.UserRole)
                self.controller.select_task(task_id)
            else:
                self.clear_detail_panel() # Should not happen if UserRole is always set
        else:
            self.clear_detail_panel()

    def show_task_context_menu(self, position):
        """タスクリスト上での右クリックメニューを表示する"""
        menu = QMenu()
        selected_row_indexes = self.task_table_widget.selectionModel().selectedRows()
        
        selected_task_ids = []
        for model_index in selected_row_indexes:
            row = model_index.row()
            title_item = self.task_table_widget.item(row, 1) # Title item has UserRole with task ID
            if title_item and title_item.data(Qt.UserRole) is not None:
                selected_task_ids.append(title_item.data(Qt.UserRole))

        if not selected_task_ids:
            return

        if len(selected_task_ids) == 1:
            task_id = selected_task_ids[0]

            edit_action = QAction("編集", self)
            edit_action.triggered.connect(lambda checked=False, t_id=task_id: self.controller.edit_task_dialog(t_id))
            menu.addAction(edit_action)

            status_action = QAction("状態変更...", self)
            status_action.triggered.connect(lambda checked=False, t_id=task_id: self.controller.change_task_status_dialog(t_id))
            menu.addAction(status_action)
            
            menu.addSeparator()

            delete_action = QAction("削除", self)
            # Controller's delete_task_confirmation expects task_id and optional title
            delete_action.triggered.connect(lambda checked=False, t_id=task_id: self.controller.delete_task_confirmation(t_id))
            menu.addAction(delete_action)
        else: # Multiple tasks selected
            delete_multiple_action = QAction(f"選択した {len(selected_task_ids)} 件のタスクを削除", self)
            delete_multiple_action.triggered.connect(lambda: self.controller.delete_multiple_tasks_confirmation(selected_task_ids))
            menu.addAction(delete_multiple_action)

        if not menu.isEmpty():
            menu.exec_(self.task_table_widget.viewport().mapToGlobal(position))

    def show_comment_context_menu(self, position):
        """コメント一覧上での右クリックメニューを表示する"""
        item = self.comments_list_widget.itemAt(position)
        
        if item and self.current_detail_task_id is not None:
            menu = QMenu()
            comment_id = item.data(Qt.UserRole) # Stored comment ID

            if comment_id is not None:
                edit_action = QAction("コメントを編集", self)
                edit_action.triggered.connect(lambda checked=False, t_id=self.current_detail_task_id, c_id=comment_id: self.controller.edit_comment_dialog(t_id, c_id))
                menu.addAction(edit_action)

                delete_action = QAction("コメントを削除", self)
                delete_action.triggered.connect(lambda checked=False, t_id=self.current_detail_task_id, c_id=comment_id: self.controller.delete_comment_confirmation(t_id, c_id))
                menu.addAction(delete_action)

            if not menu.isEmpty():
                menu.exec_(self.comments_list_widget.viewport().mapToGlobal(position))

    def on_add_comment_button_clicked(self):
        """Handles the 'Add Comment' button click."""
        if self.current_detail_task_id is not None:
            comment_text = self.comment_input.text().strip()
            # Actual time and dates are not part of the simplified comment model for now.
            # If they need to be saved, the controller's add_comment method and service
            # would need to handle them, and Task model might need 'actuals' fields.
            # For now, only send comment_text.
            if comment_text: # Only add if there's text
                self.controller.add_comment(self.current_detail_task_id, comment_text)
                self.comment_input.clear()
            else:
                self.show_error("コメント内容は空にできません。")
        else:
            self.show_error("コメントを追加するタスクが選択されていません。")


    def on_edit_task_button_clicked(self):
        if self.current_detail_task_id is not None:
            self.controller.edit_task_dialog(self.current_detail_task_id)
        else:
            self.show_error("編集するタスクが選択されていません。")

    def on_status_change_button_clicked(self):
        if self.current_detail_task_id is not None:
            self.controller.change_task_status_dialog(self.current_detail_task_id)
        else:
            self.show_error("状態を変更するタスクが選択されていません。")

    def on_delete_task_button_clicked(self):
        if self.current_detail_task_id is not None:
            # The controller's delete_task_confirmation can fetch the title if needed,
            # or we can pass it if readily available from the detail panel's title label.
            task_title = self.detail_title.text() # Get title from detail panel
            self.controller.delete_task_confirmation(self.current_detail_task_id, task_title)
        else:
            self.show_error("削除するタスクが選択されていません。")

    def on_project_selected(self, item: QListWidgetItem):
        """Handles project selection from the list."""
        project_text = item.text()
        if project_text == '🗃️ すべてのタスク': # Special item for all tasks
            self.controller.filter_all_tasks()
        else:
            # Assuming format "📂 ProjectName"
            project_name = project_text.replace('📂 ', '').strip()
            self.controller.filter_by_project(project_name)
            
    def show_project_context_menu(self, position):
        """プロジェクトリスト上での右クリックメニューを表示する"""
        item = self.project_list_widget.itemAt(position)
        if item:
            menu = QMenu()
            project_name_with_icon = item.text()
            
            # "All Tasks" item is not editable/deletable in this context
            if project_name_with_icon == '🗃️ すべてのタスク':
                return

            project_name = project_name_with_icon.replace('📂 ', '').strip()

            # These actions assume projects are managed entities.
            # If projects are just attributes of tasks, these operations are more complex.
            # Controller methods for these are placeholders for now.
            rename_action = QAction(f"プロジェクト '{project_name}' をリネーム", self)
            rename_action.triggered.connect(lambda checked=False, p_name=project_name: self.controller.rename_project_dialog(p_name))
            menu.addAction(rename_action)

            delete_action = QAction(f"プロジェクト '{project_name}' を削除", self)
            delete_action.triggered.connect(lambda checked=False, p_name=project_name: self.controller.delete_project_confirmation(p_name))
            menu.addAction(delete_action)

            if not menu.isEmpty():
                 menu.exec_(self.project_list_widget.mapToGlobal(position))

    # These methods are likely superseded by controller-driven updates or dialogs.
    # Commenting them out for now.
    # def on_create_task(self):
    #     pass
    #
    # def on_task_created(self, task_data):
    #     # self.update_task_list_display() # Controller should signal this
    #     pass
    #
    # def on_comment_added(self, comment_data):
    #     # if self.current_detail_task:
    #     #     task_id_to_refresh = None
    #     #     if isinstance(self.current_detail_task, dict): task_id_to_refresh = self.current_detail_task.get('db_id')
    #     #     elif hasattr(self.current_detail_task, 'db_id'): task_id_to_refresh = self.current_detail_task.db_id
    #     #
    #     #     if task_id_to_refresh and comment_data.get('task_id') == task_id_to_refresh :
    #     #          self.controller.select_task(task_id_to_refresh) # Re-fetch and display
    #     pass
    
    def show_error(self, message):
        QMessageBox.critical(self, "エラー", message)

    def clear_detail_panel(self):
        """右サイドの詳細パネルをクリアする"""
        if not hasattr(self, 'detail_title'):
            return

        self.detail_title.setText("タスクが選択されていません")
        self.detail_planned_period.setText("予定期間:") # Controller sends formatted string
        self.detail_status.setText("状態:")
        # self.detail_repeat.setText("繰り返し:") # Assuming not directly on Task model for now
        self.detail_project.setText("プロジェクト:")
        self.detail_estimated_time.setText("予定時間:") # Assuming not directly on Task model
        self.detail_actual_time_spin.setValue(0.0)
        self.actual_start_date_edit.setDate(QDate())
        self.actual_end_date_edit.setDate(QDate())
        self.detail_description.setText("説明内容")
        self.comments_list_widget.clear()
        self.comment_input.clear()

        self.edit_task_btn.setEnabled(False)
        self.status_change_btn.setEnabled(False)
        self.delete_task_btn.setEnabled(False)
        self.comment_input.setEnabled(False)
        self.add_comment_btn.setEnabled(False)
        self.detail_actual_time_spin.setEnabled(False)
        self.actual_start_date_edit.setEnabled(False)
        self.actual_end_date_edit.setEnabled(False)
        
        self.current_detail_task_id = None

    def update_task_list_display(self, tasks_list_of_dicts):
        """QTableWidget にタスクリストを表示/更新する. Expects list of dicts from controller."""
        # Disconnect old checkbox signals
        for (row, col), conn_id in list(self._checkbox_connections.items()):
            widget = self.task_table_widget.cellWidget(row, col)
            if widget:
                try: widget.stateChanged.disconnect(conn_id)
                except (TypeError, RuntimeError): pass
            if (row,col) in self._checkbox_connections: del self._checkbox_connections[(row,col)]

        self.task_table_widget.setRowCount(0)
        self.task_table_widget.setRowCount(len(tasks_list_of_dicts))

        for row, task_data in enumerate(tasks_list_of_dicts):
            task_id = task_data.get('id')
            is_completed = task_data.get('status') == '完了' # Determine completion from status

            checkbox = QCheckBox()
            checkbox.setChecked(is_completed)
            # Note: task_id from controller's _format_task_for_view is the DB ID.
            connection = lambda state, t_id=task_id: self.controller.handle_task_completion_change(t_id, state == Qt.Checked)
            checkbox.stateChanged.connect(connection)
            self._checkbox_connections[(row, 0)] = connection
            self.task_table_widget.setCellWidget(row, 0, checkbox)

            title_item = QTableWidgetItem(task_data.get('title', 'N/A'))
            title_item.setData(Qt.UserRole, task_id) # Store DB ID
            self.task_table_widget.setItem(row, 1, title_item)

            # Controller's _format_task_for_view provides 'due_date' as 'YYYY/MM/DD' string or None
            due_date_str = task_data.get('due_date', '')
            self.task_table_widget.setItem(row, 2, QTableWidgetItem(due_date_str if due_date_str else ''))

            status_str = task_data.get('status', 'N/A')
            self.task_table_widget.setItem(row, 3, QTableWidgetItem(status_str))
            
            # '繰り返し' (repeat) is not directly in the simple Task model or controller formatting yet.
            # If added, it would be task_data.get('repeat_display', 'N/A')
            self.task_table_widget.setItem(row, 4, QTableWidgetItem(task_data.get('project', ''))) # Example: show project here or add column

            # Style completed tasks
            text_color = QColor(150, 150, 150) if is_completed else QColor(0,0,0)
            for col_idx in range(1, self.task_table_widget.columnCount()): # Start from 1 to skip checkbox widget
                item = self.task_table_widget.item(row, col_idx)
                if item:
                    item.setForeground(text_color)
        
        # Restore selection or clear details
        if self.current_detail_task_id is not None:
            found_selected = False
            for r_idx in range(self.task_table_widget.rowCount()):
                id_item = self.task_table_widget.item(r_idx, 1) # Title item has UserRole with task ID
                if id_item and id_item.data(Qt.UserRole) == self.current_detail_task_id:
                    self.task_table_widget.setCurrentItem(id_item)
                    # Re-fetch details for the selected task as its data might have changed
                    self.controller.select_task(self.current_detail_task_id)
                    found_selected = True
                    break
            if not found_selected:
                self.clear_detail_panel()
        elif not tasks_list_of_dicts: # List is empty
            self.clear_detail_panel()


    def update_project_list_display(self, project_names_list):
        """プロジェクトリストUIを更新する. Expects a list of project name strings."""
        self.project_list_widget.clear()
        # Add "All Tasks" item first
        all_tasks_item = QListWidgetItem('🗃️ すべてのタスク')
        self.project_list_widget.addItem(all_tasks_item)
        
        for project_name in project_names_list:
            if project_name: # Ensure project_name is not None or empty
                item = QListWidgetItem(f'📂 {project_name}')
                self.project_list_widget.addItem(item)

    def display_task_detail(self, task_detail_dict):
        """指定されたタスクの詳細を右サイドパネルに表示する. Expects a dict from controller."""
        if not task_detail_dict or not task_detail_dict.get('id'): # Check for empty dict or missing ID
            self.clear_detail_panel()
            return

        self.current_detail_task_id = task_detail_dict.get('id')

        self.detail_title.setText(task_detail_dict.get('title', 'N/A'))
        
        # Controller's _format_task_details_for_view provides 'due_date' as 'YYYY/MM/DD' or "N/A"
        due_date_str = task_detail_dict.get('due_date', "N/A")
        # Assuming 'start_date' is not part of the formatted details for now.
        self.detail_planned_period.setText(f"期限日: {due_date_str}")

        self.detail_status.setText(f"状態: {task_detail_dict.get('status', 'N/A')}")
        # self.detail_repeat.setText(f"繰り返し: {task_detail_dict.get('repeat_display', 'N/A')}") # If 'repeat' is added
        self.detail_project.setText(f"プロジェクト: {task_detail_dict.get('project', 'なし')}")
        
        # 'estimated_time', 'actual_time', 'actual_start_date', 'actual_end_date'
        # are not in the current simple Task/Comment models or controller formatting.
        # If they were, they would be set here.
        # For now, keep them disabled or show placeholder text.
        self.detail_estimated_time.setText("予定時間: (未対応)")
        self.detail_actual_time_spin.setValue(0.0) # Placeholder
        self.detail_actual_time_spin.setEnabled(False)
        self.actual_start_date_edit.setDate(QDate()) # Placeholder
        self.actual_start_date_edit.setEnabled(False)
        self.actual_end_date_edit.setDate(QDate()) # Placeholder
        self.actual_end_date_edit.setEnabled(False)

        self.detail_description.setText(task_detail_dict.get('description', '説明なし'))
        
        self.comments_list_widget.clear()
        comments = task_detail_dict.get('comments', [])
        for comment_data in comments:
            # Assuming comment_data is a dict like {'id': 1, 'content': 'text', ...}
            # Controller should format timestamp if needed.
            item_text = comment_data.get('content', 'コメントなし')
            item = QListWidgetItem(item_text)
            item.setData(Qt.UserRole, comment_data.get('id')) # Store comment ID
            self.comments_list_widget.addItem(item)

        self.edit_task_btn.setEnabled(True)
        self.status_change_btn.setEnabled(True)
        self.delete_task_btn.setEnabled(True)
        self.comment_input.setEnabled(True)
        self.add_comment_btn.setEnabled(True)
        # Keep actuals disabled as they are not implemented in backend
        # self.detail_actual_time_spin.setEnabled(True)
        # self.actual_start_date_edit.setEnabled(True)
        # self.actual_end_date_edit.setEnabled(task_detail_dict.get('status') == '完了')


    def update_filter_label(self, label_text):
        """フィルタラベルのテキストを更新する"""
        self.filter_label.setText(label_text)