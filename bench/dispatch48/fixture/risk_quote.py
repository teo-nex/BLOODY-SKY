def risk_quote(value: int, km: int, remote: int, fragile: int, tier: int) -> int:
    area = zone_for(km, remote)
    premium = cover(value, area, fragile, tier)
    stamp = 0 if premium == 0 else 31
    return premium + stamp
