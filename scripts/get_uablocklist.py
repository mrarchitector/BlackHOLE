import os
import logging
import requests

logger = logging.getLogger("UABlocklistFetcher")

def fetch():
    result = {'domains': [], 'ips': []}
    token = os.getenv('UABL_TOKEN') 
    
    if not token:
        logger.error("Не задан UABL_TOKEN в окружении!")
        return result

    logger.info("UABlocklist: Скачиваем свежие данные из API...")
    url = "https://uablocklist.com/api/v2/blocklist/all"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    
    try:
        response = requests.get(url, headers=headers, timeout=30)
        if response.status_code in [401, 429]:
            logger.error(f"UABlocklist: Ошибка API {response.status_code}")
            return result
        response.raise_for_status()
        json_data = response.json()
    except Exception as e:
        logger.error(f"UABlocklist HTTP Error: {e}")
        return result

    for item in json_data.get('data', []):
        if item.get('status') == 'blocked':
            if item.get('domain'): result['domains'].append(item['domain'])
            if item.get('ip'):
                result['ips'].extend([ip.strip() for ip in item['ip'].split(',') if ip.strip()])
                
    return result