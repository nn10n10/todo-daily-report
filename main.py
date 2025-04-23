import sys
from PyQt5.QtWidgets import QApplication
from task_manager import TaskManager

if __name__ == '__main__':
    app = QApplication(sys.argv)
    # アプリケーションのスタイルを設定 (オプション)
    # app.setStyle('Fusion')
    window = TaskManager()
    window.show()
    sys.exit(app.exec_())