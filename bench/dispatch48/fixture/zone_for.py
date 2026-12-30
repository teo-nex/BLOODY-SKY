def zone_for(km: int, remote: int) -> int:
    band = 0 if km < 80 else (1 if km < 450 else 2)
    return 2 if remote == 1 else band
