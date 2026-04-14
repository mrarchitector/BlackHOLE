import os
import logging
import requests

logger = logging.getLogger("MISP_Fetcher")

def fetch():
    result = {'domains': [], 'ips': []}
    misp_url, misp_key = os.getenv('MISP_URL'), os.getenv('MISP_KEY')

    if not misp_url or not misp_key:
        return result

    logger.info("MISP: Запрашиваем данные...")
    headers = {'Authorization': misp_key, 'Accept': 'application/json', 'Content-Type': 'application/json'}
    payload = {"returnFormat": "json", "type": ["ip-dst", "domain"], "to_ids": 1, "enforceWarninglist": 1, "last": "3d", "limit": 5000}

    try:
        resp = requests.post(f"{misp_url}/attributes/restSearch", json=payload, headers=headers, timeout=30)
        resp.raise_for_status()
        for attr in resp.json().get('response', {}).get('Attribute', []):
            if attr['type'] == 'ip-dst': result['ips'].append(attr['value'])
            elif attr['type'] == 'domain': result['domains'].append(attr['value'])
    except Exception as e:
        logger.error(f"MISP Error: {e}")

    return result