def settlement(km: int, kg: int, remote: int, rush: int, tier: int, orders: int, hours: int, attempts: int) -> int:
    billed = route_invoice(km, kg, remote, rush, 148, 0, tier, orders)
    credit = claim(km, kg, remote, rush, hours)
    retry = retry_quote(attempts, km, remote, 0)
    return billed + retry - credit
