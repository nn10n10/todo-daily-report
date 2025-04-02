import sys
from datetime import datetime, timedelta
from PyQt5.QtWidgets import (
    QApplication, QWidget, QMainWindow, QVBoxLayout, QHBoxLayout,
    QListWidget, QTextEdit, QPushButton, QLabel, QListWidgetItem,
    QCalendarWidget, QSplitter, QDialog, QLineEdit, QFormLayout,
    QDateEdit, QComboBox, QCheckBox, QMessageBox, QInputDialog,
    QGroupBox, QScrollArea
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QIcon, QColor

class Task:
    def __init__(self, title, due_date, repeat=None, description='', completed=False, project=''):
        self.title = title
        self.due_date = due_date
        self.repeat = repeat  # None, "毎日", "毎週", "毎月"
        self.description = description
        self.completed = completed
        self.project = project
        self.comments = []
        self.creation_date = datetime.now().strftime("%Y/%m/%d")

    def add_comment(self, comment):
        timestamp = datetime.now().strftime("%Y/%m/%d %H:%M")
        self.comments.append(f"{timestamp}: {comment}")

    def to_display_string(self):
        # --- 変更1: ステータスプレフィックスを削除 ---
        # status = "☑️" if self.completed else "☐" # 削除済み
        repeat_text = f"（{self.repeat_text()}）" if self.repeat else ""
        # return f"{status} {self.title}{repeat_text} - 期限: {self.due_date}" # Old
        return f"{self.title}{repeat_text} - 期限: {self.due_date}" # New (without status emoji)

    def repeat_text(self):
        if self.repeat == "daily":
            return "毎日"
        elif self.repeat == "weekly":
            return "毎週"
        elif self.repeat == "monthly":
            return "毎月"
        else:
            return ""

# --- AddTaskDialog と EditTaskDialog は変更なし ---
class AddTaskDialog(QDialog):
    def __init__(self, parent=None, projects=None):
        super().__init__(parent)
        self.setWindowTitle('新しいタスクを追加')
        self.setMinimumWidth(400)
        self.projects = projects or []
        self.setup_ui()

    def setup_ui(self):
        layout = QFormLayout(self)

        # タイトル入力
        self.title_edit = QLineEdit()
        layout.addRow('タイトル:', self.title_edit)

        # 期限日設定
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(QDate.currentDate())
        layout.addRow('期限日:', self.date_edit)

        # 繰り返し設定
        self.repeat_combo = QComboBox()
        self.repeat_combo.addItems(['なし', '毎日', '毎週', '毎月'])
        layout.addRow('繰り返し:', self.repeat_combo)

        # プロジェクト設定
        self.project_combo = QComboBox()
        self.project_combo.addItem('なし')
        self.project_combo.addItems(self.projects)
        self.project_combo.setEditable(True)
        layout.addRow('プロジェクト:', self.project_combo)

        # 説明入力
        self.description_edit = QTextEdit()
        layout.addRow('説明:', self.description_edit)

        # ボタン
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
            'due_date': self.date_edit.date().toString('yyyy/MM/dd'),
            'repeat': repeat_map[self.repeat_combo.currentText()],
            'description': self.description_edit.toPlainText(),
            'project': project
        }

class EditTaskDialog(AddTaskDialog):
    def __init__(self, parent=None, projects=None, task=None):
        super().__init__(parent, projects)
        self.setWindowTitle('タスクを編集')
        self.task = task
        self.fill_task_data()

    def fill_task_data(self):
        if not self.task:
            return

        self.title_edit.setText(self.task.title)

        date_parts = self.task.due_date.split('/')
        self.date_edit.setDate(QDate(int(date_parts[0]), int(date_parts[1]), int(date_parts[2])))

        repeat_map = {
            None: 'なし',
            'daily': '毎日',
            'weekly': '毎週',
            'monthly': '毎月'
        }
        self.repeat_combo.setCurrentText(repeat_map[self.task.repeat])

        if self.task.project:
            if self.task.project in self.projects:
                self.project_combo.setCurrentText(self.task.project)
            else:
                # タスクに存在するがメインリストにない場合、プロジェクトをコンボボックスに追加
                # これは、プロジェクトが何らかの理由でメインリストから削除された場合に発生する可能性があります
                # 編集可能なコンボボックスに現在のプロジェクトが含まれていることを確認
                current_items = [self.project_combo.itemText(i) for i in range(self.project_combo.count())]
                if self.task.project not in current_items:
                    self.project_combo.addItem(self.task.project)
                self.project_combo.setCurrentText(self.task.project)
        else:
            self.project_combo.setCurrentText('なし')

        self.description_edit.setPlainText(self.task.description)


class TaskManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('タスク管理ツール')
        self.setGeometry(100, 100, 1200, 700)
        self.tasks = []
        self.current_filter = 'すべてのタスク'
        self.projects = []
        self._block_item_changed = False # itemChangedハンドラーでの再帰を防ぐためのフラグ

        # サンプルデータ
        self.add_sample_tasks()

        self.setup_ui()
        self.update_task_list()

    def add_sample_tasks(self):
        tasks = [
            Task('ゴミ出し', '2025/03/26', 'weekly', '燃えるゴミの日', False, '家事'),
            Task('報告書を提出', '2025/03/30', None, '月次報告書をまとめて提出する', False, '仕事'),
            Task('プロジェクト会議', '2025/03/28', 'monthly', '毎月のプロジェクト進捗確認会議を実施。', False, '仕事'),
            Task('完了したタスクのテスト', '2025/03/25', None, 'これは完了済みにする', True, 'テスト'),
        ]

        for task in tasks:
            self.tasks.append(task)
            if task.project and task.project not in self.projects:
                self.projects.append(task.project)

    def setup_ui(self):
        # メインのレイアウト
        main_widget = QWidget()
        main_layout = QHBoxLayout()

        # 左サイドバー（ナビゲーション）
        nav_layout = QVBoxLayout()
        nav_layout.addWidget(QLabel('📌 ナビゲーション'))

        # ナビゲーションボタン
        self.nav_buttons = {}
        nav_items = {
            '今日のタスク': self.filter_today_tasks,
            'すべてのタスク': self.filter_all_tasks,
            '繰り返しタスク': self.filter_recurring_tasks,
            '完了したタスク': self.filter_completed_tasks,
            'カレンダー': self.show_calendar_view
        }

        for label, func in nav_items.items():
            button = QPushButton(label)
            button.clicked.connect(func)
            nav_layout.addWidget(button)
            self.nav_buttons[label] = button

        # プロジェクト一覧
        nav_layout.addWidget(QLabel('📂 プロジェクト'))
        self.project_list = QListWidget()
        self.project_list.itemClicked.connect(self.filter_by_project)
        nav_layout.addWidget(self.project_list)
        self.update_project_list()

        # プロジェクト追加ボタン
        add_project_btn = QPushButton('➕ プロジェクト追加')
        add_project_btn.clicked.connect(self.add_project)
        nav_layout.addWidget(add_project_btn)

        nav_layout.addStretch()
        nav_widget = QWidget()
        nav_widget.setLayout(nav_layout)

        # メイン（タスクリスト）
        task_layout = QVBoxLayout()

        # タスクリスト上部のコントロールパネル
        control_layout = QHBoxLayout()
        self.filter_label = QLabel('🗃️ すべてのタスク')
        control_layout.addWidget(self.filter_label)
        control_layout.addStretch()

        add_task_btn = QPushButton('➕ 新しいタスク')
        add_task_btn.clicked.connect(self.add_task)
        control_layout.addWidget(add_task_btn)
        task_layout.addLayout(control_layout)

        # タスクリスト
        self.task_list = QListWidget()
        # self.task_list.itemDoubleClicked.connect(self.toggle_task_complete) # ダブルクリックは現在混乱を招く可能性があるため
        self.task_list.currentItemChanged.connect(self.display_task_detail)
        # --- 変更3: itemChangedシグナルを接続 ---
        self.task_list.itemChanged.connect(self.handle_item_changed)
        task_layout.addWidget(self.task_list)

        task_widget = QWidget()
        task_widget.setLayout(task_layout)

        # 右サイド（詳細表示） - ここに変更は不要ですが、コンテキストのために表示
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

        self.detail_date = QLabel()
        self.detail_layout.addWidget(self.detail_date)

        self.detail_repeat = QLabel()
        self.detail_layout.addWidget(self.detail_repeat)

        self.detail_project = QLabel()
        self.detail_layout.addWidget(self.detail_project)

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
        add_comment_btn = QPushButton("追加")
        add_comment_btn.clicked.connect(self.add_comment)
        comment_input_layout.addWidget(self.comment_input)
        comment_input_layout.addWidget(add_comment_btn)
        comments_layout.addLayout(comment_input_layout)

        comments_group.setLayout(comments_layout)
        self.detail_layout.addWidget(comments_group)

        button_layout = QHBoxLayout()
        self.edit_button = QPushButton("編集")
        self.edit_button.clicked.connect(self.edit_task)
        self.complete_button = QPushButton("完了/未完了") # ボタンテキストを明確化のために変更
        self.complete_button.clicked.connect(self.toggle_selected_task_complete) # 関数は後で変更
        self.delete_button = QPushButton("削除")
        self.delete_button.clicked.connect(self.delete_task)

        button_layout.addWidget(self.edit_button)
        button_layout.addWidget(self.complete_button)
        button_layout.addWidget(self.delete_button)
        self.detail_layout.addLayout(button_layout)

        self.detail_layout.addStretch()

        scroll_area.setWidget(self.detail_widget)
        detail_layout.addWidget(scroll_area)

        detail_widget = QWidget()
        detail_widget.setLayout(detail_layout)

        # スプリッター
        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(nav_widget)
        splitter.addWidget(task_widget)
        splitter.addWidget(detail_widget)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        splitter.setStretchFactor(2, 2)

        main_layout.addWidget(splitter)
        main_widget.setLayout(main_layout)
        self.setCentralWidget(main_widget)

        self.clear_detail_panel()

    def update_task_list(self):
        # 更新中のitemChangedシグナルをブロックして問題を防止
        self._block_item_changed = True
        self.task_list.clear()

        # フィルタリングされたタスクを決定（以前と同じロジック）
        if self.current_filter == '今日のタスク':
            filtered_tasks = self.get_today_tasks()
            self.filter_label.setText('🗓️ 今日のタスク')
        elif self.current_filter == '繰り返しタスク':
            filtered_tasks = [task for task in self.tasks if task.repeat]
            self.filter_label.setText('🔄 繰り返しタスク')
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

        # ソート: 未完了を先に、次に期限日で
        filtered_tasks.sort(key=lambda x: (x.completed, x.due_date))

        for task in filtered_tasks:
            item_text = task.to_display_string() # プレフィックスなしのテキスト
            item = QListWidgetItem(item_text)
            item.setData(Qt.UserRole, self.tasks.index(task)) # 元のインデックスを保存

            # --- 変更2: チェック可能フラグと状態を設定 ---
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable) # アイテムをチェック可能にする
            if task.completed:
                item.setCheckState(Qt.Checked)
                item.setForeground(QColor(150, 150, 150)) # 完了したタスクをグレー表示
            else:
                item.setCheckState(Qt.Unchecked)
                item.setForeground(QColor(0, 0, 0)) # 未完了が黒であることを確認

            self.task_list.addItem(item)

        # itemChangedシグナルを再有効化
        self._block_item_changed = False
        # 詳細パネルが現在選択されているアイテム（もしあれば）を反映することを確認
        current_item = self.task_list.currentItem()
        if current_item:
             self.display_task_detail(current_item, None)
        else:
             self.clear_detail_panel()


    def update_project_list(self):
        self.project_list.clear()
        for project in sorted(list(set(self.projects))): # setを使用して一意性を確保
             if project: # 空文字列が存在する場合に追加しないようにする
                 self.project_list.addItem(project)


    def get_today_tasks(self):
        today = datetime.now().strftime("%Y/%m/%d")
        # 未完了の期限切れタスクも含める
        return [
            task for task in self.tasks
            if (task.due_date == today and not task.completed) or \
               (task.due_date < today and not task.completed) # 期限切れタスクの追加を検討
        ]


    # --- 変更4: itemChangedハンドラーを実装 ---
    def handle_item_changed(self, item):
        """Handles changes to list items, specifically checkbox clicks."""
        if self._block_item_changed: # リスト更新中の実行を防止
            return

        index = item.data(Qt.UserRole)
        if index is None or index < 0 or index >= len(self.tasks):
            print(f"Warning: handle_item_changed called with invalid index {index}")
            return # 無効なアイテムまたはインデックス

        try:
            task = self.tasks[index]
        except IndexError:
            print(f"Error: Index {index} out of bounds for tasks list (length {len(self.tasks)})")
            self.update_task_list() # 更新して回復を試みる
            return

        new_check_state_bool = (item.checkState() == Qt.Checked)

        # タスクの状態更新が必要な場合のみ続行
        if task.completed != new_check_state_bool:
            task.completed = new_check_state_bool

            # 外観（テキスト色）を更新
            if task.completed:
                item.setForeground(QColor(150, 150, 150))
            else:
                item.setForeground(QColor(0, 0, 0))

            # このアイテムが選択されている場合、詳細パネルを更新
            if self.task_list.currentItem() == item:
                self.display_task_detail(item, None)

            # 現在のフィルターが完了ステータスに依存する場合、リストを更新
            # これにより、フィルタリングされたビューからアイテムが正しく表示/非表示されることを保証
            if self.current_filter in ['完了したタスク', '今日のタスク']: # 必要に応じて他の関連フィルターを追加
                 # 頻繁に呼び出された場合の潜在的な問題を回避するために、短い遅延またはsingleShotを使用しますか？
                 # 現時点では直接呼び出し。問題が発生した場合は、QTimer.singleShot(0, self.update_task_list)を検討
                 print(f"Refreshing list due to state change in filter: {self.current_filter}")
                 self.update_task_list()
            # else:
            #     # ソートのみが変更された場合、オプションで現在のビューを再ソート
            #     # これは複雑なので、現時点ではupdate_task_listの方が簡単
            #     pass


    def display_task_detail(self, current, previous):
        if not current:
            self.clear_detail_panel()
            return

        index = current.data(Qt.UserRole)
        if index is None or index < 0 or index >= len(self.tasks):
            self.clear_detail_panel()
            return

        try:
             task = self.tasks[index]
        except IndexError:
             print(f"Error: Index {index} out of bounds in display_task_detail")
             self.clear_detail_panel()
             return


        # 詳細情報を更新（以前と同じ）
        self.detail_title.setText(task.title)
        self.detail_date.setText(f"期限日: {task.due_date}")
        repeat_text = "繰り返し: " + task.repeat_text() if task.repeat else "繰り返し: なし"
        self.detail_repeat.setText(repeat_text)
        project_text = f"プロジェクト: {task.project}" if task.project else "プロジェクト: なし"
        self.detail_project.setText(project_text)
        self.detail_description.setText(task.description or "説明はありません")

        if task.comments:
            self.comments_list.setPlainText("\n".join(task.comments))
        else:
            self.comments_list.setPlainText("コメントはありません")

        # --- 変更6: タスクの状態に基づいてボタンテキストを更新 ---
        if task.completed:
            self.complete_button.setText("未完了に戻す")
        else:
            self.complete_button.setText("完了にする")

        # コントロールを有効化
        self.edit_button.setEnabled(True)
        self.complete_button.setEnabled(True)
        self.delete_button.setEnabled(True)
        self.comment_input.setEnabled(True)
        add_comment_btn = self.detail_widget.findChild(QPushButton, "add_comment_btn") # 名前を付けたと仮定
        if add_comment_btn: add_comment_btn.setEnabled(True)


    def clear_detail_panel(self):
        self.detail_title.setText("タスクを選択してください")
        self.detail_date.setText("")
        self.detail_repeat.setText("")
        self.detail_project.setText("")
        self.detail_description.setText("")
        self.comments_list.setPlainText("")
        self.comment_input.clear()
        self.edit_button.setEnabled(False)
        self.complete_button.setEnabled(False)
        self.complete_button.setText("完了/未完了") # ボタンテキストをリセット
        self.delete_button.setEnabled(False)
        self.comment_input.setEnabled(False)
        add_comment_btn = self.detail_widget.findChild(QPushButton, "add_comment_btn") # 名前を付けたと仮定
        if add_comment_btn: add_comment_btn.setEnabled(False)


    def add_task(self):
        dialog = AddTaskDialog(self, self.projects)
        if dialog.exec_():
            task_data = dialog.get_task_data()
            # 基本的な検証
            if not task_data['title']:
                 QMessageBox.warning(self, "入力エラー", "タスクのタイトルは必須です。")
                 return

            new_task = Task(
                title=task_data['title'],
                due_date=task_data['due_date'],
                repeat=task_data['repeat'],
                description=task_data['description'],
                project=task_data['project']
            )
            self.tasks.append(new_task)

            if new_task.project and new_task.project not in self.projects:
                self.projects.append(new_task.project)
                self.update_project_list()

            self.update_task_list()
            # 新しく追加されたタスクを選択しますか？ 見つけて現在のアイテムを設定
            # これには、新しいタスクインデックスに関連付けられたアイテムを見つける必要があります。
            new_task_index = len(self.tasks) - 1
            for i in range(self.task_list.count()):
                 item = self.task_list.item(i)
                 if item.data(Qt.UserRole) == new_task_index:
                     self.task_list.setCurrentItem(item)
                     break


    def edit_task(self):
        current_item = self.task_list.currentItem()
        if not current_item:
            return

        index = current_item.data(Qt.UserRole)
        try:
            task = self.tasks[index]
        except IndexError:
             print(f"Error: Index {index} out of bounds in edit_task")
             self.update_task_list() # データが不整合に見える場合はリストを更新
             return

        dialog = EditTaskDialog(self, self.projects, task)
        if dialog.exec_():
            task_data = dialog.get_task_data()
            if not task_data['title']:
                 QMessageBox.warning(self, "入力エラー", "タスクのタイトルは必須です。")
                 return

            # タスク詳細を更新
            task.title = task_data['title']
            task.due_date = task_data['due_date']
            task.repeat = task_data['repeat']
            task.description = task_data['description']

            old_project = task.project
            new_project = task_data['project']
            task.project = new_project

            # プロジェクトリストを更新
            project_changed = old_project != new_project
            needs_project_list_update = False

            if project_changed:
                 # 新しいプロジェクトが新規で空でない場合に追加
                 if new_project and new_project not in self.projects:
                     self.projects.append(new_project)
                     needs_project_list_update = True
                 # 古いプロジェクトの削除が必要か確認
                 if old_project and not any(t.project == old_project for t in self.tasks if t != task): # 新しいプロジェクトが置き換えたか、タスクがプロジェクトなしになったかを確認
                      # Check if new project replaced it or task became project-less
                      if new_project != old_project:
                           try:
                               self.projects.remove(old_project)
                               needs_project_list_update = True
                           except ValueError:
                               pass # すでに削除されているか、存在しなかった可能性があります

            if needs_project_list_update:
                self.update_project_list()

            # Update the list item text and potentially its position
            self.update_task_list() # ソート/フィルタリングが正しいことを確認する最も簡単な方法
            # 編集されたアイテムを再選択
            for i in range(self.task_list.count()):
                 item = self.task_list.item(i)
                 if item.data(Qt.UserRole) == index:
                     self.task_list.setCurrentItem(item)
                     # display_task_detailはsetCurrentItem -> currentItemChangedによって呼び出されます
                     break


    # --- 変更5: アイテムのチェック状態を変更するようにトグル関数を修正 ---
    # この関数は主に詳細パネルのボタンによってトリガーされるようになりました。
    def toggle_selected_task_complete(self):
        current_item = self.task_list.currentItem()
        if current_item:
            # Directly toggle the item's check state.
            # これにより、タスクデータとUIを更新するhandle_item_changedシグナルがトリガーされます。
            new_state = Qt.Unchecked if current_item.checkState() == Qt.Checked else Qt.Checked
            current_item.setCheckState(new_state) # これによりhandle_item_changedがトリガーされます


    # ダブルクリックが無効になっている場合、toggle_task_complete(self, item)はもう必要ないかもしれません
    # ダブルクリックを維持する場合、上記のようにチェック状態をトグルするだけにする必要があります:
    # def toggle_task_complete(self, item):
    #     if item:
    #         new_state = Qt.Unchecked if item.checkState() == Qt.Checked else Qt.Checked
    #         item.setCheckState(new_state)


    def delete_task(self):
        current_item = self.task_list.currentItem()
        if not current_item:
            return

        index = current_item.data(Qt.UserRole)
        try:
            task = self.tasks[index]
        except IndexError:
             print(f"Error: Index {index} out of bounds in delete_task")
             self.update_task_list()
             return

        reply = QMessageBox.question(
            self, 'タスク削除',
            f'タスク "{task.title}" を削除しますか？',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            project_to_check = task.project
            row = self.task_list.row(current_item) # タスクデータを削除する前に行を取得

            # メインリストからタスクを削除
            del self.tasks[index]

            # 削除されたタスクに関連付けられたプロジェクトが現在使用されていないか確認
            needs_project_update = False
            if project_to_check:
                 if not any(t.project == project_to_check for t in self.tasks):
                     try:
                         self.projects.remove(project_to_check)
                         needs_project_update = True
                     except ValueError:
                         pass # プロジェクトはすでに削除されている可能性があります

            if needs_project_update:
                self.update_project_list()

            # --- 重要: 削除されたアイテムの後のアイテムのUserRoleデータを更新 ---
            # self.tasksからアイテムが削除されると、後続のタスクのインデックスがずれます。
            # 残りのQListWidgetItemsに格納されているUserRoleデータを更新する必要があります。
            for i in range(self.task_list.count()):
                 item = self.task_list.item(i)
                 item_index = item.data(Qt.UserRole)
                 if item_index is not None and item_index > index:
                     item.setData(Qt.UserRole, item_index - 1)
            # --- UserRole更新終了 ---

            # リストウィジェット自体からアイテムを削除
            self.task_list.takeItem(row)

            # 削除されたアイテムが最後のアイテムだった場合、または選択がなくなった場合に詳細をクリア
            if self.task_list.count() == 0 or not self.task_list.currentItem():
                 self.clear_detail_panel()
            # 別のアイテムが自動的に選択された場合は、その詳細を表示
            elif self.task_list.currentItem():
                 self.display_task_detail(self.task_list.currentItem(), None)


    def add_comment(self):
        comment_text = self.comment_input.text().strip()
        if not comment_text:
            return

        current_item = self.task_list.currentItem()
        if not current_item:
            return

        index = current_item.data(Qt.UserRole)
        try:
            task = self.tasks[index]
        except IndexError:
            print(f"Error: Index {index} out of bounds in add_comment")
            return

        task.add_comment(comment_text)
        self.comment_input.clear()

        # コメント表示を更新
        self.comments_list.setPlainText("\n".join(task.comments))


    def add_project(self):
        project_name, ok = QInputDialog.getText(
            self, '新しいプロジェクト',
            'プロジェクト名を入力してください:'
        )

        if ok and project_name:
            project_name = project_name.strip()
            if project_name and project_name not in self.projects:
                self.projects.append(project_name)
                self.update_project_list()
            elif project_name in self.projects:
                 QMessageBox.information(self, "情報", f"プロジェクト '{project_name}' は既に存在します。")


    # --- フィルターメソッドは同じまま、更新をトリガーするだけ ---
    def filter_today_tasks(self):
        self.current_filter = '今日のタスク'
        self.update_task_list()
        self.project_list.clearSelection() # プロジェクト選択をクリア

    def filter_all_tasks(self):
        self.current_filter = 'すべてのタスク'
        self.update_task_list()
        self.project_list.clearSelection()

    def filter_recurring_tasks(self):
        self.current_filter = '繰り返しタスク'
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
        # ナビゲーションボタンの選択をクリアしますか？
        for button in self.nav_buttons.values():
             button.setStyleSheet("") # ハイライトを追加した場合、スタイルをリセット

    # --- カレンダービューは同じまま ---
    def show_calendar_view(self):
        calendar_dialog = QDialog(self)
        calendar_dialog.setWindowTitle('カレンダービュー')
        calendar_dialog.setMinimumSize(800, 600)

        layout = QVBoxLayout(calendar_dialog)

        calendar = QCalendarWidget()
        layout.addWidget(calendar)

        # Display area for tasks on selected date
        date_task_list = QListWidget() # 一貫性のためにQListWidgetを使用
        date_label = QLabel('日付を選択してください')

        def date_clicked(date):
            selected_date = date.toString('yyyy/MM/dd')
            date_label.setText(f'選択日: {selected_date} のタスク')

            # 選択した日付のタスクを検索
            date_tasks = [task for task in self.tasks if task.due_date == selected_date]
            date_tasks.sort(key=lambda x: (x.completed, x.title)) # その日のタスクをソート

            date_task_list.clear() # 前のリストをクリア
            if date_tasks:
                 for task in date_tasks:
                      # チェック状態インジケーター付きで表示（ここでは非対話的）
                      status_icon = "☑️" if task.completed else "☐"
                      item_text = f"{status_icon} {task.title}"
                      item = QListWidgetItem(item_text)
                      if task.completed:
                          item.setForeground(QColor(150, 150, 150))
                      date_task_list.addItem(item)
                      # 詳細ビューにジャンプするためにクリック可能にしたい場合は、タスクインデックスをここに保存することもできます
                      # item.setData(Qt.UserRole, self.tasks.index(task))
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
    window = TaskManager()
    window.show()
    sys.exit(app.exec_())