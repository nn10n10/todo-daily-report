from PyQt5.QtCore import QObject

class CommentController(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
