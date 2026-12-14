import adapter from "@sveltejs/adapter-static";
export default {
  adapter: adapter(),
  // Each dynamic route declares entries. Python builds /explore/ after Vite.
  prerender: { crawl: false },
  paths: { base: process.env.VITE_PREFIX || "" },
};
