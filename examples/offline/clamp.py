def clamp(x: int) -> int:
    return 0 if x < 0 else (100 if x > 100 else x)
