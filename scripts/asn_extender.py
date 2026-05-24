import logging
import requests
import ipaddress

logger = logging.getLogger("ASN_Extender")

WHITE_ASNS = {
    "AS15169": "Google",
    "AS32934": "Facebook",
    "AS13335": "Cloudflare"
}

headers = {'User-Agent': 'ASXXXXX-Blocklist-Bot/1.0 (admin@your-domain.com)'}

def get_white_networks():
    networks = []
    for asn, desc in WHITE_ASNS.items():
        url = f"https://stat.ripe.net/data/announced-prefixes/data.json?resource={asn}"
        try:
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            for p in response.json().get('data', {}).get('prefixes', []):
                try:
                    networks.append((ipaddress.ip_network(p.get('prefix'), strict=False), f"{asn} {desc}"))
                except ValueError: pass
        except Exception as e:
            logger.error(f"ASN Error {asn}: {e}")
    return networks