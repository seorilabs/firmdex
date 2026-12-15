import { readFileSync } from "node:fs";
import seeds from "../../reports.json";
export const filings = new Map(
  JSON.parse(readFileSync("static/data/filings.json", "utf8")).map((r) => [
    r.id,
    r,
  ]),
);
export const featured = seeds.map((s) => filings.get(s.id)).filter(Boolean);
