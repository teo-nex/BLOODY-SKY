def cashback(amount: int, deposit: int, refund: int) -> int:
    covered = deposit + refund
    extra = covered - amount
    return 0 if extra < 0 else extra
