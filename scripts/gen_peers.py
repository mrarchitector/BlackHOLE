import os
import subprocess
import logging
from db import get_db_cursor
from dotenv import load_dotenv

load_dotenv("/opt/hole/.env")

logger = logging.getLogger("Gen_Peers")
logging.basicConfig(level=logging.INFO)

BIRD_PEERS_FILE = os.getenv("BIRD_PEERS_FILE", "/opt/hole/bird/peers.conf")
NSD_ACL_FILE = os.getenv("BIRD_PEERS_FILE", "/opt/hole/nsd/acl_peers.conf")
MY_ASN = os.getenv("MY_ASN", 65534)

def generate_bird_config(partners):
    """Генерирует BGP сессии"""
    template = """
protocol bgp peer_{asn}_{id} {{
    local as {my_as};
    neighbor {peer_ip} as {peer_asn};
    ipv4 {{
        import none;             # Не принимаем маршруты от пиров
        export where proto = "blacklist_v4"; # Отдаем только блеклист
        next hop self;
    }};
}}
"""
    with open(BIRD_PEERS_FILE, "w") as f:
        f.write(f"# Auto-generated BGP Peers\n")
        
        for p in partners:
            f.write(template.format(
                id=p['id'],
                asn=p['asn'],
                my_as=MY_ASN,
                peer_ip=p['router_ip'],
                peer_asn=p['asn']
            ))
            
    # Reload Bird
    try:
        subprocess.run(["birdc", "configure"], check=True)
        logger.info("Bird peers reloaded.")
    except Exception as e:
        logger.error(f"Bird reload failed: {e}")

def generate_nsd_acl(partners):
    """Генерирует ACL для AXFR"""
    with open(NSD_ACL_FILE, "w") as f:
        f.write("# Auto-generated NSD ACLs\n")
        
        for p in partners:
            if p['dns_acl']:
                ips = p['dns_acl'].split(',')
                f.write(f"\n\t# Partner AS{p['asn']}\n")
                for ip in ips:
                    ip = ip.strip()
                    if ip:
                        f.write(f"\tprovide-xfr: {ip} NOKEY\n")
                        # Опционально notify, если у них есть IP
                        f.write(f"\tnotify: {ip} NOKEY\n")

    # Reload NSD
    try:
        subprocess.run(["nsd-control", "repat"], check=True) # repat перечитывает паттерны/инклуды
        # Или reload, если repat не подхватит include
        subprocess.run(["nsd-control", "reload"], check=True)
        logger.info("NSD ACLs reloaded.")
    except Exception as e:
        logger.error(f"NSD reload failed: {e}")

def run():
    with get_db_cursor() as cur:
        # Берем только активных партнеров из таблицы approved partners
        cur.execute("SELECT * FROM partners WHERE is_active=1")
        partners = cur.fetchall()
        
        if not partners:
            logger.info("No active partners found.")
            # Можно создать пустые файлы, чтобы инклюды не падали
            open(BIRD_PEERS_FILE, 'w').close()
            open(NSD_ACL_FILE, 'w').close()
            return

        generate_bird_config(partners)
        generate_nsd_acl(partners)

if __name__ == "__main__":
    run()