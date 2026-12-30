// Synthetic cart. Shipping is free above the threshold after discount.
function shipping(net, units) {
  if (units === 0 || net >= 10000) return 0;
  return 350 + Math.min(units - 1, 5) * 80;
}
