import sys
import datetime
from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, 
                            QHBoxLayout, QPushButton, QListWidget, QListWidgetItem,
                            QTextEdit, QMessageBox, QGroupBox, QLineEdit, QAbstractItemView,
                            QComboBox, QLabel, QInputDialog)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor

from services.backlog_service import BacklogService
from config.report_templates import AVAILABLE_TEMPLATES, ACTIVE_TEMPLATE
from ui.dialogs.template_editor_dialog import TemplateEditorDialog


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
        self.template = ACTIVE_TEMPLATE  # デフォルトテンプレートを使用
        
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
        
        # テンプレート選択
        template_layout = QHBoxLayout()
        template_layout.addWidget(QLabel("テンプレート:"))
        self.template_combo = QComboBox()
        for template_name in AVAILABLE_TEMPLATES.keys():
            self.template_combo.addItem(template_name)
        # アクティブなテンプレートを選択
        active_template_name = [name for name, template in AVAILABLE_TEMPLATES.items() 
                               if template == self.template]
        if active_template_name:
            self.template_combo.setCurrentText(active_template_name[0])
        self.template_combo.currentTextChanged.connect(self.change_template)
        template_layout.addWidget(self.template_combo)
        
        # テンプレート編集ボタン
        edit_template_btn = QPushButton("テンプレート編集")
        edit_template_btn.clicked.connect(self.edit_templates)
        template_layout.addWidget(edit_template_btn)
        
        template_layout.addStretch()
        main_layout.addLayout(template_layout)
        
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
        self.save_template_button = QPushButton("現在のテンプレートを保存")
        self.save_template_button.clicked.connect(self.save_custom_template)
        button_layout.addWidget(self.refresh_button)
        button_layout.addWidget(self.copy_button)
        button_layout.addWidget(self.save_template_button)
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
        
        # テンプレート選択
        template_label = QLabel("レポートテンプレート:")
        control_layout.addWidget(template_label)
        
        self.template_combo = QComboBox()
        self.template_combo.addItems(AVAILABLE_TEMPLATES)
        self.template_combo.setCurrentText(ACTIVE_TEMPLATE)
        control_layout.addWidget(self.template_combo)
        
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
        """タスクリストから日報を生成する"""
        import datetime
        from collections import defaultdict # defaultdict をインポート

        today = datetime.datetime.now().strftime('%Y/%m/%d')

        # プロジェクトごとにタスクをグループ化するための辞書
        tasks_by_project = defaultdict(list)

        def format_date(date_str):
            if not date_str:
                return ''
            try:
                # Handle datetime objects by converting to string
                if hasattr(date_str, 'strftime'):
                    return date_str.strftime('%Y-%m-%d')
                
                # First, standardize the format by replacing '/' with '-'
                date_str = date_str.replace('/', '-')
                
                # Handle timestamps with time component (like "2025-05-07 00:00:00")
                if ' ' in date_str:
                    date_str = date_str.split(' ')[0]
                
                # Handle ISO format (like "2025-05-07T00:00:00Z")
                if 'T' in date_str:
                    date_str = date_str.split('T')[0]
                
                # Now we should have just YYYY-MM-DD
                return date_str
            except Exception:
                return str(date_str)

        # タスクをプロジェクトごとに分類
        for task in tasks:
            project_name = "未分類タスク" # デフォルトのプロジェクト名
            task_info = {}

            if isinstance(task, dict):
                # Backlogタスク (services/backlog_service.py で取得したデータ)
                # 'projectName' キーが存在するか確認し、なければデフォルト値を使用
                project_name = task.get('projectName') or project_name
                
                # ステータスに基づいた実績期間を設定
                status = task.get('status', '')
                actual_start = ''
                actual_end = ''
                
                # ステータスに基づいて実績日付を推定
                if status in ['完了', '処理済み']: 
                    # 完了タスクは開始日があれば使い、終了日は今日
                    actual_start = task.get('startDate', '')
                    actual_end = task.get('completedDate', '') or datetime.datetime.now().strftime('%Y-%m-%d')
                elif status in ['進行中', '処理中']:
                    # 進行中タスクは開始日があれば使い、終了日はなし
                    actual_start = task.get('startDate', '') or datetime.datetime.now().strftime('%Y-%m-%d')
                    actual_end = ''
                
                task_info = {
                    'title': task.get('summary', 'タイトルなし'),
                    'issue_key': task.get('issueKey', ''),
                    'start_date': format_date(task.get('startDate', '')),
                    'due_date': format_date(task.get('dueDate', '')),
                    # APIで直接提供されていない場合は、ステータスから推定した値を使用
                    'actual_start_date': format_date(actual_start), 
                    'actual_end_date': format_date(actual_end),
                    'progress': status or '不明',
                    'comment': task.get('description', ''),
                    'estimated_time': float(task.get('estimatedHours', 0) or 0),
                    'actual_time': float(task.get('actualHours', 0) or 0),
                    'source': 'backlog'
                }
            else:
                # ローカルタスク (Taskオブジェクト)
                # Taskオブジェクトに 'project' 属性があると仮定し、なければデフォルト値を使用
                project_name = getattr(task, 'project', project_name)
                status = getattr(task, 'status', '')
                
                # ステータスに基づいて実績値を設定
                actual_start = getattr(task, 'actual_start_date', '')
                actual_end = getattr(task, 'actual_end_date', '')
                
                # 実績日付がない場合はステータスから推定
                if not actual_start and status in ['進行中', '処理中', '完了', '処理済み']:
                    actual_start = getattr(task, 'start_date', '') or datetime.datetime.now().strftime('%Y-%m-%d')
                if not actual_end and status in ['完了', '処理済み']:
                    actual_end = datetime.datetime.now().strftime('%Y-%m-%d')
                
                task_info = {
                    'title': getattr(task, 'title', 'タイトルなし'),
                    'issue_key': getattr(task, 'issue_key', ''),
                    'start_date': format_date(getattr(task, 'start_date', '')),
                    'due_date': format_date(getattr(task, 'due_date', '')),
                    'actual_start_date': format_date(actual_start),
                    'actual_end_date': format_date(actual_end),                    'progress': status or getattr(task, 'progress', '順調'),
                    'comment': getattr(task, 'description', ''),
                    'estimated_time': float(getattr(task, 'estimated_time', 0.0)),
                    'actual_time': float(getattr(task, 'actual_time', 0.0)),
                    'source': getattr(task, 'source', 'local').lower(),
                    'comments': getattr(task, 'comments', [])
                }

            # プロジェクト名がNoneや空文字列の場合も考慮
            if not project_name:
                project_name = "未分類タスク"

            tasks_by_project[project_name].append(task_info)        # レポート生成        # プロジェクト名でソート (例: "未分類タスク" を最後に持ってくるなど調整可能)
        project_keys = sorted(tasks_by_project.keys(), key=lambda x: (x == "未分類タスク", x))

        # レポート変数を初期化
        report = ""

        # テンプレートを使用してレポートを生成
        for project_name in project_keys:            # プロジェクト名をテンプレートに適用
            try:
                report += self.template['project_title'].format(project_name=project_name)
            except KeyError as e:
                # テンプレートに存在しないキーが使用された場合のエラーハンドリング
                print(f"テンプレートエラー - プロジェクトタイトル: {e}")
                # 安全な代替方法で処理
                report += f"● {project_name}\n"
            except Exception as e:
                print(f"プロジェクトタイトルのフォーマットエラー: {e}")
                report += f"● {project_name}\n"
            
            project_tasks = tasks_by_project[project_name]

            for i, task in enumerate(project_tasks, 1):
                # 予定期間のフォーマット (確実に format_date を通す)
                start_date = task['start_date'] if task['start_date'] else '?'
                due_date = task['due_date'] if task['due_date'] else '?'
                
                # 実績期間のフォーマット (確実に format_date を通す)
                actual_start = task['actual_start_date'] if task['actual_start_date'] else ''
                actual_end = task['actual_end_date'] if task['actual_end_date'] else ''
                
                if not actual_start and not actual_end:
                    # 実績開始日も終了日もなければ「未開始」または「未設定」
                    actual_period = "未開始" if task['start_date'] else "未設定"
                elif not actual_start:
                    # 実績終了日のみある場合（通常はないが念のため）
                    actual_period = f"? ～ {actual_end}"
                elif not actual_end:
                    # 実績開始日のみある場合（進行中）
                    actual_period = f"{actual_start} ～ ?"
                else:
                    actual_period = f"{actual_start} ～ {actual_end}"

                # テンプレートを適用するためのコンテキスト辞書を準備
                context = {
                    'index': i,
                    'title': task['title'],
                    'issue_key': task['issue_key'] or '',
                    'start_date': start_date,
                    'due_date': due_date,
                    'progress': task['progress'],
                    'actual_period': actual_period,
                    'actual_start_date': actual_start or '?',
                    'actual_end_date': actual_end or '?',
                    'actual_time': task['actual_time'],
                    'estimated_time': task['estimated_time'],
                    'comment': task['comment'] or '特になし'
                }
                  # タスクのタイトル部分をフォーマット
                try:
                    report += self.template['task_title'].format(**context)
                except KeyError as e:
                    print(f"テンプレートエラー - タスクタイトル: 不明なキー {e}")
                    # 安全なフォールバック
                    report += f"    {i}. {task['issue_key']} {task['title']}\n"
                except Exception as e:
                    print(f"タスクタイトルのフォーマットエラー: {e}")
                    report += f"    {i}. {task['issue_key']} {task['title']}\n"
                
                # タスクの詳細部分をフォーマット
                try:
                    report += self.template['task_details'].format(**context)
                except KeyError as e:
                    print(f"テンプレートエラー - タスク詳細: 不明なキー {e}")
                    # 簡易的なフォールバック
                    report += f"        進捗状況：{task['progress']}\n        コメント：{task['comment'] or '特になし'}\n"
                except Exception as e:
                    print(f"タスク詳細のフォーマットエラー: {e}")
                    report += f"        進捗状況：{task['progress']}\n        コメント：{task['comment'] or '特になし'}\n"
                  # コメント履歴があれば表示
                if task.get('comments'):
                    try:
                        report += self.template['comment_history_header']
                    except KeyError:
                        print("テンプレートエラー - コメント履歴ヘッダーが定義されていません")
                        report += "        コメント履歴：\n"
                    except Exception as e:
                        print(f"コメント履歴ヘッダーのフォーマットエラー: {e}")
                        report += "        コメント履歴：\n"
                        
                    for comment in task['comments']:
                        if isinstance(comment, dict) and 'timestamp' in comment and 'text' in comment:
                            timestamp = comment['timestamp']
                            if hasattr(timestamp, 'strftime'):
                                timestamp_str = timestamp.strftime('%Y/%m/%d %H:%M')
                            else:
                                timestamp_str = str(timestamp)
                            
                            # コメントをフォーマット
                            try:
                                report += self.template['comment_entry'].format(
                                    timestamp=timestamp_str,
                                    text=comment['text']
                                )
                            except KeyError as e:
                                print(f"テンプレートエラー - コメントエントリ: 不明なキー {e}")
                                report += f"            {timestamp_str}: {comment['text']}\n"
                            except Exception as e:
                                print(f"コメントエントリのフォーマットエラー: {e}")
                                report += f"            {timestamp_str}: {comment['text']}\n"
                  # タスクの区切り
                try:
                    report += self.template['task_separator']
                except KeyError:
                    print("テンプレートエラー - タスク区切りが定義されていません")
                    report += "\n"
                except Exception as e:
                    print(f"タスク区切りのフォーマットエラー: {e}")
                    report += "\n"
            
            # プロジェクト間の区切り
            try:
                report += self.template['project_separator']
            except KeyError:
                print("テンプレートエラー - プロジェクト区切りが定義されていません")
                report += "\n"
            except Exception as e:
                print(f"プロジェクト区切りのフォーマットエラー: {e}")
                report += "\n"

        # レポート末尾の余分な改行を削除
        return report.strip()
    
    def copy_to_clipboard(self):
        """レポートをクリップボードにコピー"""
        clipboard = QApplication.clipboard()
        clipboard.setText(self.preview_text.toPlainText())
        QMessageBox.information(None, "コピー完了", "日報テキストをクリップボードにコピーしました。")
    def show(self):
        """ウィンドウを表示"""
        self.window.show()
        
    def change_template(self, template_name):
        """テンプレートを変更する"""
        # 最新のテンプレートリストを取得するためにモジュールを再読み込み
        print(f"テンプレートを変更: {template_name}")
        
        try:
            # 強制的に再読み込みを行う
            import sys
            import importlib
            
            if 'config.report_templates' in sys.modules:
                del sys.modules['config.report_templates']
            
            from config import report_templates
            importlib.reload(report_templates)
            report_templates.load_custom_templates()
            
            from config.report_templates import AVAILABLE_TEMPLATES
            
            print(f"利用可能なテンプレート: {list(AVAILABLE_TEMPLATES.keys())}")
            
            if template_name in AVAILABLE_TEMPLATES:
                self.template = AVAILABLE_TEMPLATES[template_name]
                self.current_template_name = template_name
                self.update_preview()  # プレビューを更新
                print(f"テンプレート '{template_name}' を適用しました")
            else:
                print(f"警告: テンプレート '{template_name}' が見つかりません")
                # 存在しないテンプレートが指定された場合はデフォルトに戻す
                if 'デフォルト' in AVAILABLE_TEMPLATES:
                    self.template = AVAILABLE_TEMPLATES['デフォルト']
                    self.current_template_name = 'デフォルト'
                    self.update_preview()
                    print("デフォルトテンプレートを適用しました")
        except Exception as e:
            print(f"テンプレート変更エラー: {e}")
            import traceback
            traceback.print_exc()
            self.update_preview()
            print("デフォルトテンプレートを適用しました")
        except Exception as e:
            print(f"テンプレート変更エラー: {e}")
            import traceback
            traceback.print_exc()

    def save_custom_template(self):
        """現在のテンプレートをカスタムテンプレートとして保存する"""
        import json
        import os
        
        try:
            # カスタムテンプレート保存先ディレクトリの確認
            config_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config")
            custom_templates_path = os.path.join(config_dir, "custom_templates.json")
            print(f"テンプレート保存パス: {custom_templates_path}")
            
            # テンプレート名の取得
            template_name, ok = QInputDialog.getText(
                self.window, 
                "テンプレートを保存", 
                "テンプレート名を入力してください:", 
                text="マイテンプレート"
            )
            
            if not ok or not template_name:
                return
            
            # 既存のカスタムテンプレートの読み込み
            custom_templates = {}
            if os.path.exists(custom_templates_path):
                try:
                    with open(custom_templates_path, 'r', encoding='utf-8') as f:
                        custom_templates = json.load(f)
                except Exception as e:
                    print(f"既存テンプレートの読み込みエラー: {e}")
            
            # 現在のテンプレートを保存
            custom_templates[template_name] = self.template
            
            # JSONとして保存
            with open(custom_templates_path, 'w', encoding='utf-8') as f:
                json.dump(custom_templates, f, ensure_ascii=False, indent=4)
            
            # 設定ファイルを再読み込み
            import sys
            if 'config.report_templates' in sys.modules:
                del sys.modules['config.report_templates']
                
            from config.report_templates import AVAILABLE_TEMPLATES
            
            # カスタムテンプレートを明示的に再読み込み
            from config import report_templates
            report_templates.load_custom_templates()
            
            # コンボボックスを更新
            current_template = template_name  # 新しく作成したテンプレートを選択
            self.template_combo.clear()
            
            print(f"利用可能なテンプレート（保存後）: {list(AVAILABLE_TEMPLATES.keys())}")
            
            for name in AVAILABLE_TEMPLATES.keys():
                self.template_combo.addItem(name)
            
            # 新しいテンプレートを選択
            index = self.template_combo.findText(current_template)
            if index >= 0:
                self.template_combo.setCurrentIndex(index)
                self.template = AVAILABLE_TEMPLATES[current_template]
                self.update_preview()
            
            QMessageBox.information(
                self.window, 
                "保存完了", 
                f"テンプレート「{template_name}」を保存しました。\nテンプレートはすぐに使用できます。"
            )
            
        except Exception as e:
            QMessageBox.critical(
                self.window, 
                "保存エラー", 
                f"テンプレートの保存中にエラーが発生しました: {str(e)}"
            )
    
    def edit_templates(self):
        """テンプレート編集ダイアログを開く"""
        dialog = TemplateEditorDialog(self.window)
        if dialog.exec_():
            # ダイアログが閉じられたら、テンプレートを再読み込み
            from config import report_templates
            import importlib
            
            # report_templates モジュールを完全に再読み込み
            # まず、sys.modulesからクリア
            import sys
            if 'config.report_templates' in sys.modules:
                del sys.modules['config.report_templates']
            
            # そしてモジュールを再インポート
            from config.report_templates import AVAILABLE_TEMPLATES, DEFAULT_TEMPLATE
            
            # カスタムテンプレートを明示的に再読み込み
            report_templates.load_custom_templates()
            
            # コンボボックスを更新
            current_template = self.template_combo.currentText()
            self.template_combo.clear()
            
            print(f"利用可能なテンプレート: {list(AVAILABLE_TEMPLATES.keys())}")
            
            for template_name in AVAILABLE_TEMPLATES.keys():
                self.template_combo.addItem(template_name)
            
            # 前回選択していたテンプレートがあれば再選択
            index = self.template_combo.findText(current_template)
            if index >= 0:
                self.template_combo.setCurrentIndex(index)
                # テンプレートを更新
                self.template = AVAILABLE_TEMPLATES[current_template]
            else:
                # なければデフォルトテンプレートを選択
                self.template_combo.setCurrentText("デフォルト")
                self.template = DEFAULT_TEMPLATE
            
            # プレビューを更新
            self.update_preview()
            
            QMessageBox.information(
                self.window,
                "テンプレート更新",
                f"テンプレートが更新されました。利用可能なテンプレート: {len(AVAILABLE_TEMPLATES)}個"
            )


def main():
    app = QApplication(sys.argv)
    window = BacklogDailyReportApp()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()