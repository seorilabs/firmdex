import { readFileSync } from "node:fs";
import { filings } from "../../../lib/server/filings.js";
import { compareFilings } from "../../../lib/server/peers.js";
import { error } from "@sveltejs/kit";
const tenure = new Map(
  JSON.parse(readFileSync("static/data/insights.json", "utf8")).rows.map(
    (r) => [r.id, r.years],
  ),
);
const comparisons = compareFilings(filings.values(), tenure);
const names = Map.groupBy(filings.values(), (r) => r.name);
export const entries = () => Array.from(filings.keys(), (id) => ({ id }));
export function load({ params }) {
  const filing = filings.get(params.id);
  if (!filing) error(404);
  return {
    filing,
    comparison: comparisons.get(params.id),
    namesake: names.get(filing.name).length > 1,
  };
}
