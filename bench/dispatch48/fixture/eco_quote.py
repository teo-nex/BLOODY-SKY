def eco_quote(km: int, kg: int, remote: int, rush: int, index: int, green: int, price: int) -> int:
    cost = fuel_quote(km, kg, remote, rush, index, green)
    grams = emissions(km, kg, green)
    offset = carbon_fee(grams, price)
    return cost + offset
