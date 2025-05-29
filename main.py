import sys
from PyQt5.QtWidgets import QApplication
from app.database.db import init_db
from app.controllers.main_controller import MainController
from app.views.main_window import MainWindow

def main():
    # 初始化数据库
    init_db()
    
    # 创建应用实例
    app = QApplication(sys.argv)
    
    # 创建控制器
    controller = MainController()
    
    # 创建主窗口并传入控制器
    main_window = MainWindow(controller)
    main_window.show()
    
    # 启动事件循环
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()