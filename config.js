import adapter from "@sveltejs/adapter-static";
export default {
  adapter: adapter(),
  paths: { base: process.env.VITE_PREFIX || "" },
};
