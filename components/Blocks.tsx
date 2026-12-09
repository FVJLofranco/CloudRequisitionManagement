import type { Block, Run } from "@/lib/manuals";
import ZoomImage from "./ZoomImage";

function Runs({ runs }: { runs: Run[] }) {
  return (
    <>
      {runs.map((r, i) => {
        let el: React.ReactNode = r.t;
        if (r.b) el = <strong>{el}</strong>;
        if (r.i) el = <em>{el}</em>;
        if (r.href)
          el = (
            <a href={r.href} target="_blank" rel="noopener noreferrer" className="ext-link">
              {el}
            </a>
          );
        return <span key={i}>{el}</span>;
      })}
    </>
  );
}

const stepMatch = /^(Step\s+\d+\.?)\s*(.*)$/;

type Li = Extract<Block, { type: "li" }>;

export default function Blocks({ blocks }: { blocks: Block[] }) {
  const out: React.ReactNode[] = [];
  for (let i = 0; i < blocks.length; i++) {
    const b = blocks[i];
    if (b.type === "li") {
      const items: Li[] = [];
      let j = i;
      while (j < blocks.length && blocks[j].type === "li") items.push(blocks[j++] as Li);
      out.push(
        <div key={i} className="doc-list">
          {items.map((li, k) => (
            <div key={k} className="li" style={{ marginLeft: li.level * 24 }}>
              <span className={`li-label ${li.ordered ? "num" : ""}`}>{li.label}</span>
              <span className="li-body">
                <Runs runs={li.runs} />
              </span>
            </div>
          ))}
        </div>,
      );
      i = j - 1;
    } else if (b.type === "h2" || b.type === "h3" || b.type === "h4") {
      const H = b.type;
      out.push(
        <H key={i} id={b.id} className="doc-heading">
          <a href={`#${b.id}`} className="anchor" aria-label="Link to section">#</a>
          {b.text}
        </H>,
      );
    } else if (b.type === "image") {
      out.push(<ZoomImage key={i} src={b.src} alt={b.alt} w={b.w} h={b.h} />);
    } else if (b.type === "caption") {
      out.push(
        <p key={i} className="caption">
          <Runs runs={b.runs} />
        </p>,
      );
    } else if (b.type === "table") {
      const [head, ...rest] = b.rows;
      out.push(
        <div key={i} className="table-wrap">
          <table>
            <thead>
              <tr>
                {head.map((c, k) => (
                  <th key={k}>{c.map((p, n) => <div key={n}><Runs runs={p} /></div>)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rest.map((row, r) => (
                <tr key={r}>
                  {row.map((c, k) => (
                    <td key={k}>{c.map((p, n) => <div key={n}><Runs runs={p} /></div>)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      );
    } else if (b.type === "callout") {
      out.push(
        <aside key={i} className="callout">
          <Runs runs={b.runs} />
        </aside>,
      );
    } else {
      const text = b.runs.map((r) => r.t).join("");
      if (/^(Note|Tip|Important|Warning)\s*:/i.test(text)) {
        const kind = text.split(":")[0].toLowerCase();
        out.push(
          <aside key={i} className={`callout ${kind === "warning" || kind === "important" ? "warn" : ""}`}>
            <Runs runs={b.runs} />
          </aside>,
        );
      } else if (stepMatch.test(text)) {
        // "Step 3. Fill in the General FastTab." -> badge + text
        const m = text.match(stepMatch)!;
        const rest: Run[] = [];
        let consumed = 0;
        for (const r of b.runs) {
          const start = consumed;
          consumed += r.t.length;
          if (consumed <= m[1].length) continue;
          rest.push({ ...r, t: start < m[1].length ? r.t.slice(m[1].length - start).trimStart() : r.t });
        }
        out.push(
          <p key={i} className="step">
            <span className="step-badge">{m[1].replace(/\.$/, "")}</span>
            <span><Runs runs={rest} /></span>
          </p>,
        );
      } else {
        out.push(<p key={i}><Runs runs={b.runs} /></p>);
      }
    }
  }
  return <>{out}</>;
}
