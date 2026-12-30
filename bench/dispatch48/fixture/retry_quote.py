def retry_quote(attempts: int, km: int, remote: int, locker: int) -> int:
    area = zone_for(km, remote)
    fee = redelivery(attempts, km, area, locker)
    notice = 0 if attempts == 1 else 19
    return fee + notice
