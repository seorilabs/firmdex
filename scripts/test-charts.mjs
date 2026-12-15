import assert from "node:assert/strict";
import { ranked, summary, cluster, axis } from "../src/lib/chart.js";
const data = Array.from({ length: 101 }, (_, i) => ({
  id: String(i),
  name: "A",
  staff: i + 1,
  pay: 5000,
  years: i,
  margin: i - 50,
}));
assert.equal(summary(data).years, 50);
assert.equal(ranked(data, "both", false, summary(data)).length, 51);
assert.equal(ranked(data, "pay", false, summary(data))[99].rank, 1);
assert.equal(ranked(data, "pay", false, summary(data))[0].r.id, "100");
assert.equal(ranked(data, "margin", true, summary(data))[0].value, -50);
assert.equal(
  cluster(
    data,
    () => 50,
    () => 50,
  )[0].items.length,
  101,
);
assert.equal(axis([-100, 100], "growth").pos(0), 50);
assert.equal(
  cluster(
    [{ x: 4 }, { x: 6 }],
    (r) => r.x,
    () => 5,
    10,
    10,
  ).length,
  1,
);
