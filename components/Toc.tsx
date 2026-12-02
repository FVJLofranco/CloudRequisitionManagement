"use client";
import { useEffect, useState } from "react";

export default function Toc({ items }: { items: { id: string; text: string; level: number }[] }) {
  const [active, setActive] = useState(items[0]?.id);
  useEffect(() => {
    const els = items.map((i) => document.getElementById(i.id)).filter(Boolean) as HTMLElement[];
    const obs = new IntersectionObserver(
      (entries) => {
        const visible = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (visible[0]) setActive(visible[0].target.id);
      },
      { rootMargin: "-80px 0px -70% 0px" },
    );
    els.forEach((e) => obs.observe(e));
    return () => obs.disconnect();
  }, [items]);
  return (
    <aside className="toc">
      <div className="toc-title">On this page</div>
      {items.map((i) => (
        <a key={i.id} href={`#${i.id}`} className={`${i.id === active ? "active" : ""} ${i.level === 3 ? "sub" : ""}`}>{i.text}</a>
      ))}
    </aside>
  );
}
