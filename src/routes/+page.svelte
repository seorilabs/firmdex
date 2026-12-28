<script lang="ts">
  import { replaceState } from "$app/navigation";
  import { onMount } from "svelte";
  import {
    Search,
    Bookmark,
    Shuffle,
    BookOpen,
    Scale,
    Compass,
    ArrowRight,
    Info,
  } from "@lucide/svelte";
  import { page as route } from "$app/state";
  import Seo from "../Seo.svelte";
  import Building from "../Building.svelte";
  import "./style.css";
  import Insights from "../Insights.svelte";
  import Ranking from "../Ranking.svelte";
  import Reports from "../Reports.svelte";
  import Advertising from "../Advertising.svelte";
  const base = import.meta.env.VITE_PREFIX || "";
  const page = $derived(
    route.params.id ? "report" : (route.params.section ?? ""),
  );
  const meta = $derived(route.data.meta);
  let legacyId = $state<string | null>();
  const report = $derived(
    route.data.filing ??
      route.data.featured?.find((r: any) => r.id === legacyId),
  );
  let missing = $state(false);
  let q = $state(""),
    r = $state(""),
    g = $state(""),
    n = $state(""),
    sort = $state(""),
    p = $state("");
  let items: any[] = $state([]),
    details: any[] = $state([]),
    recent: any[] = $state([]),
    saved: string[] = $state([]),
    pair: string[] = $state([]);
  let msg = $state(""),
    notice = $state(""),
    more = $state(false),
    limit = $state(24),
    start = $state(0);
  let worker: Worker, timer: any;
  const pay = (v: number) =>
    v ? (v * 100).toLocaleString("ko") + "만원" : "비공개";
  const count = (v: number) =>
    v ? v.toLocaleString("ko") + "명" : "10명 미만";
  const url = (id: string) => base + "/company/?id=" + id;
  const money = (v: number) => (v ? "약 " + pay(v) : "산출 제외");
  function load(k: string) {
    try {
      return JSON.parse(localStorage.getItem(k) || "[]").filter((x: string) =>
        /^[0-9a-f]{24}$/.test(x),
      );
    } catch {
      return [];
    }
  }
  function store(k: string, v: string[]) {
    try {
      localStorage.setItem(k, JSON.stringify(v));
    } catch {
      notice = "브라우저 저장 공간을 사용할 수 없습니다.";
    }
  }
  const toggle = (a: string[], id: string) =>
    a.includes(id) ? a.filter((x) => x !== id) : [id, ...a];
  function save(id: string) {
    saved = toggle(saved, id);
    store("saved", saved);
    if (page === "collection") items = items.filter((a) => a[0] !== id);
  }
  function versus(id: string) {
    pair = toggle(pair, id).slice(0, 2);
    store("pair", pair);
  }
  async function data(file: string) {
    const res = await fetch(base + "/data/" + file + ".json");
    if (res.status === 404) return {};
    if (!res.ok) throw Error();
    return res.json();
  }
  async function read(id: string) {
    if (!/^[a-f0-9]{24}$/.test(id)) return null;
    return (await data("d" + id.slice(0, 3)))[id];
  }
  function search(add = false) {
    clearTimeout(timer);
    worker?.terminate();
    more = false;
    msg = "검색 중…";
    items = [];
    if (!add) limit = 24;
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries({ q, g, r, n, p, sort }))
      if (value) params.set(key, value);
    replaceState(
      location.pathname + (params.size ? "?" + params : ""),
      route.state,
    );
    if (!sort && !q && g === "" && r === "" && !p && !n && !page) {
      msg = "";
      return;
    }
    timer = setTimeout(() => {
      worker = new Worker(new URL("../search.ts", import.meta.url), {
        type: "module",
      });
      worker.onmessage = ({ data }) => {
        items = data.list || [];
        more = data.more;
        msg = data.error
          ? "자료를 불러오지 못했어요."
          : data.hint
            ? "회사 이름을 두 글자 이상 입력하세요."
            : items.length
              ? ""
              : "검색 결과가 없어요.";
      };
      worker.postMessage({
        q: q.trim(),
        areas:
          r === ""
            ? []
            : Array.from(
                meta.areas.find((x: any) => x.ids.includes(Number(r)))?.ids ?? [
                  Number(r),
                ],
              ),
        g,
        n,
        p,
        sort,
        salaries: Array.from(meta.salaries),
        total: meta.total,
        limit,
      });
    }, 200);
  }
  async function init() {
    const params = new URLSearchParams(location.search);
    saved = load("saved");
    pair = load("pair");
    if (page === "report") {
      legacyId = params.get("id");
      missing = !report;
    }
    start = Math.floor(Date.now() / 86400000) % 116;
    if (page === "company" || page === "compare") {
      msg = "불러오는 중…";
      let ids = (page === "company" ? ["id"] : ["a", "b"]).map(
        (k) => params.get(k) || "",
      );
      details = (await Promise.all(ids.map(read))).filter(Boolean);
      if (details.length !== ids.length) {
        details = [];
        missing = true;
        msg = "이번 자료에서 해당 사업장을 찾지 못했어요.";
        return;
      }
      if (page === "company")
        store(
          "recent",
          [ids[0], ...load("recent").filter((x: string) => x !== ids[0])].slice(
            0,
            4,
          ),
        );
    } else if (page === "collection") {
      for (let i = 0; i < saved.length; i += 12)
        items.push(
          ...(await Promise.all(saved.slice(i, i + 12).map(read)))
            .filter(Boolean)
            .map((d) => d[0]),
        );
      if (!items.length) {
        msg = "아직 수집한 사업장이 없어요.";
        return;
      }
    } else if (
      page === "search" ||
      (!page &&
        ["q", "g", "r", "n", "p", "sort"].some((key) => params.has(key)))
    ) {
      q = params.get("q") || "";
      g = params.get("g") || "";
      r = params.get("r") || "";
      if (r)
        r = String(
          meta.areas.find((a: any) => a.ids.includes(Number(r)))?.ids[0] ?? r,
        );
      n = params.get("n") || "";
      p = params.get("p") || "";
      const direction = params.get("sort");
      sort = direction === "asc" || direction === "desc" ? direction : "";
      search();
      return;
    } else if (!page)
      recent = (await Promise.all(load("recent").map(read)))
        .filter(Boolean)
        .map((d) => d[0]);
    msg = "";
  }
  onMount(() => {
    init().catch(() => (msg = "자료를 불러오지 못했어요."));
    return () => {
      clearTimeout(timer);
      worker?.terminate();
    };
  });
  let active = $derived(
    page === "search" ||
      !!sort ||
      !!q ||
      g !== "" ||
      r !== "" ||
      p !== "" ||
      n !== "",
  );
</script>

<Seo
  section={page}
  company={page === "company" ? details[0]?.[0] : null}
  {report}
  comparison={route.data.comparison}
  namesake={route.data.namesake}
  {missing}
  month={meta.months[0]}
/>
{#snippet art(a: any)}
  <Building g={a[4]} seed={parseInt(a[0].slice(0, 2), 16)} n={a[5]} />
{/snippet}
{#snippet actions(a: any)}
  <button
    class:chosen={saved.includes(a[0])}
    aria-pressed={saved.includes(a[0])}
    onclick={() => save(a[0])}
  >
    <Bookmark
      size={17}
      fill={saved.includes(a[0]) ? "currentColor" : "none"}
    />{saved.includes(a[0]) ? "수집됨" : "수집"}
  </button>
  {#if page !== "compare"}<button
      class:chosen={pair.includes(a[0])}
      aria-pressed={pair.includes(a[0])}
      onclick={() => versus(a[0])}
    >
      <Scale size={17} />{pair.includes(a[0]) ? "선택됨" : "비교"}
    </button>{/if}
{/snippet}
{#snippet grid(rows: any[])}
  <div class="grid">
    {#each rows as a}
      <article>
        <a href={url(a[0])}>
          <div
            class="art"
            style:background={[
              "#efeaff",
              "#e1efff",
              "#fff1ce",
              "#ffe7e6",
              "#e3eeff",
              "#ffeadc",
              "#e8e9fb",
              "#d9f4f6",
              "#ffe7ef",
              "#ffefd9",
              "#f5e6ff",
              "#dff5ee",
            ][a[4]]}
          >
            <b>{meta.labels[a[4]]}</b>{@render art(a)}
          </div>
          <div class="body">
            <h3>{a[1]}</h3>
            <small>{meta.regions[a[2]]} {a[3]}</small>
            <div class="line">추정 평균 연봉<strong>{pay(a[6])}</strong></div>
            <div class="line">
              국민연금 가입자<strong>{count(a[5])}</strong>
            </div>
          </div>
        </a>
        <div class="actions">{@render actions(a)}</div>
      </article>
    {/each}
  </div>
{/snippet}
<div data-sveltekit-reload>
  <header>
    <nav>
      <a class="brand" href={base + "/"}>
        <i><BookOpen size={23} /></i>기업도감
      </a><a class="explore-link" href={base + "/"}>
        <Compass size={18} />탐색
      </a><a href={base + "/ranking/"}> 기업 순위 </a><a
        href={base + "/insights/"}
        aria-label="기업 인사이트"
      >
        <span><span class="insights-prefix">기업{" "}</span>인사이트</span>
      </a><a class="collection-link" href={base + "/collection/"}>
        <Bookmark size={18} />내 도감 {saved.length || ""}
      </a><a href={base + "/about/"} aria-label="데이터 안내">
        <Info size={20} />
      </a>
    </nav>
  </header>
  <main>
    {#if !page || page === "search"}
      <section class="hero">
        <div class="scene">
          {#each [2, 1, 0, 11, 5] as x, i}<div class={"tower t" + i}>
              <Building g={x} n={i === 2 ? 150 : 450} />
            </div>{/each}
        </div>
        <div class="copy">
          <small>✦ &nbsp; FIRMDEX &nbsp; / &nbsp; 기업 탐험</small>
          <h1>어떤 회사가 궁금하세요?</h1>
          <p>
            전국 {meta.total.toLocaleString("ko") + "개 "}사업장의 규모와 추정
            연봉을 한눈에.
          </p>
          <form action={base + "/search/"}>
            {#each Object.entries({ g, n, r, p, sort }) as [key, value]}<input
                type="hidden"
                name={key}
                {value}
              />{/each}<Search color="#12866e" /><input
              aria-label="기업명"
              name="q"
              placeholder="회사 이름으로 검색"
              bind:value={q}
              oninput={() => search()}
            /><button>검색</button>
          </form>
        </div>
      </section>
      <div class="filters">
        <select aria-label="업종" bind:value={g} onchange={() => search()}>
          <option value="">
            전체 업종
          </option>{#each meta.labels as x, i}<option value={String(i)}>
              {x}
            </option>{/each}
        </select>
        <select aria-label="지역" bind:value={r} onchange={() => search()}>
          <option value="">전국</option>{#each meta.areas as a}<option
              value={String(a.ids[0])}
            >
              {a.name}
            </option>{/each}
          {#if meta.regions.includes("미상")}<option
              value={String(meta.regions.indexOf("미상"))}
            >
              미상
            </option>{/if}
        </select>
        <select
          aria-label="가입자 규모"
          bind:value={n}
          onchange={() => search()}
        >
          <option value="">
            가입자 규모
          </option>{#each [10, 30, 100, 300, 1000] as x}<option
              value={String(x)}
            >
              {x}명 이상
            </option>{/each}
        </select>
        <select aria-label="추정 연봉" bind:value={p} onchange={() => search()}>
          <option value="">
            추정 연봉
          </option>{#each [30, 40, 50, 60, 70] as x}<option value={String(x)}>
              {x * 100}만원 이상
            </option>{/each}
        </select>
        <select
          aria-label="사업장 정렬"
          bind:value={sort}
          onchange={() => search()}
        >
          <option value="">기본순</option>
          <option value="desc">연봉 높은 순</option>
          <option value="asc">연봉 낮은 순</option>
        </select>
        {#if active}<a href={base + "/"}>초기화</a>{/if}
      </div>
      {#if !active}
        <div class="heading">
          <h2><Compass />오늘의 발견</h2>
          <button onclick={() => (start = (start + 4) % 116)}>
            <Shuffle size={16} />다시 뽑기
          </button>
        </div>
        {@render grid(meta.featured.slice(start, start + 4))}
        <a class="trip" href={base + "/ranking/"}>
          <Compass />연봉과 사업장 순위 <ArrowRight />
        </a>
        <a class="trip" href={base + "/insights/"}>
          기업 인사이트 · 연봉과 실적 비교 <ArrowRight />
        </a>
        <Reports {base} reports={route.data.featured} />
        <h2>업종별 탐험</h2>
        <div class="industries">
          {#each meta.labels as x, i}<a href={base + "/search/?g=" + i}>
              <Building g={i} />{x}
            </a>{/each}
        </div>
        {#if recent.length}<h2>최근 본 사업장</h2>
          {@render grid(recent)}{/if}
      {:else}{#if q.trim().length >= 2}<Reports
            {base}
            reports={route.data.featured}
            query={q}
          />{/if}
        <h2>사업장 검색 결과</h2>
        {#if sort}<p>
            추정 평균 연봉 기준입니다. 가입자 10명 미만, 소득 상한에 가깝거나
            계산할 수 없는 사업장은 제외합니다. 근무시간에 따라 금액이 달라질 수
            있습니다.
          </p>{/if}
        {@render grid(items)}
        {#if more}<button
            onclick={() => {
              limit += 24;
              search(true);
            }}
          >
            더 보기
          </button>{/if}
      {/if}
    {:else if page === "insights"}<Insights {base} {meta} />
    {:else if page === "ranking"}<Ranking
        {meta}
        {base}
        annual={route.data.annual}
        medians={route.data.medians}
      />
    {:else if page === "report"}{#if route.params.id || legacyId !== undefined}<Reports
          {base}
          detail
          f={report}
          comparison={route.data.comparison}
        />{/if}
    {:else if page === "collection"}<h1>내 도감</h1>
      <p>이 브라우저에 수집한 사업장입니다.</p>
      {@render grid(items)}
    {:else if page === "about"}
      <section class="about">
        <h1>데이터 읽는 법</h1>
        <h2>사업장과 가입자</h2>
        <p>
          <a href="https://www.data.go.kr/data/15083277/fileData.do">
            국민연금공단 가입 사업장 내역
          </a>을 매월 가공합니다. 같은 회사의 지점이 따로 표시될 수 있습니다.
          가입자 수는 실제 직원 수와 다르며 취득과 상실에는 납부 재개와 예외가
          포함됩니다.
        </p>
        <h2>추정 평균 연봉</h2>
        <p>
          당월 고지금액을 가입자 수와 해당 월 보험료율로 나누고 12를 곱해
          100만원 단위로 반올림합니다. 실제 지급액과 다릅니다. 2025년 보험료율은
          9%, 2026년은 9.5%입니다. 기준소득월액 범위는 2025년 7월부터
          40만~637만원, 2026년 7월부터 41만~659만원입니다.
        </p>
        <p>
          전년도 소득 반영, 신고 시차, 소득 상한과 고지 인원 차이로 오차가
          생깁니다. 10명 미만이나 범위를 벗어난 추정치는 공개하지 않습니다. 상한
          부근은 실제보다 낮게 보일 수 있습니다.
        </p>
        <h2>비교와 추이</h2>
        <p>
          업종명으로 분류한 12개 그룹과 가입자 규모(10~29명, 30~99명, 100~299명,
          300~999명, 1,000명 이상)가 같은 곳 중 추정액이 유효하고 상한 부근을
          제외한 30곳 이상에서 해당 추정액 이상인 비율을 올림합니다. 명칭이나
          주소가 달라지거나 연결이 불확실한 달은 비웁니다.
        </p>
        <h2>기업 공시와 지역 순위</h2>
        <p>
          금융감독원 OpenDART 직원 현황과 사업보고서 원문을 확인한 기업의 전사
          평균 급여를 표시합니다. 사업장과 법인의 집계 범위가 다르므로 공시값을
          국민연금 추정 순위에 합치지 않습니다. 공시 페이지의 중앙값과 순위는
          업종 구분 없이 같은 사업연도 공시끼리 계산하고, 30곳 미만이면 표시하지
          않습니다.
        </p>
        <p>
          지역 순위는 지표별 유효 표본 30곳 이상에서 선택한 순서로 최대 100곳을
          표시합니다. 가입자 증가율과 순증 인원은 전년 동월 대비 변화입니다.
          연봉 중앙값은 사업장마다 같은 비중을 두고 계산합니다. 같은 값에는 같은
          순위를 부여합니다. 강원과 전북의 옛 명칭을 합산하며 지역 미상은 전국
          순위에만 포함합니다.
        </p>
        <h2>광고와 개인정보</h2>
        <p>
          광고 기능을 운영하는 경우 사업장 상세 하단에서 동의한 뒤에만 Google
          AdSense에 연결합니다. Google은 쿠키와 IP 주소, 기기 정보 등을 광고
          제공과 측정에 이용할 수 있습니다. 선택은 이 브라우저에 저장하며 같은
          위치에서 철회할 수 있습니다. 기존 쿠키는 브라우저에서 삭제할 수
          있습니다. <a
            href="https://policies.google.com/technologies/partner-sites"
          >
            Google의 정보 이용 안내
          </a>
        </p>
        <h2>수집과 정정</h2>
        <p>
          수집과 비교 선택, 최근 본 사업장 ID는 이 브라우저에 저장됩니다. 사이트
          데이터 삭제 시 사라집니다. 정정 요청은 사업장 페이지 주소와 사유를 <a
            href="mailto:cs@seorilabs.com"
          >
            cs@seorilabs.com
          </a>으로 보내 주세요.
        </p>
        <p>반영 월 · {meta.months.join(" · ")}</p>
      </section>
    {:else if details.length}
      <h1>{details.length === 2 ? "기업 대결" : "사업장 상세"}</h1>
      <div class:compare={details.length === 2}>
        {#each details as [a, ind, hist, rank, total]}
          <section class="detail">
            <div class="picture">{@render art(a)}</div>
            <small>
              {meta.regions[a[2]]}
              {a[3]} · {ind && !ind.includes("BIZ_NO") ? ind : "업종 미상"}
            </small>
            <h2>{a[1]}</h2>
            <p>
              <a href={base + "/insights/#chart=2&id=" + a[0]}>
                가입자 변화와 추정 연봉 비교 ↗
              </a>
            </p>
            <div class="actions">{@render actions(a)}</div>
            <div class="line">추정 평균 연봉<strong>{money(a[6])}</strong></div>

            <div class="line">
              국민연금 가입자<strong>{count(a[5])}</strong>
            </div>
            <div>
              {#if a[7]}<p>
                  소득 상한에 가까워 실제보다 낮을 수 있어요.
                </p>{/if}{#if rank}<p>
                  {meta.labels[a[4]]} 업종의 유사 규모 {total.toLocaleString()}곳
                  중 추정 연봉 상위 {rank}%
                </p>{/if}
            </div>
            <div>
              {#if hist.length}
                <h3>가입자 추이</h3>
                <p>{meta.months[12]} ~ {meta.months[0]} · 단위 명</p>
                <div class="bars">
                  {#each [a[5], ...hist].reverse() as v, i}<div
                      title={meta.months[12 - i] + ": " + (v || "자료 없음")}
                      style:height={((v || 0) * 100) / Math.max(a[5], ...hist) +
                        "%"}
                    ></div>{/each}
                </div>
                <p>
                  {hist[11]
                    ? "전년 동월 대비 " +
                      ((a[5] / hist[11] - 1) * 100).toFixed(1) +
                      "%"
                    : "전년 비교 자료 없음"}
                </p>
                <details>
                  <summary>
                    월별 가입자 수
                  </summary>{#each [a[5], ...hist] as v, i}<div class="line">
                      {meta.months[i]}<strong>{v ? count(v) : "–"}</strong>
                    </div>{/each}
                </details>
              {:else}<p>10명 미만은 급여와 이력을 공개하지 않습니다.</p>{/if}
            </div>
          </section>
        {/each}
      </div>
      <p>
        국민연금 추정치로 실제 급여와 직원 수는 다를 수 있습니다. <a
          href={base + "/about/"}
        >
          산식 보기
        </a>
      </p>
      {#if page === "company"}<Advertising />{/if}
      {#if details.length === 2}<button
          onclick={async () => {
            try {
              await navigator.clipboard.writeText(location.href);
              notice = "주소를 복사했습니다.";
            } catch {
              notice = "브라우저 주소를 복사하세요.";
            }
          }}
        >
          비교 주소 복사
        </button>{/if}
    {/if}
    {#if msg && (active || page)}<p role="status">
        {msg} <a href={base + "/"}>처음으로</a>
        <button onclick={() => location.reload()}>다시 시도</button>
      </p>{/if}
    {#if notice}<p role="status">{notice}</p>{/if}
    <footer>
      <a href={base + "/explore/"}>지역 및 업종 색인</a> · 기업도감 · Firmdex
      &nbsp; | &nbsp; 국민연금공단 {meta.months[0] || ""} 기준 · 실제 지급액과 다를
      수 있습니다. <a href={base + "/about/"}>출처와 산식</a>
    </footer>
  </main>
  {#if pair.length && page !== "compare"}<aside>
      <a
        href={pair.length === 2
          ? base + "/compare/?a=" + pair[0] + "&b=" + pair[1]
          : base + "/"}
      >
        <Scale size={18} />{pair.length === 2
          ? "두 곳 비교하기"
          : "비교할 한 곳 더 선택"}
        <ArrowRight size={18} />
      </a><button
        onclick={() => {
          pair = [];
          store("pair", []);
        }}
      >
        취소
      </button>
    </aside>{/if}
</div>
