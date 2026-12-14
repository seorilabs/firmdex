import reports from "../../../reports.json";
export const entries = () => reports.map(({ id }) => ({ id }));
