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
    uabl = get_uablocklist.fetch()
    misp = get_misp_blocklist.fetch()
    
    raw_domains = set(uabl.get('domains', []) + misp.get('domains', []))
    raw_ips = set(uabl.get('ips', []) + misp.get('ips', []))

    db_domains, db_ips = [], []

    for d in raw_domains:
        db_domains.append(process_domain(d))

    for ip_str in raw_ips:
        try:
            ip_obj = ipaddress.ip_address(ip_str)
            policy, comment = 'BLOCK', None
            for w_net, w_desc in white_subnets:
                if ip_obj in w_net:
                    policy, comment = 'WHITE', f"Белая сеть: {w_net} ({w_desc})"
                    break
            db_ips.append((ip_str, policy, comment))
        except ValueError: pass

    with get_db_cursor(commit=True) as cur:
        for dom, policy in db_domains:
            cur.execute("""
                INSERT INTO blocklist (type, value, creator, policy, created_at) 
                VALUES ('DOMAIN', %s, 'COLLECTOR', %s, NOW())
                ON DUPLICATE KEY UPDATE 
                policy = IF(policy='REVIEW' AND VALUES(policy)='BLOCK', 'BLOCK', policy)
            """, (dom, policy))

        for ip, policy, comment in db_ips:
            cur.execute("""
                INSERT INTO blocklist (type, value, creator, policy, comment, created_at) 
                VALUES ('IP', %s, 'COLLECTOR', %s, %s, NOW())
                ON DUPLICATE KEY UPDATE policy = VALUES(policy), comment = VALUES(comment)
            """, (ip, policy, comment))

if __name__ == "__main__":
    run()