import assert from "node:assert/strict";
import { annualBoards } from "../src/lib/server/annualBoards.js";
import { compareFilings } from "../src/lib/server/peers.js";

const make = (n, year = 2025) =>
  Array.from({ length: n }, (_, i) => ({
    year,
    id: year + "-" + String(i).padStart(3, "0"),
    name: "기업" + i,
    salary: 40 + Math.floor(i / 2),
    employees: 1000 - i * 3,
  }));
const tenure = (rows) => new Map(rows.map((r, i) => [r.id, i / 4]));

// AC3: a year with fewer than 30 filings gets no comparison at all.
const few = make(29, 2024);
const rows = make(30);
const result = compareFilings(
  [...few, ...rows],
  new Map([...tenure(few), ...tenure(rows)]),
);
assert.equal(result.size, 30);
assert.ok(few.every((r) => !result.has(r.id)));

// AC1: medians and shared ranks inside one year, matching the ranking page.
const first = result.get(rows[0].id);
assert.equal(first.count, 30);
assert.deepEqual(first.salary, { value: 40, median: 47, rank: 29 });
assert.deepEqual(first.employees, { value: 1000, median: 956.5, rank: 1 });
assert.deepEqual(first.years, { value: 0, median: 3.625, rank: 30 });
const board = annualBoards(rows)[2025].desc.rows;
assert.equal(board.length, 30);
for (const r of board) assert.equal(result.get(r.id).salary.rank, r.rank);

// AC1: unreadable tenure is left out of the median and the ranks.
const years = tenure(rows);
years.set(rows[29].id, null);
const partial = compareFilings(rows, years);
assert.equal(partial.get(rows[29].id).years.value, null);
assert.equal(partial.get(rows[29].id).years.rank, null);
assert.equal(partial.get(rows[28].id).years.rank, 1);
assert.equal(partial.get(rows[0].id).years.median, 3.5);

// AC2: at least four per list, never itself, always the same year, linked back.
for (const n of [30, 31, 200]) {
  // The largest company also pays the least, so it sits at both ends.
  const sample = make(n);
  const links = compareFilings([...sample, ...make(40, 2023)], new Map());
  for (const r of sample) {
    const { similar } = links.get(r.id);
    // Both orders put the same companies next to each other here. The lists
    // still share none, so every page is linked from at least eight others.
    const all = [...similar.employees, ...similar.salary].map((x) => x.id);
    assert.equal(new Set(all).size, all.length);
    for (const key of ["employees", "salary"]) {
      const ids = similar[key].map((x) => x.id);
      assert.ok(ids.length >= 4 && ids.length <= 9);
      assert.equal(new Set(ids).size, ids.length);
      assert.ok(!ids.includes(r.id));
      assert.ok(ids.every((id) => id.startsWith("2025-")));
      for (const id of ids)
        assert.ok(links.get(id).similar[key].some((x) => x.id === r.id));
    }
  }
}
const middle = result.get(rows[15].id).similar.employees.map((x) => x.id);
assert.deepEqual(
  middle,
  [13, 14, 16, 17].map((i) => rows[i].id),
);
assert.deepEqual(Object.keys(first.similar.salary[0]), [
  "id",
  "name",
  "employees",
  "salary",
]);
