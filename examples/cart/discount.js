// Synthetic cart, amounts in cents. Pick the best available tier.
function discount(subtotal, member) {
  let rate = member ? 5 : 0;
  if (subtotal >= 5000) rate += 3;
  if (subtotal >= 15000) rate += 4;
  return Math.floor(subtotal * rate / 100);
}
