def billing_kg(length: int, width: int, height: int, kg: int) -> int:
    volume = volume_kg(length, width, height)
    heavier = volume if volume > kg else kg
    return 500 if heavier > 500 else heavier
