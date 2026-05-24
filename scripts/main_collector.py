import ipaddress
import logging
from db import get_db_cursor
import asn_extender
import get_uablocklist
import get_misp_blocklist

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("MainCollector")

def process_domain(domain_raw):
    domain = domain_raw.lower().strip()
    if domain.startswith("http://"): domain = domain[7:]
    elif domain.startswith("https://"): domain = domain[8:]
    domain = domain.split('/')[0] 
    if domain.startswith("www."): domain = domain[4:]
    try: domain = domain.encode('idna').decode('ascii')
    except: pass 

    if domain.endswith('.ru') or domain == 'ru': return 'ru', 'BLOCK'
    if domain.endswith('.su') or domain == 'su': return 'su', 'BLOCK'
    if domain.endswith('.xn--p1ai') or domain == 'xn--p1ai': return 'xn--p1ai', 'BLOCK'
    if domain.endswith('.ua'): return domain, 'REVIEW'
    return domain, 'BLOCK'

def run():
    white_subnets = asn_extender.get_white_networks()
    
    # Собираем данные в словарь, где ключ — это правильный creator для БД
    sources = {
        'UABLOCKLIST': get_uablocklist.fetch(),
        'MISP': get_misp_blocklist.fetch()
    }

    db_domains = {}
    db_ips = {}

    for creator_name, data in sources.items():
        # Обрабатываем домены с привязкой к источнику
        for d in data.get('domains', []):
            clean_dom, policy = process_domain(d)
            # Если домена еще нет в словаре ИЛИ новый статус важнее (BLOCK вместо REVIEW)
            if clean_dom not in db_domains or (db_domains[clean_dom]['policy'] == 'REVIEW' and policy == 'BLOCK'):
                db_domains[clean_dom] = {'creator': creator_name, 'policy': policy}

        # Обрабатываем IP с привязкой к источнику
        for ip_str in data.get('ips', []):
            try:
                ip_obj = ipaddress.ip_address(ip_str)
                policy, comment = 'BLOCK', None
                
                # Проверка на белые списки
                for w_net, w_desc in white_subnets:
                    if ip_obj in w_net:
                        policy, comment = 'WHITE', f"Белая сеть: {w_net} ({w_desc})"
                        break
                        
                db_ips[ip_str] = {'creator': creator_name, 'policy': policy, 'comment': comment}
            except ValueError: 
                pass

    # Записываем всё в базу
    with get_db_cursor(commit=True) as cur:
        
        # Пишем домены
        for dom, info in db_domains.items():
            cur.execute("""
                INSERT INTO blocklist (type, value, creator, policy, created_at) 
                VALUES ('DOMAIN', %s, %s, %s, NOW())
                ON DUPLICATE KEY UPDATE 
                creator = IF(policy IN ('WHITE', 'REVIEW'), creator, VALUES(creator)),
                policy  = IF(policy IN ('WHITE', 'REVIEW'), policy, VALUES(policy))
            """, (dom, info['creator'], info['policy']))

        # Пишем IP с комментариями
        for ip, info in db_ips.items():
            cur.execute("""
                INSERT INTO blocklist (type, value, creator, policy, comment, created_at) 
                VALUES ('IP', %s, %s, %s, %s, NOW())
                ON DUPLICATE KEY UPDATE 
                creator = IF(policy IN ('WHITE', 'REVIEW'), creator, VALUES(creator)),
                policy  = IF(policy IN ('WHITE', 'REVIEW'), policy, VALUES(policy)),
                comment = IF(policy IN ('WHITE', 'REVIEW'), comment, VALUES(comment))
            """, (ip, info['creator'], info['policy'], info['comment']))
            

if __name__ == "__main__":
    run()