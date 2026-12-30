def cold_chain(days: int, pieces: int, tier: int, cold: int, kg: int) -> int:
    rent = storage(days, pieces, tier, cold)
    containers = pallets(kg, pieces)
    coolant = containers * 175 if cold == 1 else 0
    return rent + coolant
