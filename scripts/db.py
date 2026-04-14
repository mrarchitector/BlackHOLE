import mysql.connector
from contextlib import contextmanager
import logging
import os
from dotenv import load_dotenv

# Явно указываем путь, чтобы cron точно нашел файл
load_dotenv("/opt/hole/.env")

# Настройка логирования
logging.basicConfig(
    filename=os.getenv('LOG_FILE', '/opt/hole/logs/hole_scripts.log'),
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', ''),
    'database': os.getenv('DB_NAME', 'blackhole'),
    'charset': 'utf8mb4',
    'collation': 'utf8mb4_general_ci'
}

@contextmanager
def get_db_cursor(commit=False):
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)
    try:
        yield cursor
        if commit:
            conn.commit()
    except Exception as e:
        logging.error(f"Database error: {e}")
        if commit:
            conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()

def upsert_item(cursor, type_, value, creator, policy='BLOCK', comment=""):
    """Вставка или обновление записи"""
    query = """
    INSERT INTO blocklist (type, value, creator, policy, comment, is_active, created_at, updated_at)
    VALUES (%s, %s, %s, %s, %s, 1, NOW(), NOW())
    ON DUPLICATE KEY UPDATE 
        updated_at = NOW(), 
        is_active = 1,
        policy = VALUES(policy) 
    """
    # Если запись уже есть (например, MANUAL), мы обновляем её updated_at, 
    # но POLICY меняем только если пришел явный апдейт. 
    # В данном коде мы форсируем policy из аргумента.
    
    cursor.execute(query, (type_, value, creator, policy, comment))