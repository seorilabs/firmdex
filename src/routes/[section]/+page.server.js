import { readFileSync } from "node:fs";
import { filings } from "../../lib/server/filings.js";
import { annualBoards } from "../../lib/server/annualBoards.js";

export function load({ params }) {
  return params.section === "ranking"
    ? {
        medians: JSON.parse(readFileSync("static/data/medians.json", "utf8")),
        annual: annualBoards(filings.values()),
      }
    : {};
}
