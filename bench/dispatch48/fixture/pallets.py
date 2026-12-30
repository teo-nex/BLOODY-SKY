def pallets(kg: int, pieces: int) -> int:
    by_weight = (kg + 119) // 120
    by_count = (pieces + 17) // 18
    return by_weight if by_weight > by_count else by_count
