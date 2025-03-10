import re
import os
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, 
                            QHBoxLayout, QPushButton, QCheckBox, QLabel, QMessageBox, QDialog, QDialogButtonBox, QTableWidget,
                            QTableWidgetItem, QHeaderView)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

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