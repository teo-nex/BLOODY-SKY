def handling(pieces: int, kg: int, fragile: int, hour: int) -> int:
    sorted_cost = sorting(pieces, kg, fragile, hour)
    time_used = dock_minutes(kg, pieces, fragile)
    work = labor(time_used, 1, 0)
    return sorted_cost + work
