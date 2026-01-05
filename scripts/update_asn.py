import requests
import ipaddress
import logging
from db import get_db_cursor

logger = logging.getLogger("Starting update ASNs from RIPE...")

def get_prefixes_by_asn(asn):
    asn_clean = asn.upper().replace('AS', '')
    url = f"https://stat.ripe.net/data/announced-prefixes/data.json?resource={asn_clean}"
    prefixes = []
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            for item in data['data']['prefixes']:
                prefixes.append(item['prefix'])
    except Exception as e:
        logger.error(f"Error resolving {asn}: {e}")
    return prefixes

def run():
    with get_db_cursor(commit=True) as cur:
        # Берем все активные ASN (и белые, и черные)
        cur.execute("SELECT value, policy FROM blocklist WHERE type='ASN' AND is_active=1")
        asns = cur.fetchall()
        
        logger.info(f"Found {len(asns)} ASNs to resolve.")

        for row in asns:
            asn = row['value']
            policy = row['policy']
            prefixes = get_prefixes_by_asn(asn)
            
            if not prefixes:
                continue

            logger.info(f"ASN {asn} ({policy}) resolved to {len(prefixes)} prefixes.")
            
            # Вставляем префиксы. Creator = ASN_EXPANDER
            insert_query = """
            INSERT INTO blocklist (type, value, creator, policy, is_active, created_at, updated_at)
            VALUES (%s, %s, 'ASN_EXPANDER', %s, 1, NOW(), NOW())
            ON DUPLICATE KEY UPDATE updated_at = NOW()
            """
            # Обрати внимание: мы НЕ перезаписываем policy при конфликте,
            # чтобы если префикс был добавлен вручную в другой список, он не "прыгал".
            # Но если нужно жесткое наследование от ASN — добавь `policy = VALUES(policy)`
            
            for prefix in prefixes:
                try:
                    # Валидация, что это действительно сеть/IP
                    ipaddress.ip_network(prefix, strict=False)
                    cur.execute(insert_query, ('IP', prefix, policy))
                except ValueError:
                    pass

if __name__ == "__main__":
    run()