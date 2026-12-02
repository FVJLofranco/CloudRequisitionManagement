import Sidebar from "@/components/Sidebar";
import { getGroups } from "@/lib/manuals";

export default function DocsLayout({ children }: { children: React.ReactNode }) {
  const groups = getGroups().map((g) => ({
    name: g.name,
    manuals: g.manuals.map((m) => ({
      slug: m.slug,
      role: m.role,
      sections: m.blocks.flatMap((b) => (b.type === "h2" ? [{ id: b.id, text: b.text }] : [])),
    })),
  }));
  return (
    <div className="docs-shell">
      <Sidebar groups={groups} />
      {children}
    </div>
  );
}
