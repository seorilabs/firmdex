const MIN = 30;

function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  const half = sorted.length >> 1;
  return sorted.length % 2
    ? sorted[half]
    : (sorted[half - 1] + sorted[half]) / 2;
}

function measure(rows, read) {
  const values = rows.map(read);
  const known = values.filter((v) => v != null).sort((a, b) => b - a);
  const middle = known.length ? median(known) : null;
  return (row) => {
    const value = read(row) ?? null;
    return {
      value,
      median: middle,
      rank: value === null ? null : known.indexOf(value) + 1,
    };
  };
}

// The two closest filings on each side. Links go both ways, so the first and
// last filings in the order also receive links from the ones they show.
function nearest(rows, key, tie) {
  const sorted = [...rows].sort(
    (a, b) => b[key] - a[key] || b[tie] - a[tie] || a.id.localeCompare(b.id),
  );
  const found = sorted.map(() => new Set());
  sorted.forEach((_, i) => {
    const start = Math.max(0, Math.min(i - 2, sorted.length - 5));
    for (let j = start; j < start + 5; j++)
      if (j !== i) {
        found[i].add(j);
        found[j].add(i);
      }
  });
  return new Map(
    sorted.map((row, i) => [
      row.id,
      [...found[i]]
        .sort((a, b) => a - b)
        .map((j) => {
          const { id, name, employees, salary } = sorted[j];
          return { id, name, employees, salary };
        }),
    ]),
  );
}

export function compareFilings(records, tenure) {
  const result = new Map();
  for (const rows of Map.groupBy(records, (r) => r.year).values()) {
    if (rows.length < MIN) continue;
    const salary = measure(rows, (r) => r.salary);
    const employees = measure(rows, (r) => r.employees);
    const years = measure(rows, (r) => tenure.get(r.id));
    const bySize = nearest(rows, "employees", "salary");
    const byPay = nearest(rows, "salary", "employees");
    for (const r of rows)
      result.set(r.id, {
        count: rows.length,
        salary: salary(r),
        employees: employees(r),
        years: years(r),
        similar: { employees: bySize.get(r.id), salary: byPay.get(r.id) },
      });
  }
  return result;
}
