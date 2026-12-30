def checkout(price: int, units: int, member: int) -> int:
    gross = subtotal(price, units)
    saved = discount(gross, member)
    fee = shipping(gross - saved, units)
    return total(gross, saved, fee)
