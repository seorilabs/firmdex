const norm = (s: string) =>
  s
    .normalize("NFKC")
    .toLowerCase()
    .replace(/주식회사|\(주\)|유한회사|\(유\)|[^가-힣a-z0-9]/g, "");
let controller: AbortController;
self.onmessage = async ({
  data: { q, g, areas, n, p, total, limit, sort, salaries },
}) => {
  controller?.abort();
  const ctl = (controller = new AbortController());
  let list: any[] = [];
  const s = norm(q);
  if (q && s.length < 2) return postMessage({ hint: true });
  const bucket = (s.charCodeAt(0) * 31 + s.charCodeAt(1)) % 2048;
  try {
    const bands = salaries.filter((v: number) => v >= +p);
    if (sort === "desc") bands.reverse();
    const files = s
      ? ["s" + bucket]
      : sort
        ? bands.map((v: number) => "pay-" + v)
        : Array.from({ length: Math.ceil(total / 2000) }, (_, i) => "b" + i);
    for (const file of files) {
      const res = await fetch(
        (import.meta.env.VITE_PREFIX || "") + "/data/" + file + ".json",
        { signal: ctl.signal },
      );
      if (!res.ok) throw Error();
      for (const row of await res.json()) {
        const [id, name, area, , group, count, pay] = row;
        if (
          (!sort || (count >= 10 && pay && !row[7])) &&
          (!s || norm(name).includes(s)) &&
          (g === "" || group == g) &&
          (!areas.length || areas.includes(area)) &&
          (!n || count >= +n) &&
          (!p || pay >= +p)
        )
          list.push(row);
      }
      if (s) {
        if (sort)
          list.sort(
            (a, b) =>
              (sort === "asc" ? 1 : -1) * (a[6] - b[6]) ||
              a[0].localeCompare(b[0]),
          );
        else
          list.sort(
            (a, b) =>
              norm(a[1]).indexOf(s) - norm(b[1]).indexOf(s) ||
              a[1].length - b[1].length,
          );
        break;
      }
      if (list.length > limit) break;
    }
    if (!ctl.signal.aborted)
      postMessage({ list: list.slice(0, limit), more: list.length > limit });
  } catch {
    if (!ctl.signal.aborted) postMessage({ error: true });
  }
};
