function storage(days, pieces, tier, cold) {
  let grace = tier === 2 ? 5 : (tier === 1 ? 3 : 1);
  if (cold === 1) grace = Math.min(grace, 2);
  let billable = Math.max(0, days - grace);
  if (billable === 0) return 0;
  let low = Math.min(billable, 5);
  let high = Math.max(0, billable - 14);
  let mid = billable - low - high;
  let daily = low * 14 + mid * 25 + high * 41;
  let slots = Math.floor((pieces + 3) / 4);
  let raw = slots * daily;
  if (cold === 1) {
    raw += billable * 97;
    raw += Math.floor((raw + 2) / 3);
  }
  return Math.min(raw, 55000);
}
