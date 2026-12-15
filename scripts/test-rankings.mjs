import assert from "node:assert/strict";
import { annualBoards } from "../src/lib/server/annualBoards.js";
const rows = Array.from({ length: 101 }, (_, i) => ({
  year: 2025,
  salary: 50,
  employees: i + 1,
  id: String(i),
  name: "기업" + i,
}));
const boards = annualBoards([...rows, rows[0], { ...rows[0], year: 2024 }]);
assert.equal(boards[2024].desc.count, 1);
for (const board of Object.values(boards[2025])) {
  assert.equal(board.count, 101);
  assert.equal(board.rows.length, 100);
  assert.equal(board.tied, 101);
  assert.equal(board.omitted, 1);
  assert.equal(board.rows[0].id, "100");
  assert.equal(board.rows[99].rank, 1);
}
rows[1].salary = 60;
const { desc, asc } = annualBoards(rows)[2025];
assert.equal(desc.rows[0].id, "1");
assert.equal(desc.rows[1].rank, 2);
assert.equal(asc.rows[0].id, "100");
assert.equal(asc.tied, 0);
