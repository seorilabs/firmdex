import { readFileSync } from "node:fs";

export function load({ params }) {
  return params.section === "ranking"
    ? { national: JSON.parse(readFileSync("static/data/rank-all.json", "utf8")) }
    : {};
}
