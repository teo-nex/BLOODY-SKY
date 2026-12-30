def green_saving(km: int, kg: int, remote: int, rush: int, index: int, price: int) -> int:
    diesel = eco_quote(km, kg, remote, rush, index, 0, price)
    clean = eco_quote(km, kg, remote, rush, index, 1, price)
    return diesel - clean
