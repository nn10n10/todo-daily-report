# database_manager.py
import sqlite3
from models.task_model import Task
from datetime import datetime

DATABASE_NAME = 'tasks.db'

def get_db_connection():
    """データベース接続を確立する"""
    conn = sqlite3.connect(DATABASE_NAME)
    # 返されるデータ行が列名でアクセスできるようにする
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """データベースを初期化し、tasks テーブルとcomments テーブルを作成する（存在しない場合）"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            due_date TEXT,
            start_date TEXT,
            repeat TEXT,
            description TEXT,
            status TEXT DEFAULT '未着手',
            project TEXT,
            estimated_time REAL DEFAULT 0.0,
            actual_time REAL DEFAULT 0.0,
            actual_start_date TEXT,
            actual_end_date TEXT,
            creation_date TEXT,            source TEXT DEFAULT 'local',
            issue_key TEXT,
            backlog_project_id INTEGER,
            source_url TEXT,
            reminder_enabled INTEGER DEFAULT 1,
            reminder_days INTEGER DEFAULT 0
            -- comments は別のテーブルで管理
        )
    ''')
    
    # リマインダー列が存在しない場合は追加
    try:
        # まずcolumn_infoテーブルをクエリして列の存在を確認
        cursor.execute("PRAGMA table_info(tasks)")
        columns = [column[1] for column in cursor.fetchall()]
        
        # reminder_enabled 列が存在しない場合は追加
        if 'reminder_enabled' not in columns:
            cursor.execute("ALTER TABLE tasks ADD COLUMN reminder_enabled INTEGER DEFAULT 1")            
            print("tasks テーブルに reminder_enabled 列を追加しました")
              # reminder_days 列が存在しない場合は追加
        if 'reminder_days' not in columns:
            cursor.execute("ALTER TABLE tasks ADD COLUMN reminder_days INTEGER DEFAULT 0")
            print("tasks テーブルに reminder_days 列を追加しました")
            
        conn.commit()
    except sqlite3.Error as e:
        print(f"テーブル構造の更新中にエラーが発生しました: {e}")
        conn.rollback()
          # reminder_settings テーブルの作成
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reminder_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            enabled INTEGER DEFAULT 1,
            default_timing INTEGER DEFAULT 0
        )
    ''')
      # reminder_settings テーブルが空であれば初期データを挿入
    cursor.execute("SELECT COUNT(*) FROM reminder_settings")
    count = cursor.fetchone()
    if count and count[0] == 0:
        cursor.execute('''
            INSERT INTO reminder_settings (enabled, default_timing)
            VALUES (1, 0)
        ''')
        print("reminder_settings テーブルに初期データを挿入しました")
        
    conn.commit()
      # コメントテーブルの作成
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            text TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            FOREIGN KEY (task_id) REFERENCES tasks (id) ON DELETE CASCADE
        )
    ''')    # リマインダー設定テーブルの作成
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reminder_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            enabled INTEGER DEFAULT 1,
            default_timing INTEGER DEFAULT 0
        )
    ''')
    
    # リマインダー設定が存在しない場合はデフォルト値を挿入
    cursor.execute('SELECT COUNT(*) FROM reminder_settings')
    count = cursor.fetchone()
    if count and count[0] == 0:
        cursor.execute('INSERT INTO reminder_settings (enabled, default_timing) VALUES (?, ?)', (1, 0))    
    conn.commit()
    conn.close()
    print(f"データベース '{DATABASE_NAME}' の初期化が完了しました。")

# --- 後で add_task, get_all_tasks, delete_task, update_task 関数を追加します ---

def _task_to_dict(task):
    """Task オブジェクトを辞書に変換し、データベース操作に使用する"""
# None の可能性がある日付を処理する
# 日付が文字列の場合はそのまま使用し、datetime オブジェクトの場合は文字列に変換する
    def format_date(date_value):
        if date_value is None:
            return None
        elif isinstance(date_value, str):
            return date_value
        else:  # datetime オブジェクトと仮定
            try:
                return date_value.strftime("%Y/%m/%d")
            except AttributeError:
                print(f"警告: 不正な日付フォーマット: {date_value}, {type(date_value)}")
                return str(date_value)  # 最終手段としてstr()を使用

    return {
        "title": task.title,
        "due_date": format_date(task.due_date),
        "start_date": format_date(task.start_date),
        "repeat": task.repeat,
        "description": task.description,
        "status": task.status,
        "project": task.project,
        "estimated_time": task.estimated_time,
        "actual_time": task.actual_time,        "actual_start_date": format_date(task.actual_start_date),
        "actual_end_date": format_date(task.actual_end_date),
        "creation_date": task.creation_date, # すでに文字列
        "source": getattr(task, 'source', 'local'),
        "issue_key": getattr(task, 'issue_key', None),
        "backlog_project_id": getattr(task, 'backlog_project_id', None),
        "source_url": getattr(task, 'source_url', None),
        "reminder_enabled": 1 if getattr(task, 'reminder_enabled', True) else 0,
        "reminder_days": getattr(task, 'reminder_days', None)
    }

def _dict_to_task(row):
    """データベース行（辞書または sqlite3.Row）を Task オブジェクトに変換する"""
    # None または空文字列の可能性がある日付を処理する
    def parse_date(date_str):
        if date_str:
            try:
                return datetime.strptime(date_str, "%Y/%m/%d")
            except ValueError:
                print(f"警告: 日付 '{date_str}' を解析できませんでした。None を使用します。")
                return None
        return None

    # sqlite3.Row オブジェクト（辞書のように使えるがget()メソッドはない）をサポート
    def safe_get(row, key, default=None):
        try:
            if isinstance(row, dict):
                return row.get(key, default)  # 辞書の場合
            else:
                # sqlite3.Row オブジェクトの場合（インデックスが存在するか確認）
                if key in row.keys():
                    return row[key]
                return default
        except (KeyError, IndexError):
            return default

    # 必須フィールドがない場合のデフォルト値を用意する
    due_date = parse_date(safe_get(row, 'due_date'))
    start_date = parse_date(safe_get(row, 'start_date'))
    actual_start_date = parse_date(safe_get(row, 'actual_start_date'))
    actual_end_date = parse_date(safe_get(row, 'actual_end_date'))
    # creation_date は Task の初期化時に自動生成されるため、ここではデータベースの値を直接使用しない
    # ただし、元の作成日を保持する必要がある場合は、Task クラスを変更するか、ここで渡すことができる

    task = Task(
        title=safe_get(row, 'title', ''),
        due_date=due_date,
        start_date=start_date,
        repeat=safe_get(row, 'repeat'),
        description=safe_get(row, 'description', ''),
        status=safe_get(row, 'status', '未着手'),
        project=safe_get(row, 'project'),
        estimated_time=safe_get(row, 'estimated_time', 0.0),
        actual_time=safe_get(row, 'actual_time', 0.0),
        actual_start_date=actual_start_date,
        actual_end_date=actual_end_date,        source=safe_get(row, 'source', 'local'),
        issue_key=safe_get(row, 'issue_key'),
        backlog_project_id=safe_get(row, 'backlog_project_id'),
        source_url=safe_get(row, 'source_url'),
        reminder_enabled=bool(safe_get(row, 'reminder_enabled', 1)),
        reminder_days=safe_get(row, 'reminder_days', 0)
    )
    # データベース ID を Task オブジェクトに保存し、後続の操作（削除など）を容易にする
    task.db_id = safe_get(row, 'id')
    # 元の作成日を保持する必要がある場合
    task.creation_date = safe_get(row, 'creation_date')
    
    # コメントは別途読み込む
    if task.db_id:
        task.comments = get_task_comments(task.db_id)
        
    return task

def add_task(task):
    """データベースに新しいタスクを追加する。issue_key が既に存在する場合は追加しない"""
    conn = get_db_connection()
    cursor = conn.cursor()

    # Backlog タスクが既に存在するかどうかを確認する (issue_key に基づく)
    if task.source == 'backlog' and task.issue_key:
        cursor.execute("SELECT id FROM tasks WHERE issue_key = ?", (task.issue_key,))
        existing_task = cursor.fetchone()
        if existing_task:
            print(f"タスク '{task.issue_key}' は既にデータベースに存在するため、追加をスキップします。")
            conn.close()
            return None # None を返すことは、追加されなかったことを示す

    task_data = _task_to_dict(task)
    columns = ', '.join(task_data.keys())
    placeholders = ':'+', :'.join(task_data.keys())
    sql = f'INSERT INTO tasks ({columns}) VALUES ({placeholders})'

    try:
        cursor.execute(sql, task_data)
        task_id = cursor.lastrowid # 新しく挿入された行の ID を取得する
        conn.commit()
        print(f"タスク '{task.title}' がデータベースに追加されました。ID: {task_id}")
        return task_id # 新しいタスクのデータベース ID を返す
    except sqlite3.Error as e:
        print(f"タスクの追加中にエラーが発生しました: {e}")
        conn.rollback()
        return None
    finally:
        conn.close()


def get_all_tasks():
    """データベースからすべてのタスクを取得する"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM tasks ORDER BY due_date, start_date, creation_date") # 日付でソート
        rows = cursor.fetchall()
        tasks = [_dict_to_task(row) for row in rows]
        print(f"データベースから {len(tasks)} 個のタスクを読み込みました。")
        return tasks
    except sqlite3.Error as e:
        print(f"タスクの取得中にエラーが発生しました: {e}")
        return []
    finally:
        conn.close()

def delete_task(task_id):
    """データベース ID に基づいてデータベースからタスクを削除する"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()
        if cursor.rowcount > 0:
            print(f"ID {task_id} のタスクがデータベースから削除されました。")
            return True
        else:
            print(f"警告: 削除する ID {task_id} のタスクが見つかりませんでした。")
            return False
    except sqlite3.Error as e:
        print(f"タスクの削除中にエラーが発生しました: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

# --- update_task 関数を追加できます ---
def update_task(task):
    """データベース内のタスクを更新する"""
    if not hasattr(task, 'db_id') or task.db_id is None:
        print("エラー: データベース ID のないタスクは更新できません。")
        return False

    conn = get_db_connection()
    cursor = conn.cursor()
    task_data = _task_to_dict(task)
    # 主キーを削除する（SET 句に含まれないため）
    # task_data.pop('id', None) # _task_to_dict には id が含まれない

    set_clause = ', '.join([f"{key} = :{key}" for key in task_data.keys()])
    sql = f'UPDATE tasks SET {set_clause} WHERE id = :db_id'
    task_data['db_id'] = task.db_id # WHERE 句で使用するために db_id を追加する

    try:
        cursor.execute(sql, task_data)
        conn.commit()
        if cursor.rowcount > 0:
            print(f"ID {task.db_id} のタスクが更新されました。")
            return True
        else:
            # ID が存在しないか、データが変更されていない可能性があります
            print(f"警告: 更新する ID {task.db_id} のタスクが見つからないか、データに変更がありません。")
            return False # False を返すことは、行が更新されなかったことを示す
    except sqlite3.Error as e:
        print(f"タスクの更新中にエラーが発生しました: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def rename_project(old_name, new_name):
    """プロジェクト名を変更する"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE tasks SET project = ? WHERE project = ?", (new_name, old_name))
        conn.commit()
        if cursor.rowcount > 0:
            print(f"プロジェクト '{old_name}' が '{new_name}' に変更されました。")
            return True
        else:
            print(f"警告: プロジェクト '{old_name}' はデータベースに存在しません。")
            return False
    except sqlite3.Error as e:
        print(f"プロジェクトの変更中にエラーが発生しました: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def delete_tasks_by_project(project_name):
    """プロジェクト名に基づいてタスクを削除する"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM tasks WHERE project = ?", (project_name,))
        conn.commit()
        if cursor.rowcount > 0:
            print(f"プロジェクト '{project_name}' に関連するタスクが削除されました。")
            return True
        else:
            print(f"警告: プロジェクト '{project_name}' に関連するタスクは見つかりませんでした。")
            return False
    except sqlite3.Error as e:
        print(f"タスクの削除中にエラーが発生しました: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

if __name__ == '__main__':
    # 初回実行時にデータベースを初期化する
    init_db()

# --- コメント関連の関数を追加 ---
def add_comment(task_id, text, timestamp=None):
    """タスクにコメントを追加する
    
    Returns:
        int or None: 追加されたコメントのID、または失敗時はNone
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # タイムスタンプがない場合は現在時刻を使用
    if timestamp is None:
        timestamp = datetime.now().strftime("%Y/%m/%d %H:%M")
    elif isinstance(timestamp, datetime):
        timestamp = timestamp.strftime("%Y/%m/%d %H:%M")
    
    try:
        cursor.execute(
            "INSERT INTO comments (task_id, text, timestamp) VALUES (?, ?, ?)",
            (task_id, text, timestamp)
        )
        conn.commit()
        # 追加されたコメントのIDを取得
        comment_id = cursor.lastrowid
        print(f"タスク ID {task_id} にコメントを追加しました。(コメントID: {comment_id})")
        return comment_id
    except sqlite3.Error as e:
        print(f"コメント追加中にエラーが発生しました: {e}")
        conn.rollback()
        return None
    finally:
        conn.close()

def get_task_comments(task_id):
    """タスクのすべてのコメントを取得する"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT id, text, timestamp FROM comments WHERE task_id = ? ORDER BY timestamp",
            (task_id,)
        )
        comments = []
        for row in cursor.fetchall():
            try:
                # timestampを日付型に変換（表示目的）
                timestamp = datetime.strptime(row['timestamp'], "%Y/%m/%d %H:%M")
            except ValueError:
                # 変換できない場合は文字列のままで
                timestamp = row['timestamp']
                
            comments.append({
                'id': row['id'],
                'text': row['text'],
                'timestamp': timestamp
            })
        return comments
    except sqlite3.Error as e:
        print(f"コメント取得中にエラーが発生しました: {e}")
        return []
    finally:
        conn.close()

def delete_comment(comment_id):
    """コメントをIDに基づいて削除する"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
        conn.commit()
        if cursor.rowcount > 0:
            print(f"コメント ID {comment_id} を削除しました。")
            return True
        else:
            print(f"警告: 削除するコメント ID {comment_id} が見つかりませんでした。")
            return False
    except sqlite3.Error as e:
        print(f"コメント削除中にエラーが発生しました: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def update_comment(comment_id, text):
    """コメントの内容を更新する"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE comments SET text = ? WHERE id = ?",
            (text, comment_id)
        )
        conn.commit()
        if cursor.rowcount > 0:
            print(f"コメント ID {comment_id} の内容を更新しました。")
            return True
        else:
            print(f"警告: 更新するコメント ID {comment_id} が見つかりませんでした。")
            return False
    except sqlite3.Error as e:
        print(f"コメント更新中にエラーが発生しました: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()