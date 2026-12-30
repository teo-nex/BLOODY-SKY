def service_total(km: int, kg: int, remote: int, rush: int, index: int, green: int, hours: int) -> int:
    quoted = fuel_quote(km, kg, remote, rush, index, green)
    compensation = claim(km, kg, remote, rush, hours)
    net = quoted - compensation
    return 0 if net < 0 else net
