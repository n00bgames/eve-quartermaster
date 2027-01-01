import { useEffect, useRef, useState } from "react";
import { ArrowUpRight, RefreshCw } from "lucide-react";
import { WrapShare } from "./WrapShare";
import "./yearlyWrap.css";

type Cell = { value: number | string; unit: string };
type Side = "kills" | "losses";
type Mode = "Killmail value" | "Destroyed only" | "Ships";
type Highlight = { id: number; name: string; value: number; day: string };
export type Sheet = {
  id: number | null;
  name: string;
  sections: Record<string, Record<string, Cell>>;
  months: Partial<Record<Side | `${Side}_isk` | `${Side}_destroyed`, number>>[];
  highlights: Partial<Record<Side, Highlight>>;
};
type Report = { year: number; generated_at: string; sources: string[]; account: Sheet; pilots: Sheet[] };
type Api = <T>(path: string, options?: RequestInit) => Promise<T>;
const months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
const exact = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });
const isk = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const short = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 2 });
const sides: Side[] = ["kills", "losses"];
const metrics = [
  ["Wallet", "Net flow", "Wallet flow"], ["Observed change", "Skill points", "SP change"],
  ["Mining", "Recovered", "Ore recovered"], ["Industry", "Jobs started", "Jobs started"],
  ["Planetary industry", "Factory output units", "Factory units"], ["Journey", "Systems visited", "Systems visited"],
  ["Events", "Events attended", "Events attended"], ["Contracts", "Personal records issued", "Contracts"],
];
function format(cell?: Cell, compact = false) {
  if (!cell) return "—";
  if (typeof cell.value === "string") return cell.value;
  const formatter = compact ? short : cell.unit === "ISK" ? isk : exact;
  return formatter.format(cell.value) + (cell.unit ? " " + cell.unit : "");
}

function Controls<T extends string>({ choices, selected, choose }: { choices: T[]; selected: T; choose: (v: T) => void }) {
  return <div className="yw-options">{choices.map(choice =>
    <button type="button" key={choice} aria-pressed={choice === selected} onClick={() => choose(choice)}>{choice}</button>
  )}</div>;
}

function Battle({ sheet }: { sheet: Sheet }) {
  const [mode, setMode] = useState<Mode>("Killmail value");
  const [month, setMonth] = useState<number | null>(null);
  const byCount = mode === "Ships";
  const destroyed = mode === "Destroyed only";
  const sections = sides.map(side => sheet.sections["Ship " + side]);
  if (!sections.some(Boolean)) return <p>No ship killmails recorded for this selection.</p>;
  const incomplete = !byCount && sections.some(s => s?.["Unpriced mails"] || (destroyed && s?.["Missing value split"]));
  const field = byCount ? "Ships" : destroyed ? "Destroyed" : "Total value";
  const amounts = sections.map(s => s && !s[field] ? null : Number(s?.[field]?.value ?? 0));
  const [kills, losses] = amounts.map(n => n ?? 0);
  const values = sheet.months.map(m => sides.map(side => {
    const key: keyof typeof m = byCount ? side : destroyed ? `${side}_destroyed` : `${side}_isk`;
    return m[key] ?? 0;
  }));
  const scale = Math.max(1, ...values.flat());
  const pretty = (n: number, compact = false) => format({ value: n, unit: byCount ? "" : "ISK" }, compact);
  const pair = (i: number) => months[i] + sides.map((side, j) =>
    " · " + (j ? "Losses " : "Kills ") + (sheet.months[i][side] && !byCount && values[i][j] === 0 && incomplete
      ? "—" : pretty(values[i][j]))).join("");
  const delta = kills - losses;
  return <>
    <div className="yw-flex">
      <strong>Ship combat</strong>
      <Controls<Mode> choices={["Killmail value", "Destroyed only", "Ships"]} selected={mode} choose={setMode} />
    </div>
    {incomplete && <p role="status">Partial values. Some killmails lack prices or a value split. Only known amounts are included.</p>}
    <div className="yw-score">
      {sides.map((side, i) => <div key={side} className={"yw-" + side}>
        <span>{byCount ? "Ship " : short.format(Number(sections[i]?.Ships?.value ?? 0)) + " "}{side}</span>
        <strong title={amounts[i] === null ? undefined : pretty(i ? losses : kills)}>
          {amounts[i] === null ? "—" : pretty(i ? losses : kills, true)}
        </strong>
      </div>)}
      <div><span>Difference</span><strong title={incomplete ? undefined : pretty(delta)}>
        {incomplete ? "—" : (delta > 0 ? "+" : "") + pretty(delta, true)}
      </strong></div>
      <div><span>{byCount ? "Kill share" : "ISK efficiency"}</span><strong>
        {!incomplete && kills + losses > 0 ? (100 * kills / (kills + losses)).toFixed(2) + "%" : "—"}
      </strong></div>
    </div>
    <div className="yw-chart">
      {values.map(([k, l], i) =>
        <button type="button" key={i} aria-label={pair(i)} aria-pressed={i === month}
          onClick={() => setMonth(i === month ? null : i)}>
          <span><i style={{height: k ? `max(2px, ${100*k/scale}%)` : 0}} />
            <i style={{height: l ? `max(2px, ${100*l/scale}%)` : 0}} /></span>{months[i]}
        </button>)}
    </div>
    <div className="yw-flex yw-caption" aria-live="polite">
      <span>{month === null ? "Select a month for exact values" : pair(month)}</span>
      <span><b className="yw-kills">■ Kills</b>　<b className="yw-losses">■ Losses</b></span>
    </div>
    <div className="yw-links">{sides.map((side, i) => {
      const h = sheet.highlights[side];
      return h && <a key={side} href={`https://zkillboard.com/kill/${h.id}/`} target="_blank" rel="noreferrer">
        <span>Top {i ? "loss" : "kill"} by full value · {h.day}</span>
        <strong>{h.name} · {short.format(h.value)} ISK <ArrowUpRight size={15} /></strong>
      </a>;
    })}</div>
    <p>{destroyed ? "Destroyed only excludes dropped items." : byCount ? "Ship counts exclude capsules and non-ships." : "Full killmail values include drops."} Each ship counts once per side across the account. Kills include assists. Efficiency is kill value divided by both sides’ combined value.</p>
  </>;
}

function PilotTable({ report, select }: { report: Report; select: (id: number | null) => void }) {
  const columns = [
    ...(report.sources.includes("Killboard") ? [["Ship kills", "Total value", "Kill value"], ["Ship losses", "Total value", "Loss value"]] : []),
    ...metrics.filter(([group, label]) => report.account.sections[group]?.[label])
  ];
  return <>
    <p>Open a pilot to see their year. Shared kills count for each participating pilot and once in the account total.</p>
    <div className="yw-scroll">
      <table><thead><tr><th>Pilot</th>{columns.map(([, , title]) => <th key={title}>{title}</th>)}</tr></thead>
        <tbody>{[report.account, ...report.pilots].map(p => <tr key={p.id ?? "all"}>
          <th><button type="button" onClick={() => select(p.id)}>{p.name} ↗</button></th>
          {columns.map(([g, label, title]) => {
            const cell = p.sections[g]?.[label];
            return <td key={title} title={format(cell)}>{format(cell, true)}</td>;
          })}
        </tr>)}</tbody>
      </table>
    </div>
  </>;
}

export function YearlyWrap({ api }: { api: Api }) {
  const current = new Date().getUTCFullYear();
  const [year, setYear] = useState(current - 1);
  const [pilot, setPilot] = useState<number | null>(null);
  const [view, setView] = useState<"Overview" | "All stats" | "Pilots" | "Share image">("Overview");
  const [report, setReport] = useState<Report>();
  const [error, setError] = useState(false);
  const [reload, setReload] = useState(0);
  const client = useRef(api);
  client.current = api;
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    setReport(undefined);
    setError(false);
    client.current<Report>("/analytics/yearly-wrap?year=" + year, { signal })
      .then(data => { if (!signal.aborted) setReport(data); })
      .catch(() => { if (!signal.aborted) setError(true); });
    return () => controller.abort();
  }, [year, reload]);
  const data = report?.year === year ? report : undefined;
  const sheet = data?.pilots.find(p => p.id === pilot) ?? data?.account;
  const select = (id: number | null) => { setPilot(id); if (view !== "Share image") setView("Overview"); };
  const summary = metrics.filter(([group, label]) => sheet?.sections[group]?.[label]);
  return <div className="yw">
    <div className="yw-flex yw-head">
      <div><strong>Yearly Wrap</strong><span>Private · Your linked pilots · UTC</span></div>
      <div className="yw-picker">
        <select aria-label="EVE year" value={year} onChange={e => setYear(Number(e.target.value))}>
          {Array.from({length: current - 2002}, (_, i) => <option key={i} value={current-i}>{current-i}{i === 0 ? " YTD" : ""}</option>)}
        </select>
        <select aria-label="Wrap pilot" disabled={!data} value={sheet?.id ?? ""} onChange={e => select(Number(e.target.value) || null)}>
          <option value="">Account{data && " · " + data.pilots.length + " pilots"}</option>
          {data?.pilots.map(p => <option key={p.id} value={p.id ?? ""}>{p.name}</option>)}
        </select>
        <button type="button" aria-label="Refresh wrap" title="Recalculate from EQM history" onClick={() => setReload(n => n+1)}>
          <RefreshCw size={16} />
        </button>
      </div>
    </div>
    {error ? <p role="alert">Couldn’t load the wrap. <button type="button" onClick={() => setReload(n => n+1)}>Retry</button></p>
      : !data || !sheet ? <p role="status">Reading {year} history…</p> : <>
        <div className="yw-flex">
          <Controls choices={["Overview", "All stats", "Pilots", "Share image"]} selected={view} choose={setView} />
          <span className="yw-caption">Calculated {data.generated_at.slice(0,16).replace("T", " ")} UTC</span>
        </div>
        {view === "Pilots" ? <PilotTable report={data} select={select} />
          : !Object.keys(sheet.sections).length ? <p>No records available for {sheet.name} in {year}.</p>
          : view === "Share image" ? <WrapShare key={year + ":" + sheet.id} sheet={sheet} year={year} generated={data.generated_at} />
          : view === "Overview" ? <>
            {data.sources.includes("Killboard") && <Battle key={year + ":" + sheet.id} sheet={sheet} />}
            {!!summary.length && <div className="yw-summary">{summary.map(([group, label, title]) => {
              const cell = sheet.sections[group][label];
              return <div key={title}><span>{title}</span><strong title={format(cell)}>{format(cell, true)}</strong></div>;
            })}</div>}
            <button type="button" className="yw-more" onClick={() => setView("All stats")}>Explore all {Object.keys(sheet.sections).length} sections →</button>
          </> : <div className="yw-detail">
            {Object.entries(sheet.sections).map(([group, cells]) => <div key={group}>
              <strong>{group}</strong>
              <dl>{Object.entries(cells).map(([label, cell]) =>
                <div key={label}><dt>{label}</dt><dd>{format(cell)}</dd></div>)}</dl>
            </div>)}
          </div>}
        <details className="yw-info"><summary>Coverage &amp; calculations</summary>
          <p>Available sources · {data.sources.join(", ")}</p>
          <p>Uses retained EQM records for the selected UTC year, independent of other Analytics filters. Refresh recalculates saved data. Missing or disabled history can leave gaps. A dash means no recorded value.</p>
          <p>Ship totals exclude capsules and non-ships. Unclassified mails appear separately. Wallet flow includes transfers. Snapshot changes compare each pilot’s first and last readings within the year and need two readings. Planetary output is estimated by capture date.</p>
        </details>
      </>}
  </div>;
}
