import assert from "node:assert/strict";
import test from "node:test";
import { parseTrades, validate, summary, jobLines, crossCheck, exportText, type Purchase } from "../src/features/manufacturing/marketPurchases.ts";

const data = "2026.01.02 10:00 1 Demo Item 2.00 ISK -2.00 ISK\n2026.01.02 10:01 2 Demo Item 4 ISK -8 ISK";
const rows = parseTrades(data).map(validate) as Purchase[];

test("quantity-weighted costs, exact fill transfer and repeated buys", () => {
  assert.deepEqual(summary(rows), { total: "10.00", items: [
    { item: "Demo Item", count: 2, paid: "10.00", average: "3.333333", quantity: 3 }
  ] });
  const inputs = jobLines([...rows, rows[1]], [], false);
  assert.deepEqual(inputs.map(x => [x.quantity,x.price_paid]), [[1,2],[4,4]]);
  assert.match(exportText(rows), /3\.333333\t10\.00/);
  assert.equal(jobLines(rows, inputs, false).length, 4);
  assert.equal(jobLines(rows, inputs, true).length, 2);
  assert.throws(() => jobLines(rows, Array(250).fill(inputs[0]), false), /250/);
});

test("English copied rows, group separators, missing minus, and unreadable cells", () => {
  const trades = parseTrades("Date Quantity Type Unit Price Total\n2026.01.02 10:00\t1,200\tTest-42 Item\t17.50 ISK\t-21,000 ISK\tClient\tStation\n5 Foo 4 ISK 20 ISK\nbad\n1..5 Bar 3 ISK -5 ISK");
  assert.equal(trades.length, 4);
  assert.deepEqual(validate(trades[0]), { item: "Test-42 Item", quantity: 1200, price: "17.50", stamp: "2026.01.02 10:00" });
  assert.equal(trades[1].selected, false);
  assert.equal(trades[2].selected, false);
  assert.equal(typeof validate(trades[3]), "string");
});

test("infer consistent rounded prices, reject mismatches and use verified second readings", () => {
  const [row] = parseTrades("10,003 Sample Mineral 6 ISK -57,017 ISK");
  assert.equal(row.price, "5.70");
  assert.equal(row.warning, "Inferred from debit");
  const bad = parseTrades("10 Demo 19.00 ISK -100 ISK");
  assert.equal(validate(bad[0]), "Debit mismatch");
  assert.equal(crossCheck(bad, parseTrades("10 Demo 10 ISK -100 ISK"))[0].price, "10");
  assert.equal(crossCheck(bad, parseTrades("10 Other 10 ISK -100 ISK"))[0].price, "19.00");
});
