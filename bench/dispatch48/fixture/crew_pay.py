def crew_pay(km: int, kg: int, remote: int, rush: int, index: int, green: int, headcount: int, slot: int) -> int:
    pool = driver_pay(km, kg, remote, rush, index, green, 14)
    return split_bill(pool, headcount, slot)
