<script>
  import { onMount } from "svelte";
  import { replaceState } from "$app/navigation";
  import { page } from "$app/state";
  import {
    charts,
    names,
    number,
    format,
    summary,
    ranked,
    axis,
    cluster,
    companyKeys,
    siteKeys,
  } from "./lib/chart.js";
  let { base, meta } = $props();
  const colors = [
    "#007660",
    "#a44012",
    "#385eb0",
    "#863c9c",
    "#967008",
    "#236680",
    "#a3375a",
    "#527721",
    "#6859aa",
    "#516478",
    "#9c5629",
    "#037f8c",
    "#7a473f",
    "#39553f",
  ];
  const ticks = new Intl.NumberFormat("ko", { maximumFractionDigits: 1 });
  function tick(n) {
    return Math.abs(n) >= 10000 ? ticks.format(n / 10000) + "만" : ticks.format(n);
  }
  let data = $state.raw(null),
    growth = $state.raw(null),
    loading = $state(true),
    error = $state(false),
    ready = $state(false);
  let chart = $state(0),
    industry = $state(""),
    scope = $state(""),
    year = $state(""),
    metric = $state("both"),
    asc = $state(false),
    limit = $state(20),
    id = $state(""),
    query = $state(""),
    linked = $state(false);
  let tableOpen = $state(false);
  let zoom = $state.raw(null),
    width = $state(620),
    cursor = $state(0);
  const pension = $derived(chart === 2);
  const keys = $derived(pension ? siteKeys : companyKeys);
  const years = $derived([...new Set(data?.rows.map((r) => String(r.year)) ?? [])].sort().reverse());
  const period = $derived(year || years[0]);
  const all = $derived.by(() => {
    const reports = (data?.rows ?? []).filter((r) => String(r.year) === period);
    if (!pension) return reports;
    if (!linked) return growth ?? [];
    const byId = new Map((growth ?? []).map((r) => [r.id, r]));
    const mapping = new Map(data?.links ?? []);
    return reports
      .filter((r) => byId.has(mapping.get(r.id)))
      .map((r) => {
        const site = byId.get(mapping.get(r.id));
        return { ...r, site: site.name, growth: site.growth, staff: site.staff };
      });
  });
  const sectors = $derived([...new Set(all.map((r) => r.industry))].sort((a, b) => a.localeCompare(b, "ko")));
  const rows = $derived(
    all.filter((r) => (!industry || r.industry === industry) && (!scope || r.scope === scope)),
  );
  const enough = $derived(!pension || rows.length >= 30);
  const sample = $derived(enough ? rows : []);
  const mid = $derived(summary(sample));
  const ranking = $derived(ranked(sample, metric, asc, mid));
  const [x, y] = $derived(charts[chart].slice(1));
  const points = $derived(sample.filter((r) => Number.isFinite(r[x]) && Number.isFinite(r[y])));
  const view = $derived(zoom ?? points);
  const ax = $derived(
      axis(
        view.map((r) => r[x]),
        x,
      ),
    ),
    ay = $derived(
      axis(
        view.map((r) => r[y]),
        y,
      ),
    );
  const cells = $derived(
    cluster(
      view,
      (r) => ax.pos(r[x]),
      (r) => ay.pos(r[y]),
      Math.max(3, Math.floor(width / 35)),
      8,
    ),
  );
  const chosen = $derived(sample.find((r) => r.id === id) ?? ranking[0]?.r ?? points[0]);
  const focus = $derived(cells.find((cell) => cell.items.includes(chosen)));
  const size = $derived(pension && !linked ? "staff" : "sales");
  const peak = $derived(view.reduce((n, r) => Math.max(n, r[size]), 1));
  const search = $derived(query.trim().toLowerCase());
  const options = $derived(search ? view.filter((r) => r.name.toLowerCase().includes(search)) : view);
  const special = $derived(metric === "gap" || metric === "perSales" || metric === "perProfit");
  const shade = (r) => colors[sectors.indexOf(r.industry) % colors.length];
  function label(k) {
    if (pension && k === "staff") return "가입자 수";
    if (pension && !linked && k === "pay") return "추정 연봉";
    return names[k];
  }
  const desc = (r) =>
    r.name + " · " + label(x) + " " + format(x, r[x]) + " · " + label(y) + " " + format(y, r[y]);
  function span(items, k) {
    let lo = Infinity,
      hi = -Infinity;
    for (const r of items) {
      lo = Math.min(lo, r[k]);
      hi = Math.max(hi, r[k]);
    }
    return format(k, lo) + (lo === hi ? "" : " ~ " + format(k, hi));
  }
  function clearView() {
    tableOpen = false;
    zoom = null;
    query = "";
    cursor = 0;
    id = "";
    limit = 20;
  }
  function resetChart(i) {
    chart = i;
    metric = ["both", "margin", "growPay", "staff"][i];
    industry = "";
    scope = "";
    linked = false;
    clearView();
    if (i === 2 && !growth) load();
  }
  function pick(r) {
    id = r.id;
    if (zoom && !zoom.includes(r)) {
      zoom = null;
      query = "";
      cursor = 0;
    }
  }
  function expand(items) {
    if (items.length === 1) pick(items[0]);
    else {
      tableOpen = true;
      zoom = items;
      query = "";
      cursor = 0;
      pick(items[0]);
    }
  }
  let token = 0;
  async function load() {
    const active = ++token;
    error = false;
    loading = true;
    try {
      async function read(file) {
        const response = await fetch(base + "/data/" + file + ".json");
        if (!response.ok) throw Error();
        const payload = await response.json();
        if (
          payload.version !== 1 ||
          !Array.isArray(payload.rows) ||
          (file === "insights" && !["groups", "links", "cohorts"].every((k) => Array.isArray(payload[k])))
        )
          throw Error();
        return payload;
      }
      if (!data) data = await read("insights");
      if (year && !years.includes(year)) year = "";
      if (pension && !growth) {
        const raw = await read("growth");
        if (raw.month !== meta.months[0]) throw Error();
        growth = raw.rows.map(([id, name, g, staff, pay, growth]) => ({
          id,
          name,
          industry: meta.labels[g],
          staff,
          pay,
          growth,
        }));
      }
      if (!sectors.includes(industry)) industry = "";
    } catch {
      if (active === token) error = true;
    } finally {
      if (active === token) loading = false;
    }
  }
  onMount(() => {
    // Links from other pages use the fragment, so they stay one address for search engines.
    const p = new URLSearchParams(location.hash.slice(1) + "&" + location.search.slice(1));
    const c = p.get("chart");
    if (c && /^[0-3]$/.test(c)) chart = Number(c);
    linked = pension && p.get("linked") === "1";
    if (!pension && ["CFS", "OFS"].includes(p.get("scope"))) scope = p.get("scope");
    year = p.get("year") || "";
    industry = p.get("industry") || "";
    metric = keys.includes(p.get("metric")) ? p.get("metric") : ["both", "margin", "growPay", "staff"][chart];
    asc = p.get("order") === "asc";
    if ([40, 60, 80, 100].includes(Number(p.get("limit")))) limit = Number(p.get("limit"));
    const key = p.get("id") || "";
    if (/^(?:[0-9]{8}|[0-9a-f]{24})$/.test(key)) id = key;
    ready = true;
    load();
  });
  $effect(() => {
    if (!ready || loading || error) return;
    const p = new URLSearchParams();
    for (const [key, val] of Object.entries({
      chart: chart || "",
      metric,
      scope,
      industry,
      year,
      order: asc ? "asc" : "",
      limit: limit > 20 ? limit : "",
      id,
      linked: linked ? "1" : "",
    }))
      if (val) p.set(key, String(val));
    const next = location.pathname + "?" + p;
    if (next !== location.pathname + location.search) replaceState(next, page.state);
  });
</script>

<div class="insights">
  <small>기업도감　/　인사이트</small>
  <h1>기업 인사이트</h1>
  <p>기업의 급여와 근속, 수익성, 고용 변화를 비교해 보세요.</p>
  <div class="choices">
    {#each charts as [name], i}
      <button disabled={loading} aria-pressed={chart === i} onclick={() => resetChart(i)}>{name}</button>
    {/each}
  </div>
  {#if loading}<p role="status">자료를 불러오고 있어요.</p>
  {:else if error}<p role="alert">자료를 불러오지 못했어요. <button onclick={load}>다시 시도</button></p>
  {:else}
    <div class="tools">
      {#if pension}
        <select
          aria-label="급여 출처"
          value={linked ? "dart" : "nps"}
          onchange={(e) => {
            linked = e.currentTarget.value === "dart";
            industry = "";
            clearView();
          }}
        >
          <option value="nps">국민연금 추정 연봉</option><option value="dart">
            사업장과 연결한 공시 급여
          </option>
        </select>
      {/if}
      {#if !pension || linked}
        <select
          aria-label="사업연도"
          value={period}
          onchange={(e) => {
            year = e.currentTarget.value;
            industry = "";
            clearView();
          }}
        >
          {#each years as n}<option value={n}>{n}년 공시</option>{/each}
        </select>
      {/if}
      {#if !pension}
        <select aria-label="재무 범위" bind:value={scope} onchange={clearView}>
          <option value="">연결과 별도</option><option value="CFS">연결</option><option value="OFS">
            별도
          </option>
        </select>
      {/if}
      <select aria-label="업종 선택" bind:value={industry} onchange={clearView}>
        <option value="">전체 업종</option>{#each sectors as s}<option value={s}>{s}</option>{/each}
      </select>
      <small>
        {pension ? meta.months[0] + " 전년 동월 대비" : "OpenDART · " + period + "년"}　{number(
          rows.length,
        )}곳
      </small>
    </div>
    {#if !rows.length || !enough}
      <section>
        {linked
          ? "법인과 사업장을 공식 자료로 대조한 표본이 부족합니다. 이름과 부분 사업자번호만으로 연결하지 않습니다."
          : !enough
            ? "비교 가능한 사업장이 30곳 미만입니다."
            : "해당 조건의 공시 기업이 없습니다."}
      </section>
    {:else}
      {#if id && !sample.some((r) => r.id === id)}<p role="status">
          선택한 곳은 이 비교 표본에 없습니다. 아래에 비교 가능한 곳을 표시합니다.
        </p>{/if}
      <div class="gridview">
        <section>
          <h2>{charts[chart][0]}</h2>
          <p class="sub">
            가로 {label(x)}{ax.log ? " (로그 눈금)" : ""}　·　세로 {label(y)}　·　{number(view.length)}곳
          </p>
          {#if points.length}
            <div class="plot" bind:clientWidth={width} role="group" aria-label={charts[chart][0] + " 산점도"}>
              {#each ax.ticks as t}<span class="xt" style:left={t.at + "%"}>{tick(t.value)}</span>{/each}
              {#each ay.ticks as t}<span class="yt" style:bottom={t.at + "%"}>
                  <span>{tick(t.value)}</span>
                </span>{/each}
              {#if ay.zero !== null}<span class="zero" style:bottom={ay.zero + "%"}></span>{/if}
              {#if ax.zero !== null}<span class="vzero" style:left={ax.zero + "%"}></span>{/if}
              {#each cells as cell}
                {@const r = cell.items[0]}
                {@const n = cell.items.length}
                {@const title =
                  n === 1
                    ? desc(r)
                    : number(n) + "곳 · " + span(cell.items, x) + " / " + span(cell.items, y) + " 확대"}
                <button
                  class="bubble"
                  class:multi={n > 1}
                  class:selected={focus === cell}
                  aria-label={title}
                  {title}
                  style:left={cell.left + "%"}
                  style:bottom={cell.bottom + "%"}
                  style:background={n > 1 ? "#29465a" : shade(r)}
                  style:width={(n > 1 ? 32 : Math.max(11, 32 * Math.sqrt(Math.max(0, r[size]) / peak))) +
                    "px"}
                  onclick={() => expand(cell.items)}
                >
                  {n > 1 ? (n >= 1000 ? number(Math.round(n / 100) / 10) + "천" : n) : ""}
                </button>
              {/each}
            </div>
            <small>
              {ax.compressed || ay.compressed
                ? "큰 변동률은 0 부근을 넓힌 비선형 눈금으로 표시합니다. "
                : ""}가로 {x === "sales" ? "억 원" : x === "years" ? "년" : x === "growth" ? "%" : "명"} · 세로
              {y === "margin" ? "%" : "만 원"} · 원의 면적은 {label(size)} 기준이며 작은 값은 최소 크기로 표시합니다.
              숫자는 겹친 곳의 수입니다.
            </small>
            {#if zoom}<p class="sub">
                선택 범위 {span(zoom, x)} · {span(zoom, y)}
                <button
                  onclick={() => {
                    zoom = null;
                    cursor = 0;
                    query = "";
                  }}
                >
                  전체 보기
                </button>
              </p>{/if}
            <div class="legend">
              {#each sectors as s, i}<button
                  aria-pressed={industry === s}
                  onclick={() => {
                    industry = industry === s ? "" : s;
                    clearView();
                  }}
                >
                  <span style:background={colors[i % colors.length]}></span>{s}
                </button>{/each}
            </div>
          {:else}<p>두 지표가 모두 있는 곳이 없습니다.</p>{/if}
          {#if chosen}
            <div class="card" aria-live="polite">
              <small>
                {chosen.industry}　{chosen.scope === "CFS"
                  ? "연결 재무"
                  : chosen.scope === "OFS"
                    ? "별도 재무"
                    : "국민연금"}
              </small>
              <h3>{chosen.name}</h3>
              {#if linked}<p>가입자 기준 사업장 {chosen.site}</p>{/if}
              <div class="values">
                {#each [...new Set([x, y, size, "staff", metric])] as k}
                  {#if chosen[k] != null}<div>{label(k)}<b>{format(k, chosen[k])}</b></div>{/if}
                {/each}
              </div>
              {#if special}<p>별도 영업이익률 {format("margin", chosen.separateMargin)}</p>{/if}
              {#if metric === "gap" && chosen.peerCount}<p>
                  별도 기준 업종 {chosen.peerCount}개사 중앙값 대비 이익률 {format("gap", chosen.marginGap)},
                  급여 {format("pay", chosen.payGap)}
                </p>{/if}
              <a
                href={base +
                  (pension && !linked ? "/company/?id=" + chosen.id : "/report/" + chosen.id + "/")}
              >
                {pension && !linked ? "사업장 상세" : "공시 상세와 원문"} ↗
              </a>
            </div>
          {/if}
          <details bind:open={tableOpen}>
            <summary>그래프를 표로 보기 · {number(view.length)}곳</summary>
            <input
              aria-label="그래프에서 찾기"
              placeholder="이름으로 찾기"
              bind:value={query}
              oninput={() => (cursor = 0)}
            />
            <table>
              <thead><tr><th>이름</th><th>{label(x)}</th><th>{label(y)}</th></tr></thead><tbody>
                {#each options.slice(cursor, cursor + 20) as r}<tr>
                    <td><button onclick={() => pick(r)}>{r.name}</button></td><td>{format(x, r[x])}</td><td>
                      {format(y, r[y])}
                    </td>
                  </tr>{/each}
              </tbody>
            </table>
            <div class="tools">
              <button disabled={cursor === 0} onclick={() => (cursor -= 20)}>이전</button>{number(
                options.length,
              )}곳<button disabled={cursor + 20 >= options.length} onclick={() => (cursor += 20)}>
                다음
              </button>
            </div>
          </details>
        </section>
        <section>
          <h2>{pension ? "고용과 급여 순위" : "공시 기업 순위"}</h2>
          <div class="tools">
            <select
              aria-label="인사이트 지표"
              bind:value={metric}
              onchange={() => {
                limit = 20;
                id = "";
              }}
            >
              {#each keys as k}<option value={k}>{label(k)}</option>{/each}
            </select>
            <button
              onclick={() => {
                asc = !asc;
                limit = 20;
                id = "";
              }}
            >
              {asc ? "낮은 순 ↑" : "높은 순 ↓"}
            </button>
          </div>
          <p class="sub">
            {#if metric === "both"}급여 {format("pay", mid.paired)}, 근속 {format("years", mid.years)} 모두 표본
              중앙값 이상인 기업을 급여순으로 표시합니다.
            {:else if metric === "growPay"}가입자가 늘고 급여가 표본 중앙값 {format("pay", mid.pay)} 이상인 곳을
              급여순으로 표시합니다.
            {:else if metric === "gap"}같은 업종의 별도 재무 표본 10개사 이상에서 이익률은 중앙값 초과, 급여는
              미만인 기업입니다. 표시값은 이익률 차이입니다.
            {:else if special}같은 법인의 별도 재무 수치를 연말 직원 수로 나눕니다. 재무 범위 필터는 대표 공시
              기준입니다.
            {:else if metric === "margin"}매출 또는 영업수익이 양수일 때 영업이익을 매출로 나눈 비율입니다.
            {:else}같은 값은 공동 순위로 표시합니다.{/if}
          </p>
          <small>
            {number(ranking.length)}곳 중 {Math.min(limit, ranking.length)}곳 표시{ranking.length > 100
              ? " · 최대 100곳"
              : ""}
          </small>
          <div class="ranklist">
            {#each ranking.slice(0, limit) as item}
              <button
                class="lineitem"
                aria-pressed={chosen?.id === item.r.id}
                onclick={() => {
                  pick(item.r);
                  if (width < 500)
                    document.querySelector(".insights .card")?.scrollIntoView({ block: "center" });
                }}
              >
                <b>{item.rank}</b><span>
                  {item.r.name}<small>
                    {item.r.industry}{item.r.scope ? (item.r.scope === "CFS" ? " · 연결" : " · 별도") : ""}
                  </small>
                </span><strong>{format(metric, item.value)}</strong>
              </button>
            {:else}<p>조건에 맞는 표본이 없습니다.</p>{/each}
          </div>
          {#if limit < Math.min(100, ranking.length)}<button onclick={() => (limit += 20)}>
              더 보기
            </button>{/if}
        </section>
      </div>
    {/if}
    <section class="lower">
      <h2>기업집단별 급여</h2>
      {#each data.groups as g}
        <p>
          {g.name} · {g.asof} · {g.year}년 {g.total}개사 중 {g.count}개사 · {g.average === null
            ? "평균 인원 미확인, 계열사 급여 중앙값"
            : "인원 가중 평균"}
          {format("pay", g.average ?? g.median)}
        </p>
      {:else}<p>
          공식 소속 명단과 같은 연도 급여가 확인된 계열사가 집단별로 3개사 이상 필요합니다. 현재 검증된 집단이
          없습니다.
        </p>{/each}
      <h2>기업 생존율과 사업자 폐업률</h2>
      {#each data.cohorts as c}
        <p>
          {c.year}년 설립 · {c.start} ~ {c.end} · {number(c.count)}곳
          {#each c.kind === "business" ? [["active", "계속"], ["paused", "휴업"], ["closed", "폐업"], ["unknown", "미확인"]] : [["active", "존속"], ["dissolved", "소멸"], ["unknown", "미확인"]] as [k, title]}
            {title} {number((c[k] * 100) / c.count)}%
          {/each}
        </p>
      {:else}<p>
          같은 설립연도 30곳 이상을 12개월 간격으로 확인한 자료가 아직 없습니다. 사업장 폐업과 법인 소멸은
          구분합니다.
        </p>{/each}
      <details>
        <summary>출처와 계산 기준</summary>
        <p>
          OpenDART · {data.asof} 기준 재무 대조 {data.checked}개사, 미대조 {data.missing}개사. 업종은 기업개황
          대분류입니다. 직원과 급여는 법인 기준이며 연결 실적에는 종속기업이 포함됩니다. 근속은 연·개월을 연
          단위로 환산했습니다.
        </p>
        <p>
          국민연금 · {meta.months[12]} ~ {meta.months[0]}. 두 달 모두 가입자 30명 이상이며 소득 상한에
          가깝거나 연봉 산출이 불가능한 곳을 제외합니다. 가입자 수는 직원 수와 다르며 추정 연봉은 실제
          지급액과 다릅니다.
        </p>
        <a href={base + "/about/"}>자료 읽는 법 ↗</a>
      </details>
    </section>
  {/if}
</div>

<style>
  .insights {
    --teal: #066952;
    --muted: #526473;
    display: grid;
    gap: 16px;
    min-width: 0;
    grid-template-columns: minmax(0, 1fr);
  }
  h1,
  h2,
  h3,
  p {
    margin: 0;
  }
  h1 {
    font-size: clamp(26px, 4vw, 36px);
    letter-spacing: -0.05em;
  }
  h2 {
    font-size: 21px;
  }
  h3 {
    font-size: 19px;
  }
  .choices,
  .tools,
  .legend {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    align-items: center;
  }
  .choices button {
    padding: 12px 18px;
  }
  .choices button[aria-pressed="true"] {
    background: var(--teal);
    color: white;
    border-color: var(--teal);
  }
  .gridview {
    display: grid;
    grid-template-columns: minmax(0, 1.55fr) minmax(340px, 1fr);
    gap: 16px;
    align-items: start;
  }
  section {
    padding: 22px;
    background: white;
    border: 1px solid #dfe9ed;
    border-radius: 22px;
    min-width: 0;
    display: grid;
    gap: 14px;
    grid-template-columns: minmax(0, 1fr);
  }
  .sub,
  small,
  .lower p {
    color: var(--muted);
    font-size: 14px;
  }
  .plot {
    height: 320px;
    position: relative;
    margin: 15px 24px 24px 52px;
    border-bottom: 1px solid #bbccd5;
    border-left: 1px solid #bbccd5;
  }
  .xt,
  .yt {
    position: absolute;
    color: var(--muted);
    font-size: 12px;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .xt {
    bottom: -29px;
    transform: translateX(-50%);
  }
  .yt {
    width: 100%;
    border-top: 1px dashed #d5e0e5;
  }
  .yt span {
    position: absolute;
    right: 102%;
    transform: translateY(-50%);
  }
  .zero,
  .vzero {
    position: absolute;
    background: #94a8b1;
  }
  .zero {
    width: 100%;
    height: 1px;
  }
  .vzero {
    width: 1px;
    height: 100%;
  }
  .bubble {
    position: absolute;
    padding: 0;
    transform: translate(-50%, 50%);
    border-radius: 100%;
    aspect-ratio: 1;
    color: white;
    border: 1px solid white;
    font-size: 11px;
    letter-spacing: -0.06em;
  }
  .bubble.selected {
    box-shadow: 0 0 0 2px #152d3c;
  }
  .bubble.multi {
    font-size: 10px;
  }
  .bubble:is(:hover, :focus-visible) {
    z-index: 3;
    outline: 3px solid #67cdb5;
  }
  .legend button {
    font-size: 13px;
    gap: 5px;
    padding: 6px 8px;
    border: 1px solid transparent;
  }
  .legend span {
    width: 10px;
    height: 10px;
    border-radius: 50%;
  }
  .legend button[aria-pressed="true"] {
    border-color: var(--teal);
  }
  .card {
    background: #e5f6f2;
    padding: 16px;
    border-radius: 16px;
    display: grid;
    gap: 6px;
  }
  .values {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    font-size: 13px;
  }
  .values b {
    display: block;
    font-size: 16px;
    color: #083e3b;
  }
  a {
    font-weight: 700;
    color: var(--teal);
    font-size: 14px;
  }
  .ranklist {
    overflow: auto;
    max-height: 680px;
  }
  .lineitem {
    display: grid;
    grid-template-columns: 2em minmax(0, 1fr) auto;
    text-align: left;
    border: 0;
    border-bottom: 1px solid #e6ebef;
    border-radius: 0;
    padding: 12px 5px;
    gap: 6px;
    width: 100%;
    font-size: 14px;
  }
  .lineitem b {
    color: var(--teal);
  }
  .lineitem small {
    display: block;
    font-weight: 400;
    font-size: 12px;
  }
  .lineitem[aria-pressed="true"] {
    background: #dcf4ec;
  }
  .lineitem strong {
    max-width: 10em;
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
  select {
    max-width: 100%;
  }
  input {
    border: 1px solid #cad8e0;
    padding: 10px;
    width: 100%;
    margin: 8px 0;
  }
  summary {
    cursor: pointer;
    font-weight: 650;
  }
  table {
    width: 100%;
    font-size: 13px;
    text-align: right;
    table-layout: fixed;
  }
  th:first-child,
  td:first-child {
    width: 42%;
    text-align: left;
  }
  td button {
    padding: 7px 2px;
    text-align: left;
    border: 0;
    color: var(--teal);
  }
  @media (max-width: 850px) {
    .gridview {
      grid-template-columns: minmax(0, 1fr);
    }
    section {
      padding: 15px;
    }
    .choices button {
      flex: 1 0 42%;
      padding: 10px 4px;
    }
    .plot {
      height: 285px;
      margin-left: 42px;
      margin-right: 18px;
    }
    .xt,
    .yt {
      font-size: 10px;
    }
    .lineitem strong {
      max-width: 8em;
    }
    .ranklist {
      max-height: 480px;
    }
  }
</style>
