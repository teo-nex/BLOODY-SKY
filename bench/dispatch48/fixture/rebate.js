function rebate(amount, tier, orders, rush) {
  if (amount < 500) return 0;
  let points = 0;
  if (orders >= 12) points += 150;
  if (orders >= 50) points += 225;
  if (orders >= 200) points += 175;
  if (tier === 1) points += 200;
  if (tier === 2) points += 450;
  if (rush === 1) points = Math.floor(points / 2);
  let eligible = Math.min(80000, amount);
  let deduction = Math.floor(eligible * points / 10000);
  if (orders >= 100 && rush === 0 && tier !== 0) {
    deduction += Math.min(300, Math.floor(amount / 50));
  }
  return Math.min(Math.floor(amount / 8), deduction);
}
