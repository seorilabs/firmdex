export const charts = [
  ["근속과 연봉", "years", "pay"],
  ["매출과 수익성", "sales", "margin"],
  ["성장과 연봉", "growth", "pay"],
  ["규모와 보상", "staff", "pay"],
];
export const names = {
  pay: "1인 평균 급여",
  years: "평균 근속연수",
  sales: "매출·영업수익",
  profit: "영업이익",
  margin: "영업이익률",
  payroll: "연간 급여 총액",
  both: "고연봉·장기근속",
  staff: "직원 수",
  perSales: "1인당 매출",
  perProfit: "1인당 영업이익",
  gap: "수익성 상위·급여 하위",
  growth: "가입자 증가율",
  growPay: "고연봉·가입자 증가",
};
export const companyKeys = [
  "pay",
  "years",
  "sales",
  "profit",
  "margin",
  "payroll",
  "both",
  "perSales",
  "perProfit",
  "gap",
  "staff",
];
export const siteKeys = ["growth", "growPay", "pay", "staff"];
export const number = (v) =>
  v.toLocaleString("ko", { maximumFractionDigits: 2 });
export function format(k, n) {
  if (n == null) return "자료 없음";
  if (["sales", "profit", "payroll"].includes(k)) return number(n) + "억 원";
  if (["growth", "margin"].includes(k)) return number(n) + "%";
  return number(n) + ({ years: "년", staff: "명", gap: "%p" }[k] || "만 원");
}
function median(a) {
  a.sort((x, y) => x - y);
  const i = Math.floor(a.length / 2);
  return a.length ? (a.length % 2 ? a[i] : (a[i - 1] + a[i]) / 2) : null;
}
export function summary(rows) {
  const valid = rows.filter((x) => x.years != null);
  return {
    pay: median(rows.map((x) => x.pay)),
    years: median(valid.map((x) => x.years)),
    paired: median(valid.map((x) => x.pay)),
  };
}
export function ranked(rows, k, asc, m) {
  const list = [];
  for (const r of rows) {
    let v = r[k];
    if (
      k === "both" &&
      r.years != null &&
      r.years >= m.years &&
      r.pay >= m.paired
    )
      v = r.pay;
    if (k === "growPay" && r.growth > 0 && r.pay >= m.pay) v = r.pay;
    if (k === "gap" && r.marginGap > 0 && r.payGap < 0) v = r.marginGap;
    if (Number.isFinite(v)) list.push({ r, value: v });
  }
  list.sort(
    (a, b) =>
      (asc ? 1 : -1) * (a.value - b.value) ||
      b.r.staff - a.r.staff ||
      a.r.id.localeCompare(b.r.id),
  );
  let rank = 0;
  return list.map((entry, i) => {
    if (i === 0 || entry.value !== list[i - 1].value) rank = i + 1;
    return { ...entry, rank };
  });
}
export function axis(values, k) {
  const log = ["staff", "sales"].includes(k) && values.every((n) => n > 0);
  const compressed =
    (k === "growth" || k === "margin") && values.some((n) => Math.abs(n) > 200);
  const f = log
    ? Math.log10
    : compressed
      ? (n) => Math.asinh(n / 10)
      : (n) => n;
  let min = log ? Infinity : 0,
    max = log ? -Infinity : 0;
  for (const v of values) {
    min = Math.min(min, f(v));
    max = Math.max(max, f(v));
  }
  if (log) {
    min = Math.floor(min);
    max = Math.ceil(max);
  }
  if (!values.length) {
    min = 0;
    max = 1;
  }
  if (min === max) max++;
  const pos = (v) => (100 * (f(v) - min)) / (max - min);
  const ticks = Array.from({ length: 5 }, (_, i) => {
    const v = min + (i * (max - min)) / 4;
    return {
      at: i * 25,
      value: log ? 10 ** v : compressed ? 10 * Math.sinh(v) : v,
    };
  });
  return {
    pos,
    ticks,
    log,
    compressed,
    zero: min < 0 && max >= 0 && !log ? pos(0) : null,
  };
}
export function cluster(rows, x, y, columns = 16, lines = 12) {
  const cells = new Map();
  for (const r of rows) {
    const left = x(r),
      bottom = y(r),
      id =
        Math.round((left * columns) / 100) +
        ":" +
        Math.round((bottom * lines) / 100);
    if (!cells.has(id)) cells.set(id, { left: 0, bottom: 0, items: [] });
    const cell = cells.get(id);
    cell.items.push(r);
    cell.left += left;
    cell.bottom += bottom;
  }
  // Adjacent bins can have centroids arbitrarily close. Merge until each
  // marker has space, preserving the actual weighted centre and all members.
  const groups = [...cells.values()].map((c) => ({
    ...c,
    left: c.left / c.items.length,
    bottom: c.bottom / c.items.length,
  }));
  let overlap = true;
  while (overlap) {
    overlap = false;
    for (let i = 0; i < groups.length; i++) {
      const a = groups[i];
      for (let j = groups.length - 1; j > i; j--) {
        const b = groups[j];
        if (
          Math.hypot(
            (a.left - b.left) * columns,
            (a.bottom - b.bottom) * lines,
          ) >= 100
        )
          continue;
        const weight = b.items.length / (a.items.length + b.items.length);
        a.left += (b.left - a.left) * weight;
        a.bottom += (b.bottom - a.bottom) * weight;
        a.items = a.items.concat(b.items);
        groups.splice(j, 1);
        overlap = true;
      }
    }
  }
  return groups;
}
