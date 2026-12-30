def size_quote(km: int, kg: int, remote: int, rush: int, length: int, width: int, height: int) -> int:
    billable = billing_kg(length, width, height, kg)
    base = base_quote(km, billable, remote, rush)
    extra = 215 if length > 100 else 0
    return base + extra
