<script lang="ts">
  import reports from "./reports.json";
  let { base, query = "", detail = false } = $props();
  const norm = (s: string) =>
    s
      .normalize("NFKC")
      .replace(/주식회사|\(주\)|\s/g, "")
      .toLowerCase();
  let matches = $derived(
    query && !norm(query)
      ? []
      : reports.filter((f) =>
          [f.name, ...f.aliases].some((a) => norm(a).includes(norm(query))),
        ),
  );
  let f = $derived(
    detail
      ? reports.find(
          (d) => d.id === new URLSearchParams(location.search).get("id"),
        )
      : null,
  );
  function won(m: number) {
    return (
      (m >= 1000000 ? Math.floor(m / 1000000) + "조 " : "") +
      Math.floor((m % 1000000) / 100).toLocaleString("ko") +
      "억원"
    );
  }
</script>

{#if f}
  <section class="about">
    <small>금융감독원 DART · 2025년 사업보고서</small>
    <h1>{f.name}</h1>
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
    <p>{f.note}</p>
    <h2>연결 재무제표</h2>
    <div class="line">
      {["NAVER", "카카오"].includes(f.name) ? "영업수익" : "매출액"}<strong>
        {won(f.sales)}
      </strong>
    </div>
    <div class="line">영업이익<strong>{won(f.profit)}</strong></div>
    <p>
      억원 미만은 생략합니다. 직원 현황은 해당 법인 기준이며 연결 재무제표에는
      종속기업이 포함됩니다.
    </p>
    <a href={"https://dart.fss.or.kr/dsaf001/main.do?rcpNo=" + f.receipt}>
      사업보고서 원문 ↗
    </a>
  </section>
{:else if detail}<p>
    공시 기업을 찾지 못했습니다. <a href={base + "/"}>홈으로</a>
  </p>
{:else if matches.length}
  <h2>기업 공시 <small>2025년 사업보고서</small></h2>
  <div class="firms">
    {#each matches as item}
      <a href={base + "/report/?id=" + item.id}>
        <b>{item.name} ↗</b><small>1인 평균 급여</small><strong>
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
