function cover(value, zone, fragile, tier) {
  let deductible = tier === 2 ? 15000 : 4000;
  let insured = Math.max(0, value - deductible);
  if (insured === 0) return 0;
  let rate = 38;
  if (zone === 2) rate += 19;
  if (fragile === 1) rate += 26;
  let lower = Math.min(insured, 75000);
  let upper = insured - lower;
  let numerator = lower * rate + upper * (rate + 22);
  let fee = Math.floor((numerator + 9999) / 10000);
  if (tier === 1) fee = Math.floor(fee * 95 / 100);
  if (tier === 2) fee = Math.floor(fee * 85 / 100);
  let minimum = fragile === 1 ? 125 : 60;
  return Math.min(9600, Math.max(minimum, fee));
}
