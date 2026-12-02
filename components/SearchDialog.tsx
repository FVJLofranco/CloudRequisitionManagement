"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import type { SearchEntry } from "@/lib/manuals";

function score(e: SearchEntry, terms: string[]) {
  const h = e.heading.toLowerCase();
  const t = e.text.toLowerCase();
  let s = 0;
  for (const term of terms) {
    const inH = h.includes(term);
    const inT = t.includes(term);
    if (!inH && !inT) return 0;
    s += (inH ? 10 : 0) + (inT ? 1 : 0);
  }
  return s;
}

function snippet(text: string, terms: string[]) {
  const lower = text.toLowerCase();
  const idx = Math.max(0, lower.indexOf(terms[0]));
  const start = Math.max(0, idx - 40);
  return (start > 0 ? "…" : "") + text.slice(start, start + 140).trim() + (text.length > start + 140 ? "…" : "");
}

function Highlight({ text, terms }: { text: string; terms: string[] }) {
  if (!terms.length) return <>{text}</>;
  const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const re = new RegExp(`(${terms.map(esc).join("|")})`, "gi");
  return (
    <>
      {text.split(re).map((p, i) => (i % 2 ? <mark key={i}>{p}</mark> : <span key={i}>{p}</span>))}
    </>
  );
}

export default function SearchDialog({ index }: { index: SearchEntry[] }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [active, setActive] = useState(0);
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((o) => !o);
      } else if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);

  useEffect(() => {
    if (open) setTimeout(() => inputRef.current?.focus(), 0);
    else { setQ(""); setActive(0); }
  }, [open]);

  const terms = useMemo(() => q.toLowerCase().split(/\s+/).filter(Boolean), [q]);
  const results = useMemo(() => {
    if (!terms.length) return [];
    return index
      .map((e) => ({ e, s: score(e, terms) }))
      .filter((r) => r.s > 0)
      .sort((a, b) => b.s - a.s)
      .slice(0, 30)
      .map((r) => r.e);
  }, [index, terms]);

  const go = (e: SearchEntry) => {
    setOpen(false);
    router.push(`/docs/${e.manual}${e.anchor ? `#${e.anchor}` : ""}`);
  };

  return (
    <>
      <button className="search-btn" onClick={() => setOpen(true)} aria-label="Search documentation">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="11" cy="11" r="7" /><path d="m21 21-4.3-4.3" /></svg>
        <span>Search…</span>
        <kbd>Ctrl K</kbd>
      </button>
      {open && (
        <div className="search-overlay" onClick={() => setOpen(false)}>
          <div className="search-modal" onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true">
            <input
              ref={inputRef}
              value={q}
              placeholder="Search the manuals…"
              onChange={(e) => { setQ(e.target.value); setActive(0); }}
              onKeyDown={(e) => {
                if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, results.length - 1)); }
                else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
                else if (e.key === "Enter" && results[active]) go(results[active]);
              }}
            />
            <div className="search-results">
              {!terms.length && <p className="search-empty">Type to search across all role manuals.</p>}
              {terms.length > 0 && !results.length && <p className="search-empty">No results for “{q}”.</p>}
              {results.map((r, i) => (
                <button key={i} className={`search-item ${i === active ? "active" : ""}`} onMouseEnter={() => setActive(i)} onClick={() => go(r)}>
                  <span className="search-role">{r.role}</span>
                  <span className="search-title"><Highlight text={r.heading} terms={terms} /></span>
                  {r.text && <span className="search-snippet"><Highlight text={snippet(r.text, terms)} terms={terms} /></span>}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
