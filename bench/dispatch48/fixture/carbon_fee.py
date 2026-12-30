def carbon_fee(carbon: int, price: int) -> int:
    blocks = (carbon + 999) // 1000
    return (blocks * price + 99) // 100
