def emissions(km: int, kg: int, green: int) -> int:
    factor = 47 if green == 1 else 152
    load = (kg * 23 + 49) // 50
    return km * (factor + load)
