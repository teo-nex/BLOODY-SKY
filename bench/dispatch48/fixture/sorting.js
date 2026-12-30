function sorting(pieces, kg, fragile, hour) {
  let small = Math.min(4, pieces);
  let middle = Math.min(16, Math.max(0, pieces - 4));
  let bulk = Math.max(0, pieces - 20);
  let cost = small * 58 + middle * 37 + bulk * 19;
  if (kg > 32) cost += Math.floor((kg - 32 + 3) / 4) * 13;
  if (fragile === 1) {
    let pads = Math.floor((pieces + 2) / 3);
    cost += pads * 81;
    if (kg > 75) cost += 260;
  }
  if (hour < 6 || hour >= 22) {
    cost += Math.floor((cost + 4) / 5);
  } else if (hour >= 17 && hour < 20) {
    cost += 76;
  }
  return Math.max(125, cost);
}
