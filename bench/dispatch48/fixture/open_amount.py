def open_amount(amount: int, deposit: int, refund: int) -> int:
    net = amount - refund
    due = net - deposit
    return 0 if due < 0 else due
