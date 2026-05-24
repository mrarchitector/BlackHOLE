import time
import subprocess
import logging
import os
from db import get_db_cursor

logger = logging.getLogger("Starting NSD config generating...")

NSD_ZONE_FILE = os.getenv('NSD_ZONE_FILE', '/opt/hole/nsd/rpz.db')
REDIRECT_HOST = os.getenv('REDIRECT_HOST', 'blackhole.your-domain.com')
ADMIN_CONTACT = os.getenv('ADMIN_CONTACT', 'admin.your-domain.com')

def run():
    domains = set()
    with get_db_cursor() as cur:
        cur.execute("SELECT value FROM blocklist WHERE type='DOMAIN' AND policy='BLOCK' AND is_active=1")
        for row in cur.fetchall():
            domains.add(row['value'])
            
    serial = int(time.time())
    admin_dns = ADMIN_CONTACT.replace('@', '.')
    
    try:
        with open(NSD_ZONE_FILE, "w") as f:
            f.write(f"$TTL 300\n")
            f.write(f"@ SOA {REDIRECT_HOST}. {admin_dns}. ({serial} 300 600 86400 300)\n")
            f.write(f"  NS localhost.\n\n")
            for d in domains:
                f.write(f"{d} CNAME .\n")
                f.write(f"*.{d} CNAME .\n")
               
        subprocess.run(["/usr/sbin/nsd-control", "reload"], check=True)
        subprocess.run(["/usr/sbin/nsd-control", "notify"], check=False)
        logger.info(f"NSD reloaded with {len(domains)} domains. Serial: {serial}")
    except Exception as e:
        logger.error(f"NSD gen error: {e}")

if __name__ == "__main__":
    run()