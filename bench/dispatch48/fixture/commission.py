def commission(amount: int, share: int) -> int:
    gross = (amount * share + 50) // 100
    cap = 30000 if amount > 150000 else 15000
    return cap if gross > cap else gross
