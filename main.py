import sys
from PyQt5.QtWidgets import QApplication
from app.database.db import init_db
from app.controllers.main_controller import MainController
from app.views.main_window import MainWindow

def main():
    init_db()
    
    app = QApplication(sys.argv)
    
    controller = MainController()
    
    main_window = MainWindow(controller)
    main_window.show()
    
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()