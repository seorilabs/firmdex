import config from "./config.js";
import { sveltekit } from "@sveltejs/kit/vite";
export default { plugins: [sveltekit(config)] };
