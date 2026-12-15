import { readFileSync } from "node:fs";

export function load({ params }) {
  return params.section === "ranking"
    ? {
        medians: JSON.parse(readFileSync("static/data/medians.json", "utf8")),
        national: JSON.parse(readFileSync("static/data/rank-all.json", "utf8")),
      }
    : {};
}
