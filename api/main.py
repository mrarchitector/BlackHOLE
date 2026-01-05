import os
import uuid
import string
import random
import mysql.connector
from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, IPvAnyAddress, constr
from typing import List
from captcha.image import ImageCaptcha
from dotenv import load_dotenv

from fun import get_current_username

# Подгружаем .env (тот же, что и для скриптов)
load_dotenv("/opt/hole/.env")

app = FastAPI(title="Blackhole Partner Request")

# Хранилище капч в памяти {uuid: "code"}
# Для продакшена лучше Redis, но для нагрузки 10 запросов в день - словарь ок.
captcha_store = {}


# Модель валидации данных (Pydantic)
# --- Модели ---
class JoinRequest(BaseModel):
    provider_name: constr(min_length=2, max_length=100)
    admin_name: constr(min_length=2, max_length=100)
    contacts: constr(min_length=5, max_length=100)
    asn: constr(pattern=r'^AS\d+$')
    router_ip: IPvAnyAddress
    dns_ips: List[IPvAnyAddress]
    captcha_id: str
    captcha_code: str

def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        user=os.getenv('DB_USER', 'root'),
        password=os.getenv('DB_PASSWORD', ''),
        database=os.getenv('DB_NAME', 'blackhole')
    )

# --- CAPTCHA Endpoints ---

@app.get("/api/captcha")
async def get_captcha():
    """Генерирует картинку и ID"""
    image = ImageCaptcha(width=280, height=90)
    # Генерируем 4 цифры/буквы
    code = ''.join(random.choices(string.digits, k=4))
    captcha_id = str(uuid.uuid4())
    
    # Сохраняем в память
    captcha_store[captcha_id] = code
    
    # Генерируем байты картинки
    data = image.generate(code)
    return StreamingResponse(data, media_type="image/png", headers={"X-Captcha-ID": captcha_id})

# --- Main Logic ---

@app.post("/api/join")
async def submit_request(req: JoinRequest):
    # 1. Проверяем капчу
    stored_code = captcha_store.pop(req.captcha_id, None) # Удаляем сразу после проверки (одноразовая)
    if not stored_code or stored_code != req.captcha_code:
        raise HTTPException(status_code=400, detail="Неверная капча")

    # 2. Генерируем UUID заявки
    request_uuid = str(uuid.uuid4())
    
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        dns_ips_str = ",".join([str(ip) for ip in req.dns_ips])
        
        query = """
        INSERT INTO partner_requests 
        (request_uuid, provider_name, admin_name, contacts, asn, router_ip, dns_ips) 
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(query, (
            request_uuid,
            req.provider_name, 
            req.admin_name, 
            req.contacts, 
            req.asn, 
            str(req.router_ip), 
            dns_ips_str
        ))
        conn.commit()
        return {
            "message": "Заявка принята!", 
            "uuid": request_uuid,
            "status_link": f"/status.html?id={request_uuid}"
        }
        
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@app.get("/api/status/{req_uuid}")
async def check_status(req_uuid: str):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # Ищем в заявках
        cursor.execute("SELECT status, provider_name, created_at FROM partner_requests WHERE request_uuid = %s", (req_uuid,))
        row = cursor.fetchone()
        
        if not row:
            raise HTTPException(status_code=404, detail="Заявка не найдена")
            
        return {
            "provider": row['provider_name'],
            "status": row['status'], # PENDING, APPROVED, REJECTED
            "created_at": row['created_at']
        }
    finally:
        cursor.close()
        conn.close()


# --- Admin Endpoints ---

@app.get("/api/admin/requests")
def get_all_requests(username: str = Depends(get_current_username)):
    """Получить все заявки"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM partner_requests ORDER BY created_at DESC")
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

@app.post("/api/admin/approve/{req_id}")
def approve_request(req_id: int, username: str = Depends(get_current_username)):
    """Одобрить заявку: копируем в таблицу partners и меняем статус"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # 1. Получаем данные заявки
        cursor.execute("SELECT * FROM partner_requests WHERE id = %s", (req_id,))
        req = cursor.fetchone()
        if not req:
            raise HTTPException(status_code=404, detail="Request not found")

        # 2. Добавляем в таблицу partners (если еще нет)
        # Чистим ASN от букв 'AS' для таблицы partners (там INT)
        asn_int = int(req['asn'].upper().replace('AS', ''))
        
        insert_sql = """
        INSERT INTO partners (asn, router_ip, description, dns_acl, is_active)
        VALUES (%s, %s, %s, %s, 1)
        ON DUPLICATE KEY UPDATE 
            router_ip = VALUES(router_ip), 
            dns_acl = VALUES(dns_acl),
            is_active = 1
        """
        cursor.execute(insert_sql, (
            asn_int, 
            req['router_ip'], 
            f"{req['provider_name']} ({req['admin_name']})", 
            req['dns_ips']
        ))

        # 3. Обновляем статус заявки
        cursor.execute("UPDATE partner_requests SET status='APPROVED' WHERE id=%s", (req_id,))
        conn.commit()
        return {"message": "Partner Approved & Added"}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

@app.delete("/api/admin/reject/{req_id}")
def reject_request(req_id: int, username: str = Depends(get_current_username)):
    """Отклонить заявку"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE partner_requests SET status='REJECTED' WHERE id=%s", (req_id,))
        conn.commit()
        return {"message": "Rejected"}
    finally:
        cursor.close()
        conn.close()

@app.delete("/api/admin/delete/{req_id}")
def delete_request(req_id: int, username: str = Depends(get_current_username)):
    """Удалить заявку совсем"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM partner_requests WHERE id=%s", (req_id,))
        conn.commit()
        return {"message": "Deleted"}
    finally:
        cursor.close()
        conn.close()

# Запуск: uvicorn main:app --host 127.0.0.1 --port 8000