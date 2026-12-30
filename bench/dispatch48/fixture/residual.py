def residual(amount: int, pieces: int, returned: int, deposit: int) -> int:
    credit = return_credit(amount, pieces, returned)
    due = open_amount(amount, deposit, credit)
    over = cashback(amount, deposit, credit)
    return due - over
