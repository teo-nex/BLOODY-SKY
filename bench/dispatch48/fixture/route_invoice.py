def route_invoice(km: int, kg: int, remote: int, rush: int, index: int, green: int, tier: int, orders: int) -> int:
    quote = fuel_quote(km, kg, remote, rush, index, green)
    cost = invoiced(quote, 1850, tier, orders, rush)
    return cost
