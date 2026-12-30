def cod_deposit(value: int, tier: int, remote: int) -> int:
    rate = 12 if tier == 2 else (20 if tier == 1 else 25)
    percent = rate + remote * 5
    required = (value * percent + 99) // 100
    return 150000 if required > 150000 else required
