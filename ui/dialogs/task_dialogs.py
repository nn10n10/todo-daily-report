from PyQt5.QtWidgets import (
    QDialog, QLineEdit, QFormLayout, QDateEdit, QComboBox, QTextEdit,
    QPushButton, QHBoxLayout, QLabel, QDoubleSpinBox, QCheckBox, QSpinBox,
    QGroupBox, QVBoxLayout
)
from PyQt5.QtCore import QDate, Qt
from database.reminder_manager import get_reminder_settings, get_task_reminder_setting

# --- AddTaskDialog ---
class AddTaskDialog(QDialog):
    def __init__(self, projects=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle('新しいタスクを追加')
        self.setMinimumWidth(400)
        self.projects = projects or []
        self.setup_ui()

    def keyPressEvent(self, event):
        # Enter キーが押された場合、通常のキーイベント処理を行わず、accept() を呼び出す
        if event.key() == Qt.Key_Return or event.key() == Qt.Key_Enter:
            # Shift キーが同時に押されている場合は通常の改行動作を許可
            if event.modifiers() & Qt.ShiftModifier and isinstance(self.focusWidget(), QTextEdit):
                super().keyPressEvent(event)
            else:
                # タイトルが入力されているか確認
                if not self.title_edit.text().strip():
                    # タイトルが空の場合は、タイトル入力欄にフォーカスを移動
                    self.title_edit.setFocus()
                    # タイトル欄を強調表示
                    self.title_edit.setStyleSheet("background-color: #ffcccc;")
                    return
                # フォームを確定
                self.accept()
        else:
            # その他のキーイベントは通常処理
            super().keyPressEvent(event)

    def setup_ui(self):
        layout = QFormLayout(self)

        self.title_edit = QLineEdit()
        layout.addRow('タイトル*:', self.title_edit) # 必須マーク
        
        # タイトル入力フィールドで Enter キーが押されたときのイベント処理
        self.title_edit.textChanged.connect(self.reset_title_style)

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
        self.estimated_time_spin = QDoubleSpinBox() # QDoubleSpinBoxを使用
        self.estimated_time_spin.setSuffix(" h") # 単位表示
        self.estimated_time_spin.setDecimals(1) # 小数点以下1桁
        self.estimated_time_spin.setSingleStep(0.5) # 0.5時間刻み        self.estimated_time_spin.setRange(0, 999) # 範囲設定
        layout.addRow('予定時間:', self.estimated_time_spin)
        
        # --- リマインダー設定を追加 ---
        reminder_group = QGroupBox("リマインダー設定")
        reminder_layout = QVBoxLayout()
        
        self.reminder_enabled_checkbox = QCheckBox("このタスクのリマインダーを有効にする")
        self.reminder_enabled_checkbox.setChecked(True)
        reminder_layout.addWidget(self.reminder_enabled_checkbox)
        
        custom_timing_layout = QHBoxLayout()
        self.custom_timing_checkbox = QCheckBox("カスタム時間を設定")
        self.custom_timing_checkbox.stateChanged.connect(self.toggle_custom_timing)
        self.custom_timing_spinbox = QSpinBox()
        self.custom_timing_spinbox.setMinimum(0)
        self.custom_timing_spinbox.setMaximum(30)  # 最大30日前まで
        self.custom_timing_spinbox.setSuffix(" 日前")
        self.custom_timing_spinbox.setValue(0)  # デフォルト値（当日）
        self.custom_timing_spinbox.setEnabled(False)
        
        custom_timing_layout.addWidget(self.custom_timing_checkbox)
        custom_timing_layout.addWidget(self.custom_timing_spinbox)
        custom_timing_layout.addStretch()
        
        reminder_layout.addLayout(custom_timing_layout)
        reminder_group.setLayout(reminder_layout)
        layout.addRow('', reminder_group)
          # グローバル設定を取得して表示
        global_settings = get_reminder_settings()
        reminder_info = QLabel(f"(グローバル設定: {global_settings['default_timing']}日前)")
        reminder_info.setStyleSheet("color: #666;")
        reminder_layout.addWidget(reminder_info)
        # ----------------------------

        button_layout = QHBoxLayout()
        self.cancel_button = QPushButton('キャンセル')
        self.cancel_button.clicked.connect(self.reject)
        self.add_button = QPushButton('追加')
        self.add_button.clicked.connect(self.accept)
        button_layout.addWidget(self.cancel_button)
        button_layout.addWidget(self.add_button)
        layout.addRow('', button_layout)

    def reset_title_style(self):
        """タイトル入力欄のスタイルをリセット"""
        self.title_edit.setStyleSheet("")

    def toggle_custom_timing(self, state):
        """カスタム時間設定の有効/無効を切り替える"""
        self.custom_timing_spinbox.setEnabled(state == Qt.Checked)

    def accept(self):
        """OKボタンが押されたとき、追加前にタイトルのバリデーションをチェック"""
        if not self.title_edit.text().strip():
            # タイトルが空の場合は、タイトル入力欄にフォーカスを移動して処理を中止
            self.title_edit.setFocus()
            self.title_edit.setStyleSheet("background-color: #ffcccc;")
            return
        
        # 親クラスの accept メソッドを呼び出して、ダイアログを閉じる
        super().accept()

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
              # リマインダー設定取得
        reminder_enabled = self.reminder_enabled_checkbox.isChecked()
        reminder_days = self.custom_timing_spinbox.value() if self.custom_timing_checkbox.isChecked() else None

        return {
            'title': self.title_edit.text(),
            'start_date': self.start_date_edit.date().toString('yyyy/MM/dd'), # 開始日を取得
            'due_date': self.due_date_edit.date().toString('yyyy/MM/dd'), # 終了日(期限日)を取得
            'status': self.status_combo.currentText(), # 状態を取得
            'repeat': repeat_map[self.repeat_combo.currentText()],
            'description': self.description_edit.toPlainText(),
            'project': project,
            'estimated_time': self.estimated_time_spin.value(), # 予定時間を取得
            'reminder_enabled': reminder_enabled,
            'reminder_days': reminder_days
        }

# --- EditTaskDialog ---
class EditTaskDialog(AddTaskDialog):
    def __init__(self, task=None, projects=None, parent=None):
        super().__init__(projects=projects, parent=parent)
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
                # datetime オブジェクトの場合はそのまま使用
                if hasattr(self.task.start_date, 'year'):
                    self.start_date_edit.setDate(QDate(self.task.start_date.year, self.task.start_date.month, self.task.start_date.day))
                # 文字列の場合は適切にパース
                else:
                    # ISO形式のTを含む日付を処理
                    start_part = self.task.start_date.split('T')[0] if 'T' in self.task.start_date else self.task.start_date
                    # スラッシュとハイフンの両方に対応
                    if '/' in start_part:
                        start_date_parts = start_part.split('/')
                    elif '-' in start_part:
                        start_date_parts = start_part.split('-')
                    else:
                        raise ValueError(f"未対応の日付形式: {start_part}")
                    
                    self.start_date_edit.setDate(QDate(int(start_date_parts[0]), int(start_date_parts[1]), int(start_date_parts[2])))
            else:
                self.start_date_edit.setDate(QDate.currentDate()) # なければ今日
        except (ValueError, IndexError, AttributeError) as e:
            print(f"警告: 不正な開始日付形式 '{getattr(self.task, 'start_date', 'N/A')}'。今日の日付を使用します。エラー: {e}")
            self.start_date_edit.setDate(QDate.currentDate())

        try:
            if self.task.due_date:
                # datetime オブジェクトの場合はそのまま使用
                if hasattr(self.task.due_date, 'year'):
                    self.due_date_edit.setDate(QDate(self.task.due_date.year, self.task.due_date.month, self.task.due_date.day))
                # 文字列の場合は適切にパース
                else:
                    # ISO形式のTを含む日付を処理
                    date_part = self.task.due_date.split('T')[0] if 'T' in self.task.due_date else self.task.due_date
                    # スラッシュとハイフンの両方に対応
                    if '/' in date_part:
                        due_date_parts = date_part.split('/')
                    elif '-' in date_part:
                        due_date_parts = date_part.split('-')
                    else:
                        raise ValueError(f"未対応の日付形式: {date_part}")
                    
                    self.due_date_edit.setDate(QDate(int(due_date_parts[0]), int(due_date_parts[1]), int(due_date_parts[2])))
            else:
                self.due_date_edit.setDate(QDate.currentDate()) # なければ今日
        except (ValueError, IndexError, AttributeError) as e:
            print(f"警告: 不正な終了日付(期限日)形式 '{getattr(self.task, 'due_date', 'N/A')}'。今日の日付を使用します。エラー: {e}")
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
            
        # --- リマインダー設定を設定 ---
        if hasattr(self.task, 'reminder_enabled'):
            self.reminder_enabled_checkbox.setChecked(self.task.reminder_enabled)
            
        if hasattr(self.task, 'reminder_days') and self.task.reminder_days is not None:
            self.custom_timing_checkbox.setChecked(True)
            self.custom_timing_spinbox.setEnabled(True)
            self.custom_timing_spinbox.setValue(self.task.reminder_days)