def base_quote(km: int, kg: int, remote: int, rush: int) -> int:
    area = zone_for(km, remote)
    transport = linehaul(km, kg, area, rush)
    toll = 145 if remote == 1 else 0
    return transport + toll
