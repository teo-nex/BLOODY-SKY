def claim(km: int, kg: int, remote: int, rush: int, hours: int) -> int:
    area = zone_for(km, remote)
    cost = base_quote(km, kg, remote, rush)
    return delay_credit(cost, hours, rush, area)
