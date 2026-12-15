function rank(records, sign) {
  const sorted = [...records].sort(
    (a, b) =>
      sign * (a.salary - b.salary) ||
      b.employees - a.employees ||
      a.id.localeCompare(b.id),
  );
  let rank = 0;
  const rows = sorted
    .slice(0, 100)
    .map(({ id, name, employees, salary }, i) => {
      if (!i || salary !== sorted[i - 1].salary) rank = i + 1;
      return { rank, id, name, employees, salary };
    });
  const tied =
    sorted.length > 100 && sorted[99].salary === sorted[100].salary
      ? sorted.filter((r) => r.salary === sorted[99].salary).length
      : 0;
  const omitted = tied
    ? tied - rows.filter((r) => r.salary === sorted[99].salary).length
    : 0;
  return { count: sorted.length, rows, tied, omitted };
}
export function annualBoards(records) {
  const years = new Map();
  for (const r of records) {
    if (!years.has(r.year)) years.set(r.year, new Map());
    years.get(r.year).set(r.id, r);
  }
  return Object.fromEntries(
    [...years].map(([year, companies]) => [
      year,
      { desc: rank(companies.values(), -1), asc: rank(companies.values(), 1) },
    ]),
  );
}
