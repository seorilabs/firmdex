import { readFileSync } from "node:fs";
import { featured } from "../lib/server/filings.js";
const meta = JSON.parse(readFileSync("static/data/meta.json", "utf8"));
export function load({ params }) {
  // Disclosure pages only need the reference month in the footer.
  return params.id ? { meta: { months: meta.months } } : { meta, featured };
}
