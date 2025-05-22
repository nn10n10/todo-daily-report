import sqlite3
from database.database_manager import get_db_connection

def get_reminder_settings():
    """グローバルリマインダー設定を取得する"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM reminder_settings LIMIT 1')
    result = cursor.fetchone()
    conn.close()
    
    if result:
        settings = {
            'enabled': bool(result['enabled']),
            'default_timing': result['default_timing']
        }
        return settings
    
    # 設定がない場合はデフォルト値を返す
    return {'enabled': True, 'default_timing': 60}

def update_reminder_settings(enabled, default_timing):
    """グローバルリマインダー設定を更新する"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE reminder_settings SET enabled = ?, default_timing = ? WHERE id = 1', 
                  (1 if enabled else 0, default_timing))
    conn.commit()
    conn.close()
    return True

def get_task_reminder_setting(task_id):
    """タスク固有のリマインダー設定を取得する"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT reminder_enabled, reminder_days FROM tasks WHERE id = ?', (task_id,))
    result = cursor.fetchone()
    conn.close()
    
    if result:
        enabled = bool(result['reminder_enabled']) if result['reminder_enabled'] is not None else True
        days = result['reminder_days']
        return {'enabled': enabled, 'days': days}
    
    return None

def update_task_reminder_setting(task_id, enabled, days=None):
    """タスク固有のリマインダー設定を更新する"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE tasks SET reminder_enabled = ?, reminder_days = ? WHERE id = ?', 
                  (1 if enabled else 0, days, task_id))
    conn.commit()
    conn.close()
    return True
