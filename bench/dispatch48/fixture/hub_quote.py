def hub_quote(pieces: int, kg: int, fragile: int, hour: int, days: int, tier: int, cold: int) -> int:
    processing = handling(pieces, kg, fragile, hour)
    rent = cold_chain(days, pieces, tier, cold, kg)
    return processing + rent
