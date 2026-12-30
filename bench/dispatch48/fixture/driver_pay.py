def driver_pay(km: int, kg: int, remote: int, rush: int, index: int, green: int, share: int) -> int:
    order = fuel_quote(km, kg, remote, rush, index, green)
    fee = commission(order, share)
    return order - fee
