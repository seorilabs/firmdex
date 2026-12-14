<script lang="ts">
  import { onMount, tick } from "svelte";
  const client = import.meta.env.VITE_ADSENSE_CLIENT;
  const slot = import.meta.env.VITE_ADSENSE_SLOT;
  const enabled =
    import.meta.env.VITE_ADSENSE_APPROVED === "true" &&
    /^ca-pub-\d{16}$/.test(client) &&
    /^\d{10}$/.test(slot);
  const key = "firmdex-ad-consent-v1";
  let consent = $state(""),
    failed = $state(false),
    requested = false;
  async function request() {
    if (!enabled || requested || consent !== "yes") return;
    requested = true;
    await tick();
    const script = document.createElement("script");
    script.async = true;
    script.crossOrigin = "anonymous";
    script.src =
      "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=" +
      client;
    script.onerror = () => (failed = true);
    script.onload = () => {
      if (consent !== "yes") return;
      try {
        ((window as any).adsbygoogle ||= []).push({});
      } catch {
        failed = true;
      }
    };
    document.head.appendChild(script);
  }
  function decide(value: string) {
    const reload = consent === "yes";
    consent = value;
    try {
      localStorage.setItem(key, value);
    } catch {}
    if (reload) location.reload();
    else if (value === "yes") request();
  }
  onMount(() => {
    if (!enabled) return;
    try {
      consent = localStorage.getItem(key) || "";
    } catch {}
    if (consent === "yes") request();
  });
</script>

{#if enabled}
  <section aria-label="광고 설정">
    {#if !consent}
      <p>
        Google이 쿠키와 기기 정보를 이용해 광고를 표시하고 성과를 측정합니다.
        동의하지 않아도 모든 기능을 이용할 수 있습니다. <a
          href="https://policies.google.com/technologies/partner-sites"
        >
          Google의 정보 이용 안내
        </a>
      </p>
      <div>
        <button onclick={() => decide("no")}>거부</button><button
          onclick={() => decide("yes")}
        >
          광고 동의
        </button>
      </div>
    {:else if consent === "yes"}
      {#if !failed}<small>광고</small><ins
          class="adsbygoogle"
          style="display:block"
          data-ad-client={client}
          data-ad-slot={slot}
          data-ad-format="auto"
          data-full-width-responsive="true"
        ></ins>{/if}
      <button onclick={() => decide("no")}>광고 동의 철회</button>
    {:else}<button onclick={() => decide("")}>광고 설정 변경</button>{/if}
  </section>
{/if}

<style>
  section {
    margin-top: 48px;
    padding: 16px;
    border-top: 1px solid #dfe6eb;
  }
  div {
    display: flex;
    gap: 12px;
  }
  :global(ins[data-ad-status="unfilled"]) {
    display: none !important;
  }
</style>
