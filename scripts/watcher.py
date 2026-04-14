import os
import subprocess
import logging
from db import get_db_cursor

STATE_FILE = "/tmp/hole_last_update.txt"
logging.basicConfig(level=logging.INFO)

def run():
    current_time = 0.0
    with get_db_cursor() as cur:
        cur.execute("SELECT MAX(GREATEST(created_at, COALESCE(updated_at, created_at))) as last_change FROM blocklist")
        row = cur.fetchone()
        if row and row['last_change']: current_time = row['last_change'].timestamp()

    last_time = 0.0
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, 'r') as f:
            try: last_time = float(f.read().strip())
            except ValueError: pass

    if current_time > last_time:
        logging.info("Изменения в БД. Генерим конфиги...")
        subprocess.run(["/opt/hole/venv/bin/python3", "/opt/hole/scripts/gen_bird.py"])
        subprocess.run(["/opt/hole/venv/bin/python3", "/opt/hole/scripts/gen_nsd.py"])
        with open(STATE_FILE, 'w') as f: f.write(str(current_time))

if __name__ == "__main__":
    run()