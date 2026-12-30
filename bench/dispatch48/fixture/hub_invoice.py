def hub_invoice(pieces: int, kg: int, fragile: int, hour: int, days: int, tier: int, cold: int, orders: int) -> int:
    full = hub_quote(pieces, kg, fragile, hour, days, tier, cold)
    return invoiced(full, 1200, tier, orders, 0)
