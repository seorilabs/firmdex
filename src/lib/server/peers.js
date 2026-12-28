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

// Two filings on each side in this order, passing over any in `linked`. Links go
// both ways, so filings at either end also receive links from the ones they show.
function nearest(rows, key, tie, linked) {
  const sorted = [...rows].sort(
    (a, b) => b[key] - a[key] || b[tie] - a[tie] || a.id.localeCompare(b.id),
  );
  const place = new Map(sorted.map((r, i) => [r, i]));
  const found = new Map(sorted.map((r) => [r, new Set()]));
  sorted.forEach((row, i) => {
    const rest = sorted.filter((r) => r !== row && !linked?.get(row).has(r));
    const before = rest.filter((r) => place.get(r) < i).length;
    const start = Math.max(0, Math.min(before - 2, rest.length - 4));
    for (const other of rest.slice(start, start + 4)) {
      found.get(row).add(other);
      found.get(other).add(row);
    }
  });
  for (const [row, others] of found)
    found.set(
      row,
      new Set([...others].sort((a, b) => place.get(a) - place.get(b))),
    );
  return found;
}

const brief = (rows) =>
  Array.from(rows, ({ id, name, employees, salary }) => ({
    id,
    name,
    employees,
    salary,
  }));

export function compareFilings(records, tenure) {
  const result = new Map();
  for (const rows of Map.groupBy(records, (r) => r.year).values()) {
    if (rows.length < MIN) continue;
    const salary = measure(rows, (r) => r.salary);
    const employees = measure(rows, (r) => r.employees);
    const years = measure(rows, (r) => tenure.get(r.id));
    const bySize = nearest(rows, "employees", "salary");
    const byPay = nearest(rows, "salary", "employees", bySize);
    for (const r of rows)
      result.set(r.id, {
        count: rows.length,
        salary: salary(r),
        employees: employees(r),
        years: years(r),
        similar: {
          employees: brief(bySize.get(r)),
          salary: brief(byPay.get(r)),
        },
      });
  }
  return result;
}
