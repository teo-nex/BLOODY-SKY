def labor(minutes: int, headcount: int, rush: int) -> int:
    blocks = (minutes + 14) // 15
    rate = 72 if rush == 1 else 51
    return blocks * rate * headcount
