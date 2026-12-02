import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import Blocks from "@/components/Blocks";
import Toc from "@/components/Toc";
import { getAllManuals, getHeadings, getManual, getManualSlugs } from "@/lib/manuals";

type Props = { params: Promise<{ slug: string }> };

// Manuals are static JSON, so allow a blocking (prerendered) route instead of requiring a Suspense shell.
export const instant = false;

export function generateStaticParams() {
  return getManualSlugs().map((slug) => ({ slug }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const m = getManual(slug);
  return m ? { title: m.role, description: m.description } : {};
}

export default async function ManualPage({ params }: Props) {
  const { slug } = await params;
  const m = getManual(slug);
  if (!m) notFound();
  const siblings = getAllManuals().filter((x) => x.group === m.group);
  const i = siblings.findIndex((x) => x.slug === slug);
  const prev = siblings[i - 1];
  const next = siblings[i + 1];
  const toc = getHeadings(m).map((h) => ({ id: h.id, text: h.text, level: h.type === "h2" ? 2 : 3 }));

  return (
    <>
      <article className="doc">
        <div className="crumbs">Docs / {m.group} / {m.role}</div>
        <h1>{m.title}</h1>
        <p className="lead">{m.description}</p>
        <Blocks blocks={m.blocks} />
        <div className="pager">
          {prev ? (
            <Link href={`/docs/${prev.slug}`}>
              <small>Previous</small>
              {prev.role}
            </Link>
          ) : (
            <span />
          )}
          {next ? (
            <Link href={`/docs/${next.slug}`} className="next">
              <small>Next</small>
              {next.role}
            </Link>
          ) : (
            <span />
          )}
        </div>
      </article>
      <Toc items={toc} />
    </>
  );
}
