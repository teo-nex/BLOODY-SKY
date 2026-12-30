def clamp_amount(amount: int) -> int:
    low = 0 if amount < 0 else amount
    return 300000 if low > 300000 else low
