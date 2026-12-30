function fuel(index, freight, km, green) {
  if (index <= 95) return 0;
  let rise = index - 95;
  let band = Math.min(rise, 20) * 14;
  if (rise > 20) band += Math.min(40, rise - 20) * 9;
  if (rise > 60) band += (rise - 60) * 5;
  band = Math.min(band, 1450);
  let charge = Math.floor((freight * band + 9999) / 10000);
  if (km >= 250) charge += 22;
  if (km >= 750) charge += 81;
  if (green === 1) {
    let reduction = Math.min(410, Math.floor(charge * 3 / 5));
    charge -= reduction;
  }
  return charge;
}
