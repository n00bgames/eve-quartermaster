import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { Copy, Download } from "lucide-react";
import type { Sheet } from "./YearlyWrap";
import { drawCard, type CardStat } from "./wrapCard";
import "./wrapShare.css";

const compact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 2 });
const perImage = 12;
const key = (group: string, label: string) => JSON.stringify([group, label]);
type Choice = CardStat & { id: string };

function choices(sheet: Sheet) {
  const items: Choice[] = [];
  const add = (group: string, label: string, value: string) =>
    items.push({ id: key(group, label), group, label, value });
  const sections = sheet.sections;
  const kills = sections["Ship kills"], losses = sections["Ship losses"];
  if ((kills || losses) && !kills?.["Unpriced mails"] && !losses?.["Unpriced mails"]) {
    const a = Number(kills?.["Total value"]?.value ?? 0);
    const b = Number(losses?.["Total value"]?.value ?? 0);
    if (a + b > 0) add("Ship combat", "ISK efficiency", (100 * a / (a + b)).toFixed(2) + "%");
    add("Ship combat", "Kill value − loss value", (a > b ? "+" : "") + compact.format(a - b) + " ISK");
  }
  for (const [group, cells] of Object.entries(sections)) {
    for (const [label, cell] of Object.entries(cells)) {
      const amount = typeof cell.value === "number" ? compact.format(cell.value) : cell.value;
      const partial = (group === "Ship kills" || group === "Ship losses") && cell.unit === "ISK"
        && (cells["Unpriced mails"] || (label !== "Total value" && cells["Missing value split"]));
      const unit = cell.unit && cell.unit !== "date" ? " " + cell.unit : "";
      add(group, label, amount + unit + (partial ? " (partial)" : ""));
    }
  }
  for (const side of ["kills", "losses"] as const) {
    const top = sheet.highlights[side];
    if (!top) continue;
    const name = side === "kills" ? "Top kill" : "Top loss";
    add("Highlights", name + " hull", top.name);
    add("Highlights", name + " value", compact.format(top.value) + " ISK");
  }
  return items;
}

function defaults(items: Choice[]) {
  const initial = [
    key("Ship kills", "Ships"), key("Ship losses", "Ships"),
    key("Ship kills", "Total value"), key("Ship losses", "Total value"),
    key("Ship combat", "Kill value − loss value"), key("Ship combat", "ISK efficiency"),
  ];
  return initial.filter(id => items.some(item => item.id === id));
}

export function WrapShare({ sheet, year, generated }: { sheet: Sheet; year: number; generated: string }) {
  const items = useMemo(() => choices(sheet), [sheet]);
  const [ids, setIds] = useState(() => defaults(items));
  const [named, setNamed] = useState(false);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  const [png, setPng] = useState<Blob>();
  const [message, setMessage] = useState("");
  const canvas = useRef<HTMLCanvasElement>(null);
  const scope = sheet.id === null ? "Account" : named ? sheet.name : "Pilot";
  const through = generated.startsWith(String(year)) ? " · Through " + generated.slice(0, 10) : "";
  const pages = Math.ceil(ids.length / perImage);
  const stats = useMemo(() => {
    const selected = new Set(ids.slice(page * perImage, (page + 1) * perImage));
    return items.filter(item => selected.has(item.id)).sort((a, b) => ids.indexOf(a.id) - ids.indexOf(b.id));
  }, [ids, items, page]);
  const groups = new Map<string, Choice[]>();
  for (const item of items) {
    const group = item.group;
    if (!(group + " " + item.label).toLowerCase().includes(search.trim().toLowerCase())) continue;
    if (!groups.has(group)) groups.set(group, []);
    groups.get(group)!.push(item);
  }

  useLayoutEffect(() => {
    setPng(undefined);
    setMessage("");
    if (!canvas.current || !stats.length) return;
    let active = true;
    const failure = "Couldn’t create the PNG in this browser.";
    try {
      drawCard(canvas.current, {
        title: year + " Yearly Wrap", scope: scope + through, stats,
        page: pages > 1 ? "   /   " + (page + 1) + " of " + pages : "",
      });
      canvas.current.toBlob(blob => {
        if (active) blob ? setPng(blob) : setMessage(failure);
      }, "image/png");
    } catch {
      setMessage(failure);
    }
    return () => { active = false; };
  }, [year, scope, through, stats, page, pages]);

  function toggle(id: string) {
    const next = ids.includes(id) ? ids.filter(k => k !== id) : [...ids, id];
    const lastPage = Math.max(0, Math.ceil(next.length / perImage) - 1);
    setPage(next.includes(id) ? lastPage : Math.min(page, lastPage));
    setIds(next);
  }
  function download() {
    if (!png) return;
    const link = document.createElement("a");
    link.download = "EQM-Yearly-Wrap-" + year + (pages > 1 ? "-" + (page + 1) : "") + ".png";
    link.href = URL.createObjectURL(png);
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  }
  async function copy() {
    if (!png) return;
    try {
      await navigator.clipboard.write([new ClipboardItem({ "image/png": png })]);
      setMessage("Image copied. Paste it into Discord.");
    } catch {
      setMessage("Clipboard unavailable. Download the PNG and attach it in Discord.");
    }
  }

  return <div className="yw-share">
    <div className="yws-fields">
      <div className="yw-flex">
        <strong>Choose stats · {ids.length} selected</strong>
        <div className="yws-actions">
          <button type="button" onClick={() => { setIds([]); setPage(0); }}>Clear</button>
          <button type="button" onClick={() => { setIds(defaults(items)); setPage(0); setNamed(false); setSearch(""); }}>Reset</button>
        </div>
      </div>
      {sheet.id !== null && <label className="yws-name">
        <input type="checkbox" checked={named} onChange={e => setNamed(e.target.checked)} /> Include pilot name
      </label>}
      <input type="search" aria-label="Find a stat" placeholder="Find a stat or section…" value={search} onChange={e => setSearch(e.target.value)} />
      <div className="yws-list">
        {!groups.size && <p>No matching stats.</p>}
        {Array.from(groups, ([group, rows]) => <fieldset key={group}>
          <legend>{group}</legend>
          {rows.map(item => <label key={item.id}>
            <input type="checkbox" aria-label={group + " · " + item.label}
              checked={ids.includes(item.id)} onChange={() => toggle(item.id)} />
            <span>{item.label}</span><b>{item.value}</b>
          </label>)}
        </fieldset>)}
      </div>
    </div>
    <div className="yws-preview">
      <div className="yw-flex">
        <strong>Discord preview</strong>
        {pages > 1 && <div className="yws-actions">
          <button type="button" disabled={!page} onClick={() => setPage(page - 1)}>Previous</button>
          {page + 1} / {pages}
          <button type="button" disabled={page + 1 === pages} onClick={() => setPage(page + 1)}>Next</button>
        </div>}
      </div>
      {stats.length ? <canvas ref={canvas} role="img"
        aria-label={[year, scope + through, ...stats.map(s => s.group + " " + s.label + " " + s.value)].join(", ")} />
        : <p className="yws-empty">Select a stat to preview your image.</p>}
      <div className="yws-actions">
        <button type="button" className="yws-download" disabled={!png} onClick={download}><Download size={16} />Download PNG</button>
        {typeof ClipboardItem !== "undefined" && typeof navigator.clipboard?.write === "function" &&
          <button type="button" disabled={!png} onClick={copy}><Copy size={16} />Copy image</button>}
      </div>
      {message && <p role="status">{message}</p>}
      {pages > 1 && <p>Up to {perImage} stats per image. Save each page separately.</p>}
      <p>Only the preview goes into the PNG. Attach it in Discord when you’re ready. Nothing is uploaded automatically.</p>
    </div>
  </div>;
}
