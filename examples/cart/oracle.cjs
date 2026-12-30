"use strict";

const { readFileSync } = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

function loadFunction(file, exportName) {
  const source = readFileSync(path.join(__dirname, file), "utf8");
  const context = vm.createContext({});
  vm.runInContext(source, context, { filename: file });
  const fn = context[exportName];
  if (typeof fn !== "function") {
    throw new Error(`missing ${exportName} in ${file}`);
  }
  return fn;
}

const discountFn = loadFunction("discount.js", "discount");
const shippingFn = loadFunction("shipping.js", "shipping");

function checkoutFn(price, units, member) {
  const subtotal = price * units;
  const net = subtotal - discountFn(subtotal, member);
  return net + shippingFn(net, units);
}

function makeTable(cases, fn) {
  const seen = new Set();
  const table = [];
  for (const args of cases) {
    const key = args.join(",");
    if (seen.has(key)) continue;
    seen.add(key);
    const expected = fn(...args);
    if (!Number.isInteger(expected)) {
      throw new TypeError(`non-integer result for ${key}`);
    }
    table.push([args, expected]);
  }
  if (table.length < 30 || table.length > 120) {
    throw new RangeError(`unexpected case count ${table.length}`);
  }
  return table;
}

const discountCases = [];
for (const subtotal of [
  0, 1, 99, 100, 1234, 4998, 4999, 5000, 5001, 7499, 9999, 10000,
  14998, 14999, 15000, 15001, 19999, 20000, 24999, 25000, 50001,
  99999, 149999, 150000, 199999, 200000,
]) {
  for (const member of [0, 1]) {
    discountCases.push([subtotal, member]);
  }
}

const shippingCases = [];
for (const net of [0, 1, 500, 9999, 10000, 10001, 15000, 200000]) {
  for (let units = 0; units <= 10; units += 1) {
    shippingCases.push([net, units]);
  }
}

const checkoutCases = [
  [999, 0, 0],
  [999, 0, 1],
  [0, 1, 0],
  [0, 1, 1],
  [0, 10, 0],
  [0, 10, 1],
  [1, 0, 0],
  [1, 0, 1],
  [1, 10, 0],
  [1, 10, 1],
  [20000, 0, 0],
  [20000, 0, 1],
  [20000, 1, 0],
  [20000, 1, 1],
  [20000, 9, 1],
  [20000, 10, 0],
  [20000, 10, 1],
  [4999, 1, 0],
  [4999, 1, 1],
  [5000, 1, 0],
  [5000, 1, 1],
  [14999, 1, 0],
  [14999, 1, 1],
  [15000, 1, 0],
  [15000, 1, 1],
  [2500, 2, 1],
  [4999, 2, 0],
  [5000, 2, 1],
  [7499, 2, 1],
  [7500, 2, 0],
  [9999, 1, 0],
  [10000, 1, 0],
  [10308, 1, 0],
  [10309, 1, 0],
  [10310, 1, 0],
  [10868, 1, 1],
  [10869, 1, 1],
  [10870, 1, 1],
];
for (let units = 0; units <= 10; units += 1) {
  for (const member of [0, 1]) {
    checkoutCases.push([1234, units, member]);
  }
}

const oracle = {
  discount: makeTable(discountCases, discountFn),
  shipping: makeTable(shippingCases, shippingFn),
  checkout: makeTable(checkoutCases, checkoutFn),
};

module.exports = oracle;

if (require.main === module) {
  console.log(JSON.stringify(oracle));
}