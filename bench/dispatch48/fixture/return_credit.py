def return_credit(amount: int, pieces: int, returned: int) -> int:
    qty = pieces if returned > pieces else returned
    share_due = amount * qty // pieces
    fee = 75 if qty > 0 else 0
    return 0 if share_due < fee else share_due - fee
