def dock_minutes(kg: int, pieces: int, fragile: int) -> int:
    loads = pallets(kg, pieces)
    scan = 3 if fragile == 1 else 1
    return 17 + loads * 9 + pieces * scan
