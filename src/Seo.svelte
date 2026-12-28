<script lang="ts">
  import site from "./site.json";
  let { section, company, report, comparison, namesake, missing, month } =
    $props();
  const base = import.meta.env.VITE_PREFIX || "";
  const root = site.origin + base + "/";
  const pages: Record<string, [string, string]> = {
    "": [
      "기업도감 · Firmdex",
      "국민연금 공개 자료로 전국 사업장의 규모와 추정 평균 연봉을 탐색하고, 기업 공시의 평균 급여와 재무 정보를 확인하세요.",
    ],
    about: [
      "데이터 읽는 법",
      "국민연금 가입자 수와 직원 수의 차이, 추정 연봉 산식과 한계, 공시 급여의 출처를 안내합니다.",
    ],
    insights: [
      "기업 인사이트",
      "공시 기업의 연봉과 근속연수, 매출과 영업이익률, 직원 수와 국민연금 가입자 변화를 그래프로 비교하세요.",
    ],
    ranking: [
      "공시 기업 연봉과 사업장 순위",
      "사업보고서에 공시된 1인 평균 급여와 지역, 업종, 규모별 국민연금 사업장 순위를 최대 100곳까지 비교하세요.",
    ],
    search: [
      "사업장 검색",
      "기업명과 지역, 업종, 가입자 규모, 추정 연봉으로 사업장을 찾아보세요.",
    ],
    collection: ["내 도감", "이 브라우저에 수집한 사업장을 확인하세요."],
    compare: [
      "기업 대결",
      "두 사업장의 국민연금 가입자 수와 추정 평균 연봉을 비교하세요.",
    ],
    company: [
      "사업장 상세",
      "사업장의 국민연금 가입자 추이와 추정 평균 연봉을 확인하세요.",
    ],
    report: [
      "기업 공시",
      "사업보고서에 공시된 평균 급여와 직원 수, 재무제표를 확인하세요.",
    ],
  };
  const title = $derived(
    section
      ? (report
          ? report.name +
            (namesake ? " (" + report.id + ")" : "") +
            " 평균 급여와 직원 수 · " +
            report.year +
            "년 공시"
          : (company?.[1] ?? pages[section][0])) +
          " · " +
          site.name
      : pages[""][0],
  );
  const description = $derived(
    report
      ? report.name +
          "의 " +
          report.year +
          "년 1인 평균 급여는 " +
          (report.salary * 100).toLocaleString("ko") +
          "만원, 직원 수는 " +
          report.employees.toLocaleString("ko") +
          "명입니다. " +
          (comparison
            ? "같은 해 공시 기업 " +
              comparison.count.toLocaleString("ko") +
              "곳 중 급여 " +
              comparison.salary.rank.toLocaleString("ko") +
              "위입니다. "
            : "") +
          "평균 근속연수와 재무제표도 확인하세요."
      : (section === "ranking" ? month + " 기준, " : "") + pages[section][1],
  );
  const canonical = $derived(
    company
      ? root + "company/?id=" + company[0]
      : report
        ? root + "report/" + report.id + "/"
        : !section
          ? root
          : ["about", "ranking", "insights"].includes(section)
            ? root + section + "/"
            : null,
  );
  const schema = JSON.stringify({
    "@context": "https://schema.org",
    "@type": "WebSite",
    name: site.name,
    alternateName: site.alternateName,
    url: root,
  }).replaceAll("<", "\\u003c");
</script>

<svelte:head>
  <title>{title}</title>
  <meta name="description" content={description} />
  <link rel="icon" href={base + "/favicon.svg"} type="image/svg+xml" />
  <meta property="og:site_name" content={site.name} />
  <meta property="og:title" content={title} />
  <meta property="og:description" content={description} />
  <meta property="og:type" content="website" />
  <meta property="og:locale" content="ko_KR" />
  <meta property="og:image" content={root + "share.png"} />
  <meta name="twitter:card" content="summary_large_image" />
  {#if canonical}
    <link rel="canonical" href={canonical} />
    <meta property="og:url" content={canonical} />
  {:else if missing || ["collection", "compare", "search"].includes(section)}
    <meta name="robots" content="noindex" />
  {/if}
  {#if !section}
    {@html '<script type="application/ld+json">' + schema + "</" + "script>"}
  {/if}
</svelte:head>
