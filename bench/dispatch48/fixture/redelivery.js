function redelivery(attempts, km, zone, locker) {
  if (attempts <= 1) return 0;
  let extras = attempts - 1;
  let rate = zone === 0 ? 120 : (zone === 1 ? 195 : 320);
  let distance = Math.min(km, 300);
  let travel = Math.floor((distance + 14) / 15) * 17;
  let first = rate + travel;
  let next = Math.floor((first * 3 + 1) / 2);
  let fee = first + Math.min(2, extras - 1) * next;
  if (extras > 3) {
    fee += 510;
    fee += (extras - 3) * 95;
  }
  if (locker === 1) fee = Math.floor((fee + 1) / 2);
  return Math.min(3100, fee);
}
