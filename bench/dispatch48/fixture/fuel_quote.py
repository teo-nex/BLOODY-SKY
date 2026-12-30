def fuel_quote(km: int, kg: int, remote: int, rush: int, index: int, green: int) -> int:
    base = base_quote(km, kg, remote, rush)
    extra = fuel(index, base, km, green)
    return base + extra
