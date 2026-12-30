def tax_due(amount: int, tariff: int) -> int:
    numerator = amount * tariff
    return (numerator + 5000) // 10000
