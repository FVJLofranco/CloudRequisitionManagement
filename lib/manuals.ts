import fs from "node:fs";
import path from "node:path";

// Static JSON data source. To move to a DB/API later, only this file needs to change.
export type Run = { t: string; b?: boolean; i?: boolean; href?: string };
export type Block =
  | { type: "h2"; text: string; id: string }
  | { type: "h3"; text: string; id: string }
  | { type: "h4"; text: string; id: string }
  | { type: "p"; runs: Run[] }
  | { type: "callout"; runs: Run[] }
  | { type: "li"; ordered: boolean; level: number; label: string; runs: Run[] }
  | { type: "caption"; runs: Run[] }
  | { type: "table"; rows: Run[][][][] }
  | { type: "image"; src: string; alt: string; w?: number; h?: number };

export type Manual = {
  slug: string;
  group: string;
  role: string;
  title: string;
  description: string;
  source: string;
  blocks: Block[];
};

export type SearchEntry = {
  manual: string; // slug
  role: string;
  heading: string;
  anchor: string; // heading id ("" for top of page)
  text: string;
};

const DIR = path.join(process.cwd(), "content", "manuals");

export function getManualSlugs(): string[] {
  return JSON.parse(fs.readFileSync(path.join(DIR, "_index.json"), "utf8"));
}

export function getManual(slug: string): Manual | undefined {
  const file = path.join(DIR, `${slug}.json`);
  if (!getManualSlugs().includes(slug) || !fs.existsSync(file)) return undefined;
  return JSON.parse(fs.readFileSync(file, "utf8"));
}

export function getAllManuals(): Manual[] {
  return getManualSlugs().map((s) => getManual(s)!);
}

export function getGroups(): { name: string; manuals: Manual[] }[] {
  const groups: { name: string; manuals: Manual[] }[] = [];
  for (const m of getAllManuals()) {
    let g = groups.find((x) => x.name === m.group);
    if (!g) groups.push((g = { name: m.group, manuals: [] }));
    g.manuals.push(m);
  }
  return groups;
}

export const plain = (runs: Run[]) => runs.map((r) => r.t).join("");

export function getHeadings(m: Manual) {
  return m.blocks.filter(
    (b): b is Extract<Block, { type: "h2" | "h3" }> => b.type === "h2" || b.type === "h3",
  );
}

/** One search entry per section (h2/h3/h4), containing that section's text. */
export function buildSearchIndex(): SearchEntry[] {
  const out: SearchEntry[] = [];
  for (const m of getAllManuals()) {
    let cur: SearchEntry = { manual: m.slug, role: m.role, heading: m.title, anchor: "", text: m.description };
    const flush = () => out.push(cur);
    for (const b of m.blocks) {
      if (b.type === "h2" || b.type === "h3" || b.type === "h4") {
        flush();
        cur = { manual: m.slug, role: m.role, heading: b.text, anchor: b.id, text: "" };
      } else if (b.type === "p" || b.type === "li" || b.type === "callout" || b.type === "caption") {
        cur.text += plain(b.runs) + " ";
      }
    }
    flush();
  }
  return out.filter((e) => e.text.trim() || e.anchor);
}
