def eta_minutes(km: int, remote: int, stops: int, kg: int, pieces: int, fragile: int) -> int:
    area = zone_for(km, remote)
    trip = road_minutes(km, area, stops)
    dock = dock_minutes(kg, pieces, fragile)
    return trip + dock
