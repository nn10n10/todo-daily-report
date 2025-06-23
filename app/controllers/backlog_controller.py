from PyQt5.QtCore import QObject

class BacklogController(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
