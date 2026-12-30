def road_minutes(km: int, zone: int, stops: int) -> int:
    speed = 48 if zone == 0 else (71 if zone == 1 else 58)
    driving = (km * 60 + speed - 1) // speed
    breaks = driving // 270
    return driving + breaks * 45 + stops * 12
