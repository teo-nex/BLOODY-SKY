function linehaul(km, kg, zone, rush) {
  // Distance is billed in started ten-km blocks beyond the depot radius.
  let base = zone === 0 ? 410 : (zone === 1 ? 545 : 890);
  let blocks = Math.floor((Math.max(0, km - 25) + 9) / 10);
  let first = Math.min(20, blocks);
  let rest = blocks - first;
  let road = first * 39 + rest * 23;
  let excess = Math.max(0, kg - 12);
  let weight = Math.min(38, excess) * 16;
  if (excess > 38) weight += (excess - 38) * 11;
  let raw = base + road + weight;
  if (rush === 1) {
    let extra = Math.floor((raw * 18 + 99) / 100);
    raw += Math.max(195, extra);
  }
  if (zone === 2 && km >= 600) raw += 415;
  return raw;
}
