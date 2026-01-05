import requests
import ipaddress
import logging
import os
from db import get_db_cursor, upsert_item

logger = logging.getLogger("Collector")

# Кэши для быстрой проверки
blocked_networks = []
whitelist_networks = []

def load_existing_networks():
    global blocked_networks, whitelist_networks
    blocked_networks = []
    whitelist_networks = []
    
    with get_db_cursor() as cur:
        cur.execute("SELECT value, policy FROM blocklist WHERE type='IP' AND is_active=1")
        for row in cur.fetchall():
            try:
                net = ipaddress.ip_network(row['value'], strict=False)
                if row['policy'] == 'WHITE':
                    whitelist_networks.append(net)
                else:
                    blocked_networks.append(net)
            except ValueError:
                continue
    logger.info(f"Loaded {len(blocked_networks)} blocked and {len(whitelist_networks)} white networks.")

def is_redundant_or_whitelisted(ip_str):
    try:
        if '/' in ip_str:
            target = ipaddress.ip_network(ip_str, strict=False)
        else:
            target = ipaddress.ip_address(ip_str)
            
        # 1. Проверка Whitelist
        for net in whitelist_networks:
            if target == net or (isinstance(target, ipaddress.IPv4Address) and target in net):
                return True # В белом списке -> пропускаем
            if isinstance(target, ipaddress.IPv4Network) and target.subnet_of(net):
                return True

        # 2. Проверка дублей (уже в бане)
        for net in blocked_networks:
            if target == net or (isinstance(target, ipaddress.IPv4Address) and target in net):
                return True # Уже забанен -> пропускаем
            if isinstance(target, ipaddress.IPv4Network) and target.subnet_of(net):
                return True
                
        return False
    except ValueError:
        return True # Мусор пропускаем

def sync_uablacklist():
    logger.info("Starting UABlacklist sync...")
    api_key = os.getenv('UABLOCKLIST_TOKEN')
    if not api_key:
        logger.error("UABLOCKLIST_TOKEN not found in .env")
        return
    headers = {"Authorization": f"Bearer {api_key}"}
    
    current_page = 1
    last_page = 1
    
    while current_page <= last_page and current_page < 100:
        url = f"https://uablocklist.com/api/blocklist/all?register_page={current_page}"
        try:
            resp = requests.get(url, headers=headers, timeout=30)
            if resp.status_code == 200:
                data = resp.json()
                last_page = data.get('last_page', current_page)
                
                with get_db_cursor(commit=True) as cur:
                    for item in data.get('data', []):
                        # Домены
                        if item.get('domain'):
                            upsert_item(cur, 'DOMAIN', item['domain'], 'UABLOCKLIST', 'BLOCK')
                        
                        # IP
                        if item.get('ip'):
                            # Бывает "1.1.1.1, 2.2.2.2"
                            ips = [x.strip() for x in item['ip'].split(',')]
                            for ip in ips:
                                if ip and not is_redundant_or_whitelisted(ip):
                                    upsert_item(cur, 'IP', ip, 'UABLOCKLIST', 'BLOCK')
                current_page += 1
            else:
                logger.error(f"UABlacklist HTTP {resp.status_code}")
                break
        except Exception as e:
            logger.error(f"UABlacklist Error: {e}")
            break

def sync_misp():
    logger.info("Starting MISP sync...")
    
    misp_url = os.getenv('MISP_URL')
    misp_key = os.getenv('MISP_KEY')
    
    if not misp_url or not misp_key:
        logger.error("MISP settings not found in .env")
        return
    
    headers = {'Authorization': misp_key, 'Accept': 'application/json', 'Content-Type': 'application/json'}
    payload = {
        "returnFormat": "json",
        "type": ["ip-dst", "domain"], # Берем только IP назначения и домены
        "to_ids": 1,
        "enforceWarninglist": 1,
        "last": "3d", # Берем за последние 3 дня
        "limit": 5000
    }
    
    try:
        resp = requests.post(f"{misp_url}/attributes/restSearch", json=payload, headers=headers, timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            with get_db_cursor(commit=True) as cur:
                for attr in data.get('response', {}).get('Attribute', []):
                    val = attr['value']
                    atype = attr['type']
                    
                    if atype == 'ip-dst':
                        if not is_redundant_or_whitelisted(val):
                            upsert_item(cur, 'IP', val, 'MISP', 'BLOCK')
                    elif atype == 'domain':
                        upsert_item(cur, 'DOMAIN', val, 'MISP', 'BLOCK')
    except Exception as e:
        logger.error(f"MISP Error: {e}")

if __name__ == "__main__":
    load_existing_networks()
    sync_uablacklist()
    sync_misp()