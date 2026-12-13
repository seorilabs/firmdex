<script lang="ts">
  import { onMount } from "svelte";
  import { MapPin, ArrowRight } from "@lucide/svelte";
  let { meta, base } = $props();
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
    metric = $state(0),
    tables: any = $state(null),
    failed = $state(false);
  let current = $derived(meta.areas.find((a: any) => a.name === area));
  let result = $derived(tables?.[group]?.[metric]);
  let token = 0;
  async function choose(name: string) {
    area = name;
    tables = null;
    failed = false;
    const id = ++token;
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
  onMount(() => {
    choose("");
  });
  const metrics = ["가입자 수", "가입자 증가율", "추정 평균 연봉"];
  function format(v: number) {
    return metric === 0
      ? v.toLocaleString("ko") + "명"
      : metric === 1
        ? (v > 0 ? "+" : "") + (v / 10).toFixed(1) + "%"
        : (v * 100).toLocaleString("ko") + "만원";
  }
</script>

<h1>지역 탐험</h1>
<p>지역을 골라 우리 동네 사업장의 규모와 변화를 살펴보세요.</p>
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
    <a href={base + "/search/?r=" + (current?.ids[0] ?? "") + "&g=" + group}>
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
      {#each metrics as label, i}<button
          aria-pressed={metric === i}
          onclick={() => (metric = i)}
        >
          {label}
        </button>{/each}
    </div>
    <div aria-live="polite">
      {#if failed}<button onclick={() => choose(area)}>다시 시도</button>
      {:else if result}
        <small>
          {meta.months[0]} 기준 · 대상 {result.count.toLocaleString("ko")}곳
        </small>
        {#if result.count < 30}<p>
            비교 대상이 30곳 미만입니다. 다른 지역이나 업종을 선택해 주세요.
          </p>
        {:else}
          {#each result.rows as [rank, value, id, name]}
            <a class="result" href={base + "/company/?id=" + id}>
              <b>{rank}</b><span>{name}</span><strong>{format(value)}</strong>
            </a>
          {/each}
          {#if result.tied}<small>
              같은 순위 중 일부만 포함해 10곳을 표시합니다.
            </small>{/if}
        {/if}
      {:else}<p>순위를 불러오고 있어요.</p>{/if}
    </div>
    <p>
      {metric === 1
        ? "전년 동월과 이번 달 가입자가 모두 30명 이상인 사업장의 증감률입니다. 소수점 첫째 자리에서 같은 값은 공동 순위입니다."
        : metric === 2
          ? "가입자 10명 이상 중 소득 상한에 가깝거나 추정할 수 없는 사업장은 제외합니다. 실제 지급액과 다를 수 있습니다."
          : "가입자 10명 이상인 사업장을 비교합니다. 국민연금 가입자 수는 직원 수와 다를 수 있습니다."}
    </p>
  </section>
</div>

<style>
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
