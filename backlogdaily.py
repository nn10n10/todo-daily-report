import sys
import datetime
import subprocess  # 添加subprocess模块用于启动后台程序
import os  # 添加os模块用于获取文件路径
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QPushButton, QListWidget, QListWidgetItem,
                            QTextEdit, QLabel, QMessageBox, QStatusBar, QComboBox, QDialog)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

from backlogServer import BacklogService
from settingDialog import SettingsDialog
from taskItem import TaskItem, TaskDetailsDialog


class BacklogDailyReportApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.backlog_service = None
        self.tasks = []
        self.task_details = {}  # タスク詳細情報を保存する辞書
        self.notifier_process = None  # 通知プロセスを保存する変数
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
        
        # 设置按钮
        self.settings_button = QPushButton('設定')
        self.settings_button.setFont(QFont('Arial', 11))
        self.settings_button.clicked.connect(self.open_settings)
        project_settings_layout.addWidget(self.settings_button)
        
        # 添加通知按钮
        self.notifier_button = QPushButton('通知を開始')
        self.notifier_button.setFont(QFont('Arial', 11))
        self.notifier_button.clicked.connect(self.toggle_notifier)
        project_settings_layout.addWidget(self.notifier_button)
        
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
    
    def toggle_notifier(self):
        """通知プログラムの開始/停止を切り替える"""
        if self.notifier_process is None or self.notifier_process.poll() is not None:
            # 通知プログラムが実行されていない場合、開始する
            self.start_notifier()
        else:
            # 通知プログラムが実行中の場合、停止する
            self.stop_notifier()
    
    def start_notifier(self):
        """通知プログラムを開始する"""
        try:
            # 現在のスクリプトと同じディレクトリにあるbacklog_notifier.pyを実行
            script_dir = os.path.dirname(os.path.abspath(__file__))
            notifier_path = os.path.join(script_dir, 'backlog_notifier.py')
            
            # Windowsの場合
            if sys.platform.startswith('win'):
                # プロセスを非表示で実行
                startup_info = subprocess.STARTUPINFO()
                startup_info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startup_info.wShowWindow = 0  # SW_HIDE
                
                self.notifier_process = subprocess.Popen(
                    [sys.executable, notifier_path],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    startupinfo=startup_info
                )
            else:
                # Mac/Linuxの場合
                self.notifier_process = subprocess.Popen(
                    [sys.executable, notifier_path],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
            
            # ボタンテキストを変更
            self.notifier_button.setText('通知を停止')
            self.statusBar.showMessage('通知プログラムを開始しました', 3000)
        except Exception as e:
            QMessageBox.critical(self, 'エラー', f'通知プログラムの開始に失敗しました: {str(e)}')
    
    def stop_notifier(self):
        """通知プログラムを停止する"""
        if self.notifier_process and self.notifier_process.poll() is None:
            try:
                # Windowsの場合
                if sys.platform.startswith('win'):
                    subprocess.call(['taskkill', '/F', '/T', '/PID', str(self.notifier_process.pid)])
                else:
                    # Mac/Linuxの場合
                    self.notifier_process.terminate()
                    self.notifier_process.wait(timeout=3)
                
                self.notifier_process = None
                self.notifier_button.setText('通知を開始')
                self.statusBar.showMessage('通知プログラムを停止しました', 3000)
            except Exception as e:
                QMessageBox.warning(self, '警告', f'通知プログラムの停止に失敗しました: {str(e)}')
    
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
        """选択されたタスクの詳細情報を収集"""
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
        """日報を生成"""
        selected_tasks = self._get_selected_tasks()
        
        if not selected_tasks:
            QMessageBox.information(self, '注意', 'タスクを選択してください')
            return
        
        # タスクの詳細
        if not self.collect_task_details(selected_tasks):
            return
        
        current_text = self.report_text.toPlainText().strip()
        
        if current_text:
            # あるなら追加
            self._append_to_existing_report(selected_tasks, current_text)
        else:
            # 新しい日報を作成
            report = self._create_new_report(selected_tasks)
            self.report_text.setText(report)
        
        self.statusBar.showMessage('日報が生成されました', 3000)

    def _get_selected_tasks(self):
        """セレクトされたタスクを取得"""
        selected_tasks = []
        
        for i in range(self.task_list.count()):
            item = self.task_list.item(i)
            widget = self.task_list.itemWidget(item)
            if widget.checkbox.isChecked():
                selected_tasks.append(widget.task)
        
        return selected_tasks

    def _append_to_existing_report(self, selected_tasks, current_text):
        """既存の日報に新しいタスクを追加"""
        import re
        
        # 現在の日報から最後のタスク番号を取得
        task_numbers = re.findall(r'(\d+)．', current_text)
        last_task_number = int(task_numbers[-1]) if task_numbers else 0
        
        # 新しいタスクのテキストを生成
        tasks_report = self._format_tasks_text(selected_tasks, start_index=last_task_number + 1)
        
        # 本日の作業内容部分の後に追加
        work_content_match = re.search(r'(■\s*本日の作業内容\n)([\s\S]*?)(■\s*間接業務|$)', current_text)
        
        if work_content_match:
            before_work = current_text[:work_content_match.start(2)]
            after_work = current_text[work_content_match.end(2):]
            
            self.report_text.setText(before_work + work_content_match.group(2) + tasks_report + after_work)
        else:
            self.report_text.append("\n" + tasks_report)

    def _create_new_report(self, selected_tasks):
        """新しい日報を作成"""
        today = datetime.datetime.now().strftime('%Y/%m/%d')
        
        report = f"【作業日報】{today}\n\n"
        report += "■ 本日の作業内容\n"
        
        report += self._format_tasks_text(selected_tasks)
        
        report += "■ 間接業務\n"
        report += "1. \n"
        
        report += "\n■ 課題・懸念事項\n"
        report += "特になし\n"
        
        return report

    def _format_tasks_text(self, tasks, start_index=1):
        """タスクリストをテキストにフォーマット"""
        today = datetime.datetime.now().strftime('%Y/%m/%d')
        tasks_text = ""
        
        for i, task in enumerate(tasks, start_index):
            task_key = task['issueKey']
            
            start_date = self._format_date(task.get('startDate', ''))
            due_date = self._format_date(task.get('dueDate', ''))
            planned_dates = f"{start_date}-{due_date}" if (start_date or due_date) else "未設定"
            
            details = self.task_details.get(task_key, {})
            progress = details.get('progress', '')
            comment = details.get('comment', '')
            
            tasks_text += f"{i}．{task['summary']}\n"
            tasks_text += f"　　　　予定　　：{planned_dates}\n"
            tasks_text += f"　　　　実績　　：{start_date}-{today}\n"
            tasks_text += f"　　　　進捗状況：{progress}\n"
            tasks_text += f"　　　　コメント：{comment}\n" if comment else f"　　　　コメント：\n"
            tasks_text += "\n"
        
        return tasks_text

    def _format_date(self, date_str):
        if not date_str:
            return ''
        
        return datetime.datetime.strptime(date_str, '%Y-%m-%dT%H:%M:%SZ').strftime('%Y/%m/%d')
        
    def copy_to_clipboard(self):
        """レポートをクリップボードにコピー"""
        clipboard = QApplication.clipboard()
        clipboard.setText(self.report_text.toPlainText())
        self.statusBar.showMessage('クリップボードにコピーしました', 3000)
    
    def closeEvent(self, event):
        """アプリケーション終了時の処理"""
        # 通知プログラムが実行中の場合、停止する
        if self.notifier_process and self.notifier_process.poll() is None:
            self.stop_notifier()
        event.accept()


def main():
    app = QApplication(sys.argv)
    window = BacklogDailyReportApp()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()