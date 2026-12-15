<script lang="ts">
  import { MapPin, ArrowRight } from "@lucide/svelte";
  import { onMount } from "svelte";
  import { replaceState } from "$app/navigation";
  import { page } from "$app/state";
  let { meta, base, national, medians } = $props();
  const layout = [
    ["인천", 1, 2],
    ["서울", 2, 2],
    ["경기", 3, 2],
    ["강원", 4, 1],
    ["충남", 1, 3],
    ["세종", 2, 3],
    ["충북", 3, 3],
    ["경북", 4, 3],
    ["대전", 2, 4],
    ["대구", 4, 4],
    ["울산", 5, 4],
    ["전북", 2, 5],
    ["경남", 3, 5],
    ["부산", 4, 5],
    ["전남광주", 2, 6],
    ["제주", 1, 7],
  ];
  const short = (s: string) =>
    s
      .replace("상남도", "남")
      .replace("상북도", "북")
      .replace("청남도", "남")
      .replace("청북도", "북")
      .replace("전남광주통합특별시", "전남광주")
      .slice(0, s.startsWith("전남") ? 4 : 2);
  let area = $state(""),
    group = $state(""),
    metric = $state(2),
    order = $state("desc"),
    dimension = $state("industry"),
    direction = $state("desc"),
    ready = $state(false),
    tables: any = $state(),
    failed = $state(false);
  let current = $derived(meta.areas.find((a: any) => a.name === area));
  let selected = $derived((area ? tables : national)?.[group]);
  let result = $derived(selected?.boards[metric][order === "asc" ? 1 : 0]);
  let stats = $derived(selected?.stats);
  let signed = $derived(metric === 1 || metric === 3);
  let peak = $derived(
    Math.max(1, ...(result?.rows.map((row: any) => Math.abs(row[1])) ?? [])),
  );
  let comparisons = $derived.by(() => {
    const byRegion = dimension === "region";
    const labels: string[] = byRegion
      ? meta.areas.map((a: any) => a.name)
      : meta.labels;
    const entries = labels.flatMap((label, i) => {
      const key = byRegion ? label : String(i);
      const data = byRegion ? medians[key]?.[group] : medians[area]?.[key];
      return data
        ? [{ label, key, value: data[0], count: data[1], rank: 0 }]
        : [];
    });
    entries.sort(
      (a, b) =>
        (direction === "asc" ? 1 : -1) * (a.value - b.value) ||
        a.label.localeCompare(b.label, "ko"),
    );
    entries.forEach(
      (item, i) =>
        (item.rank =
          i && entries[i - 1].value === item.value
            ? entries[i - 1].rank
            : i + 1),
    );
    return entries;
  });
  onMount(() => {
    const params = new URLSearchParams(location.search);
    const g = params.get("g") || "";
    if (/^\d+$/.test(g) && meta.labels[g]) group = g;
    const m = params.get("metric");
    if (m && /^[0-3]$/.test(m)) metric = Number(m);
    if (params.get("order") === "asc") order = "asc";
    if (params.get("by") === "region") dimension = "region";
    if (params.get("direction") === "asc") direction = "asc";
    const locationName = meta.areas.find(
      (a: any) => String(a.ids[0]) === params.get("r"),
    )?.name;
    if (locationName) choose(locationName);
    ready = true;
  });
  $effect(() => {
    if (!ready) return;
    const params = new URLSearchParams();
    if (current) params.set("r", String(current.ids[0]));
    if (group) params.set("g", group);
    if (metric !== 2) params.set("metric", String(metric));
    if (order === "asc") params.set("order", order);
    if (dimension === "region") params.set("by", dimension);
    if (direction === "asc") params.set("direction", direction);
    const next = location.pathname + (params.size ? "?" + params : "");
    if (next !== location.pathname + location.search)
      replaceState(next, page.state);
  });
  let token = 0;
  async function choose(name: string) {
    area = name;
    tables = null;
    failed = false;
    const id = ++token;
    if (!name) return;
    try {
      let res = await fetch(
        base + "/data/rank-" + (current?.ids[0] ?? "all") + ".json",
      );
      if (!res.ok) throw Error();
      const value = await res.json();
      if (id === token) tables = value;
    } catch {
      if (id === token) failed = true;
    }
  }
  const metrics = [
    "가입자 수",
    "가입자 증가율",
    "추정 평균 연봉",
    "가입자 순증",
  ];
  function format(v: number) {
    return metric === 3
      ? (v > 0 ? "+" : "") + v.toLocaleString("ko") + "명"
      : metric === 0
        ? v.toLocaleString("ko") + "명"
        : metric === 1
          ? (v > 0 ? "+" : "") + (v / 10).toFixed(1) + "%"
          : (v * 100).toLocaleString("ko") + "만원";
  }
</script>

<h1>지역 탐험</h1>
<p>지역을 골라 우리 동네 사업장의 연봉과 가입자 변화를 살펴보세요.</p>
<div class="panels">
  <section class="map">
    <div class="pick">
      <MapPin size={21} /><select
        aria-label="탐험 지역"
        value={area}
        onchange={(e) => choose(e.currentTarget.value)}
      >
        <option value="">전국</option>{#each meta.areas as a}<option
            value={a.name}
          >
            {a.name}
          </option>{/each}
      </select>
      <strong>{(current?.count ?? meta.total).toLocaleString("ko")}곳</strong>
    </div>
    <div class="tiles">
      {#each layout as [name, col, row]}
        {@const a = meta.areas.find((x: any) => short(x.name) === name)}
        {#if a}<button
            style:grid-column={col}
            style:grid-row={row}
            aria-pressed={area === a.name}
            onclick={() => choose(a.name)}
          >
            {name}
          </button>{/if}
      {/each}
    </div>
    <a
      href={base +
        "/search/?r=" +
        (current?.ids[0] ?? "") +
        "&g=" +
        group +
        (metric === 2 ? "&sort=" + order : "")}
    >
      {area || "전국"} 사업장 검색 <ArrowRight size={18} />
    </a>
  </section>
  <section class="ranks">
    <div class="pick">
      <h2>{area || "전국"} 순위</h2>
      <select aria-label="순위 업종" bind:value={group}>
        <option value="">
          전체 업종
        </option>{#each meta.labels as label, i}<option value={String(i)}>
            {label}
          </option>{/each}
      </select>
    </div>
    <div class="tabs">
      {#each [2, 0, 3, 1] as i}<button
          aria-pressed={metric === i}
          onclick={() => (metric = i)}
        >
          {metrics[i]}
        </button>{/each}
    </div>
    <div class="pick">
      <select aria-label="사업장 순서" bind:value={order}>
        <option value="desc">높은 순 ↓</option><option value="asc">
          낮은 순 ↑
        </option>
      </select>
      {#if result}<small>
          {meta.months[0]} 기준 · 대상 {result.count.toLocaleString("ko")}곳
        </small>{/if}
    </div>
    <div aria-live="polite">
      {#if failed}<button onclick={() => choose(area)}>다시 시도</button>
      {:else if result}
        {#if result.count < 30}<p>
            비교 대상이 30곳 미만입니다. 다른 지역이나 업종을 선택해 주세요.
          </p>
        {:else}
          {#each result.rows as [rank, value, id, name]}
            {@const width = (Math.abs(value) / peak) * (signed ? 50 : 100)}
            <a class="result" href={base + "/company/?id=" + id}>
              <b>{rank}</b><span>{name}</span><strong>{format(value)}</strong>

              <span class="track" class:signed>
                <span
                  class:negative={value < 0}
                  style:width={width + "%"}
                  style:left={(signed ? (value < 0 ? 50 - width : 50) : 0) +
                    "%"}
                ></span>
              </span>
            </a>
          {/each}
          {#if result.tied}<small>
              마지막 공동 순위 {result.tied.toLocaleString("ko")}곳 중 일부만
              포함해 10곳을 표시합니다.
            </small>{/if}
        {/if}
      {:else}<p>순위를 불러오고 있어요.</p>{/if}
    </div>
    <p>
      {signed
        ? "전년 동월과 이번 달 가입자가 모두 30명 이상인 사업장의 전년 대비 변화입니다. 증가율은 소수점 첫째 자리까지 비교합니다."
        : metric === 2
          ? "가입자 10명 이상 중 소득 상한에 가깝거나 추정할 수 없는 사업장은 제외합니다. 근무시간에 따라 금액이 달라질 수 있으며 실제 지급액과 다를 수 있습니다."
          : "가입자 10명 이상인 사업장을 비교합니다. 국민연금 가입자 수는 직원 수와 다를 수 있습니다."}
    </p>
  </section>
  <section class="distribution" aria-live="polite">
    <h2>추정 연봉 분포</h2>
    <small>
      {area || "전국"} · {meta.labels[group] || "전체 업종"} · {meta.months[0]}
    </small>
    {#if stats}
      <p>
        사업장 {selected.boards[2][0].count.toLocaleString("ko")}곳의 중앙값
      </p>
      <strong class="median">
        {(stats.median * 100).toLocaleString("ko")}만 원
      </strong>
      <ul>
        {#each stats.bins as count, i}
          <li>
            {i === 0
              ? "1,000 미만"
              : i === 7
                ? "7,000 이상"
                : (i * 1000).toLocaleString("ko") +
                  " 이상 " +
                  ((i + 1) * 1000).toLocaleString("ko") +
                  " 미만"}
            <b>{count.toLocaleString("ko")}곳</b>
            <span class="track">
              <span style:width={(100 * count) / Math.max(...stats.bins) + "%"}
              ></span>
            </span>
          </li>
        {/each}
      </ul>
      <small>
        단위는 만 원입니다. 가입자 10명 미만, 소득 상한 근접 및 산출 불가
        사업장을 제외합니다.
      </small>
    {:else if failed}<p>자료를 불러오지 못했습니다.</p>
    {:else if selected}<p>연봉 비교 대상이 30곳 미만입니다.</p>
    {:else}<p>분포를 불러오고 있어요.</p>{/if}
  </section>
  <section class="comparison">
    <h2>연봉 중앙값 순위</h2>
    <div class="pick">
      <select aria-label="비교 대상" bind:value={dimension}>
        <option value="industry">업종별</option><option value="region">
          지역별
        </option>
      </select>
      <select aria-label="중앙값 순서" bind:value={direction}>
        <option value="desc">높은 순 ↓</option><option value="asc">
          낮은 순 ↑
        </option>
      </select>
    </div>
    <p>
      {dimension === "region"
        ? meta.labels[group] || "전체 업종"
        : area || "전국"} 기준입니다. 항목을 누르면 분포와 사업장 순위가 바뀝니다.
    </p>
    {#each comparisons as item (item.key)}
      <button
        aria-pressed={(dimension === "region" ? area : group) === item.key}
        onclick={() =>
          dimension === "region" ? choose(item.key) : (group = item.key)}
      >
        <span>
          {item.rank}위　{item.label}
          <small>{item.count.toLocaleString("ko")}곳</small>
        </span>
        <b>{(item.value * 100).toLocaleString("ko")}만 원</b>
        <span class="track">
          <span style:width={(item.value / 80) * 100 + "%"}></span>
        </span>
      </button>
    {:else}<p>비교 가능한 표본이 부족합니다.</p>{/each}
  </section>
</div>

<style>
  .panels section {
    min-width: 0;
  }
  .track {
    grid-column: 1/-1;
    position: relative;
    height: 6px;
    background: #e4eeed;
    border-radius: 6px;
  }
  .track span {
    position: absolute;
    background: #0b816d;
    height: 100%;
    border-radius: 6px;
  }
  .track.signed::after {
    content: "";
    position: absolute;
    left: 50%;
    height: 10px;
    top: -2px;
    border-left: 1px solid #546875;
  }
  .track .negative {
    background: #ae542c;
  }
  .distribution ul {
    list-style: none;
    padding: 0;
  }
  .distribution li,
  .comparison button {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: 6px;
    padding: 10px 0;
    font-size: 15px;
    text-align: left;
  }
  .comparison button {
    width: 100%;
    padding: 10px;
    border: 0;
    border-radius: 8px;
  }
  .comparison button[aria-pressed="true"] {
    background: #d6f4eb;
    color: #075344;
  }
  .comparison button:hover {
    background: #eef6f5;
  }
  .median {
    font-size: 30px;
    color: #06735c;
  }
  .distribution p {
    margin-bottom: 0;
  }
  .comparison p {
    font-size: 14px;
  }
  .tabs {
    flex-wrap: wrap;
  }
  .tabs button {
    min-width: 105px;
  }
  .track span {
    left: 0;
  }
  .result .track {
    grid-column: 2/-1;
  }

  .panels {
    display: grid;
    grid-template-columns: 1fr 1.12fr;
    gap: 22px;
    align-items: start;
  }
  .panels section {
    padding: 24px;
    border: 1px solid #dfebe9;
    border-radius: 22px;
    background: white;
  }
  .panels .map {
    background:
      radial-gradient(#c3e3df 1px, transparent 1px) 0 0/17px 17px,
      #e5f5f4;
  }
  .tiles {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 6px;
    padding: 18px 0;
  }
  .tiles button {
    padding: 0;
    min-height: 52px;
    border: 1px solid #aedace;
    box-shadow: 0 4px #b6dace;
    margin-bottom: 4px;
  }
  button[aria-pressed="true"] {
    background: #087963;
    color: white;
    border-color: #087963;
  }
  .pick,
  .tabs,
  .map a {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .pick {
    flex-wrap: wrap;
  }
  .pick strong,
  .pick h2 {
    margin: 0 auto 0 0;
  }
  .pick strong {
    margin-left: auto;
    margin-right: 0;
  }
  .tabs {
    margin: 16px 0;
  }
  .tabs button {
    flex: 1;
    padding: 12px 3px;
  }
  .result {
    display: grid;
    grid-template-columns: 1.3em minmax(0, 1fr) auto;
    gap: 8px;
    border-bottom: 1px solid #edf0f4;
    padding: 13px 0;
    align-items: center;
  }
  .result b,
  .map a {
    color: #06735c;
    font-weight: 700;
  }
  .ranks p {
    margin: 16px 0 0;
    font-size: 14px;
  }
  @media (max-width: 850px) {
    .panels {
      grid-template-columns: 1fr;
    }
    .panels section {
      padding: 14px;
    }
    .tiles {
      grid-template-rows: repeat(7, minmax(44px, auto));
      gap: 5px;
    }
    .tiles button {
      min-height: 44px;
      line-height: 1.25;
      font-size: 13px;
    }
    .result,
    .result strong,
    .tabs button {
      font-size: 13px;
    }
    .pick h2 {
      font-size: 18px;
    }
    .pick select {
      max-width: 58%;
    }
  }
</style>
