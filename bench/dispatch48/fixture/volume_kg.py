def volume_kg(length: int, width: int, height: int) -> int:
    cube = length * width * height
    rounded = (cube + 4999) // 5000
    return 1 if rounded < 1 else rounded
