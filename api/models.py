from pydantic import BaseModel, IPvAnyAddress, constr
from typing import List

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