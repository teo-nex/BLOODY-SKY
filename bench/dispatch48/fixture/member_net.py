def member_net(amount: int, tier: int, orders: int, rush: int) -> int:
    saving = rebate(amount, tier, orders, rush)
    net = amount - saving
    return 0 if net < 0 else net
