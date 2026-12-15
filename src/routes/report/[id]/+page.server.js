import { filings } from "../../../lib/server/filings.js";
import { error } from "@sveltejs/kit";
export const entries = () => Array.from(filings.keys(), (id) => ({ id }));
export function load({ params }) {
  const filing = filings.get(params.id);
  if (!filing) error(404);
  return { filing };
}
