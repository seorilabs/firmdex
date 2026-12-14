import { readFileSync } from "node:fs";

export function load() {
  return { meta: JSON.parse(readFileSync("static/data/meta.json", "utf8")) };
}
