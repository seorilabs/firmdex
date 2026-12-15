<script lang="ts">
  let {
    base,
    query = "",
    detail = false,
    f = null,
    reports = [],
  }: {
    base: string;
    query?: string;
    detail?: boolean;
    f?: any;
    reports?: any[];
  } = $props();
  const norm = (s: string) =>
    s
      .normalize("NFKC")
      .replace(/주식회사|\(주\)|\s/g, "")
      .toLowerCase();
  let extra = $state<any[]>([]);
  $effect(() => {
    const key = norm(query);
    extra = [];
    if (key.length < 2) return;
    const ctl = new AbortController();
    const bucket = (key.charCodeAt(0) * 31 + key.charCodeAt(1)) % 64;
    fetch(base + "/data/filing-" + bucket + ".json", { signal: ctl.signal })
      .then((r) => r.json())
      .then((rows) => {
        if (!ctl.signal.aborted)
          extra = rows.filter(
            (r: any) =>
              norm(r.name).includes(key) && !reports.some((x) => x.id === r.id),
          );
      })
      .catch(() => {
        if (!ctl.signal.aborted) extra = [];
      });
    return () => ctl.abort();
  });
  const matches = $derived([
    ...reports.filter(
      (f) =>
        !query ||
        (norm(query) &&
          [f.name, ...f.aliases].some((a) => norm(a).includes(norm(query)))),
    ),
    ...extra,
  ]);
  function won(m: number) {
    const n = Math.abs(m);
    if (n < 100) return (m < 0 ? "−" : "") + n.toLocaleString("ko") + "백만원";
    return (
      (m < 0 ? "−" : "") +
      (n >= 1000000
        ? Math.floor(n / 1000000).toLocaleString("ko") + "조 "
        : "") +
      Math.floor((n % 1000000) / 100).toLocaleString("ko") +
      "억원"
    );
  }
</script>

{#if f}
  <section class="about">
    <small>
      금융감독원 DART · {f.year}년 사업보고서 · {f.end.slice(4, 6)}월 결산
    </small>
    <h1>{f.name}</h1>
    <p>
      <a href={base + "/insights/?id=" + f.id + "&year=" + f.year}>
        근속과 연봉 비교 ↗
      </a>
    </p>
    <h2>기업 공시</h2>
    <div class="line">
      1인 평균 급여<strong>{(f.salary * 100).toLocaleString("ko")}만원</strong>
    </div>
    <div class="line">
      연말 직원 수<strong>{f.employees.toLocaleString("ko")}명</strong>
    </div>
    <div class="line">
      평균 근속연수<strong>
        {f.years}{f.years.includes("년") ? "" : "년"}
      </strong>
    </div>
    {#if f.payroll != null}<div class="line">
        연간 급여 총액<strong>{won(f.payroll)}</strong>
      </div>{/if}
    {#if f.note}<p>{f.note}</p>{/if}
    <h2>{f.scope === "CFS" ? "연결" : "별도"} 재무제표</h2>
    <div class="line">
      {["NAVER", "카카오"].includes(f.name) ? "영업수익" : "매출액"}<strong>
        {won(f.sales)}
      </strong>
    </div>
    <div class="line">영업이익<strong>{won(f.profit)}</strong></div>
    <p>
      1억원 미만은 백만원 단위로, 그 이상은 억원 미만을 생략해 표시합니다. 직원
      현황은 해당 법인 기준이며 연결 재무제표에는 종속기업이 포함됩니다.
    </p>
    <a href={"https://dart.fss.or.kr/dsaf001/main.do?rcpNo=" + f.receipt}>
      사업보고서 원문 ↗
    </a>
  </section>
{:else if detail}<p>
    공시 기업을 찾지 못했습니다. <a href={base + "/"}>홈으로</a>
  </p>
{:else if matches.length}
  <h2>기업 공시 <small>사업보고서</small></h2>
  <div class="firms">
    {#each matches as item}
      <a href={base + "/report/" + item.id + "/"}>
        <b>{item.name} ↗</b><small>{item.year}년 1인 평균 급여</small><strong>
          {(item.salary * 100).toLocaleString("ko")}만원
        </strong>
      </a>
    {/each}
  </div>
{/if}

<style>
  .firms {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(150px, 100%), 1fr));
    gap: 12px;
    margin-bottom: 20px;
  }
  .firms a {
    display: grid;
    gap: 4px;
    padding: 18px;
    background: white;
    border: 1px solid #e3eaef;
    border-radius: 14px;
  }
  .firms strong,
  .about a {
    color: #087762;
  }
</style>
