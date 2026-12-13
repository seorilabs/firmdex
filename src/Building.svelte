<script lang="ts">
  let { g = 0, seed = 5, n = 1000 } = $props();
  const colors = [
    "#9874ec",
    "#4084ef",
    "#ffb234",
    "#ff747a",
    "#679aff",
    "#e57e47",
    "#6179cc",
    "#0097ad",
    "#f46794",
    "#f59545",
    "#a363df",
    "#19ae94",
  ];
  let c = $derived(colors[g]);
  let h = $derived((n >= 300 ? 50 : n >= 30 ? 36 : 24) + (seed % 4) * 3);
</script>

<svg viewBox="0 0 220 156" aria-hidden="true" style:color={c}>
  <ellipse cx="113" cy="129" rx="85" ry="13" fill="#254675" opacity=".12" />
  <path d="M19 104 110 70 201 104V114L110 150 19 114" fill="#6baf97" />
  <path d="M19 104 110 70 201 104 110 140Z" fill="#a5df96" />
  <path d="M40 103 109 78 179 103 110 132Z" fill="#faf5dd" />
  {#each [34, 51, 169, 186, 155] as x, i}
    <g
      transform="translate({x},{i === 0 || i === 3 ? 104 : i === 4 ? 119 : 91})"
    >
      <rect x="-2" y="-17" width="4" height="20" fill="#94664d" /><ellipse
        cy="-17"
        rx="9"
        ry={13 + ((seed + i) % 7)}
        fill={i % 2 ? "#24aa84" : "#3cc586"}
      /><ellipse cx="-3" cy="-21" rx="4" ry="8" fill="#8be695" />
    </g>
  {/each}
  {#each [0, 1, 5, 6, 7].includes(g) ? [[87, 103, 24, h * 0.75], [133, 101, 25, h + 9], [110, 117, 21, h * 0.5]] : [[110, 112, 42, h]] as [x, y, w, t], i}
    <g transform="translate({x} {y})">
      <path
        d="M{-w} {-w * 0.4} 0 0 {w} {-w * 0.4}v{-t}l{-w} {-w * 0.4} {-w} {w *
          0.4}Z"
        fill="#fffaf0"
      />
      <path d="M0 0 {w} {-w * 0.4}v{-t}L0 {-t}Z" fill="#bacfe3" />
      {#each [-1, 1] as d}
        <g transform="matrix({d} -.4 0 1 0 0)">
          {#each Array(Math.max(1, Math.floor((t - 5) / 10))) as _, j}
            <rect
              x="3"
              y={-t + 5 + j * 10}
              width={w - 6}
              height="5"
              rx="1"
              fill={d === 1 ? "#38597e" : "#70bce3"}
            />
          {/each}
          {#if g === 2 || g === 4}{#each [6, 15, 24, 33] as a}<rect
                x={a}
                y={-t}
                width="5"
                height={t}
                fill="#fff"
              />{/each}{/if}
          <rect width={w + 2} x="0" y={-t - 4} height="6" fill={c} />
        </g>
      {/each}
      <g transform="translate(0 {-t - 4})">
        <path
          d="M{-w - 2} {-w * 0.4} 0 {-w * 0.8} {w + 2} {-w * 0.4} 0 0Z"
          fill={c}
        />
        {#if [0, 2, 4, 9].includes(g)}
          <path
            d="M{-w - 2} {-w * 0.4} 0 {-w * 0.4 - 23} {w + 2} {-w * 0.4} 0 0Z"
            fill={c}
          />
          <path d="M0 {-w * 0.4 - 23} {w + 2} {-w * 0.4} 0 0Z" opacity=".19" />
          {#if g === 0}<path
              d="M0 -31v-15"
              stroke="#544174"
              stroke-width="2"
            /><path d="M0 -46l14 4-14 5" fill="#ff7679" />{/if}
        {:else if g === 3}<path
            d="M-4 -32h8v7h7v8H4v7h-8v-7h-7v-8h7Z"
            fill="white"
          />
        {:else if g === 5}<path
            d="M0 -8v-25"
            stroke="#6a7587"
            stroke-width="10"
          /><path d="M0 -25v-5" stroke="white" stroke-width="10" />
        {:else}<path
            d="M-13 -9 0 -14 13 -9 0 -4Z"
            fill="white"
            opacity=".65"
          />{/if}
      </g>
    </g>
  {/each}
  <path
    d="M77 120l10 4m4 2 10 4"
    stroke="white"
    stroke-width="3"
    stroke-linecap="round"
  />
</svg>

<style>
  svg {
    display: block;
    width: 100%;
    height: 100%;
    overflow: visible;
  }
</style>
