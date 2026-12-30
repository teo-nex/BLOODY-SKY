function delay_credit(freight, hours, rush, zone) {
  let grace = rush === 1 ? 1 : 7;
  if (zone === 2 && rush === 0) grace += 5;
  let excess = hours - grace;
  if (excess <= 0) return 0;
  let rate = 8;
  if (excess >= 4) rate = 15;
  if (excess >= 12) rate = 28;
  if (excess >= 24) rate = 45;
  if (excess >= 48) rate = 65;
  if (rush === 1) rate += 12;
  let credit = Math.floor((freight * rate + 50) / 100);
  let floor = rush === 1 ? 180 : 75;
  let cap = zone === 2 ? 4500 : 8000;
  return Math.min(freight, Math.min(cap, Math.max(floor, credit)));
}
