def arrival_hour(hour: int, km: int, remote: int, stops: int, kg: int, pieces: int, fragile: int) -> int:
    elapsed = eta_minutes(km, remote, stops, kg, pieces, fragile)
    clock = hour * 60 + elapsed
    return (clock // 60) % 24
