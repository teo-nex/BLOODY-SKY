def invoiced(amount: int, tariff: int, tier: int, orders: int, rush: int) -> int:
    base = member_net(amount, tier, orders, rush)
    tax = tax_due(base, tariff)
    return base + tax
