import sys
import os
import logging
from PyQt5.QtWidgets import QApplication
from task_manager import TaskManager

# ログ設定
def setup_logging():
    """アプリケーションのログ設定"""
    log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs')
    os.makedirs(log_dir, exist_ok=True)
    
    log_file = os.path.join(log_dir, 'task_manager.log')
    
    # ログフォーマットの設定
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # ルートロガーの設定
    logging.basicConfig(
        level=logging.DEBUG,
        format=log_format,
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()  # コンソール出力も有効化
        ]
    )
    
    logging.info("ログシステムを初期化しました")
    return log_file

if __name__ == '__main__':
    # ログを設定
    log_file = setup_logging()
    logging.info("アプリケーション開始")
    
    app = QApplication(sys.argv)
    # アプリケーションのスタイルを設定 (オプション)
    # app.setStyle('Fusion')
    
    window = TaskManager()
    logging.info("メインウィンドウを作成しました")
    
    window.show()
    logging.info("メインウィンドウを表示しました")
    
    exit_code = app.exec_()
    logging.info(f"アプリケーション終了 (終了コード: {exit_code})")
    sys.exit(exit_code)