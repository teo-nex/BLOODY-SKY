const assert = require("node:assert/strict");
const cases = require("./oracle.cjs");
assert.deepEqual(Object.keys(cases).sort(), ["checkout", "discount", "shipping"]);
for (const [k,v] of Object.entries(cases)) {
  assert(v.length >= 30 && v.length <= 120);
  assert.equal(new Set(v.map(([args])=>JSON.stringify(args))).size,v.length);
  for (const [args,n] of v) {
    assert.equal(args.length,k==="checkout"?3:2);
    assert([n,...args].every(x=>Number.isSafeInteger(x)&&x>=0));
  }
}
for (const [k,args,n] of [["checkout",[5000,1,1],4950],["discount",[15000,0],1050],["shipping",[9999,7],750],["checkout",[999,0,0],0]]) {
  assert(cases[k].some(([xs,y])=>String(xs)===String(args)&&n===y));
}
