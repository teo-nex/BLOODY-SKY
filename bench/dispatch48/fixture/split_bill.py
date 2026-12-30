def split_bill(amount: int, headcount: int, slot: int) -> int:
    base = amount // headcount
    tail = amount % headcount
    bonus = 1 if slot < tail else 0
    return 0 if slot >= headcount else base + bonus
