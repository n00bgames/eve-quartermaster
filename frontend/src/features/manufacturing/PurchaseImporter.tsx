import { useEffect, useMemo, useRef, useState } from "react";
import { Download, ReceiptText, Trash2 } from "lucide-react";
import type { ManufacturingLineItem } from "../../types/manufacturing";
import { ReportDownload } from "../localScan/ReportDownload";
import { blankTrade, exportText, jobLines, keyFor, parseTrades, summary, validate, type Purchase, type Trade } from "./marketPurchases";
import { readWallet, startOCR } from "./walletOCR";
import "./marketPurchases.css";

type Batch = { id: number; title: string; url?: string; rows: Trade[]; error?: string };
type Props = { lines: ManufacturingLineItem[]; busy: boolean; onApply: (lines: ManufacturingLineItem[]) => void };
const format = (n: string) => n.replace(/\B(?=(\d{3})+(?!\d))(?=[^.]*\.)/g, ",");

function downloadText(rows: Purchase[]) {
  const url = URL.createObjectURL(new Blob([exportText(rows)], { type: "text/plain;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = "eqm-market-purchases.txt";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function MarketPurchases({ lines, busy, onApply }: Props) {
  const [batches, setBatches] = useState<Batch[]>([]);
  const [progress, setProgress] = useState("");
  const [message, setMessage] = useState("");
  const [review, setReview] = useState(true);
  const [replaceLines, setReplaceLines] = useState<ManufacturingLineItem[] | null>(null);
  const replace = replaceLines === lines;
  const [applied, setApplied] = useState(false);
  const [pasted, setPasted] = useState("");
  const queue = useRef<Batch[]>([]);
  const urls = useRef(new Set<string>());
  const generation = useRef(0), serial = useRef(0), processing = useRef(false);
  const worker = useRef<Awaited<ReturnType<typeof startOCR>> | null>(null);
  function stop() {
    generation.current++;
    queue.current = [];
    processing.current = false;
    void worker.current?.terminate().catch(() => {});
    worker.current = null;
    for (const url of urls.current) URL.revokeObjectURL(url);
    urls.current.clear();
  }
  useEffect(() => stop, []);
  function clear() {
    stop();
    setBatches([]); setProgress(""); setMessage(""); setApplied(false); setReplaceLines(null); setPasted("");
  }

  async function processQueue() {
    if (processing.current) return;
    processing.current = true;
    const run = generation.current;
    while (queue.current.length && run === generation.current) {
      const batch = queue.current.shift()!;
      const report = (status: string) => {
        if (run === generation.current) setProgress(batch.title + " · " + status);
      };
      report("Loading local OCR…");
      let timer: ReturnType<typeof setTimeout> | undefined;
      try {
        const task = async () => {
          if (!worker.current) {
            const created = await startOCR(status => {
              if (run === generation.current) setProgress("Scanning · " + status);
            });
            if (run !== generation.current || expired) { await created.terminate(); return []; }
            worker.current = created;
          }
          return readWallet(worker.current, batch.url!);
        };
        let expired = false;
        const rows = await Promise.race([task(), new Promise<never>((_, reject) => {
          timer = setTimeout(() => { expired = true; reject(Error("Scan timed out. Crop the transaction table and retry.")); }, 120000);
        })]);
        if (run !== generation.current) return;
        setBatches(old => old.map(b => b.id === batch.id ? { ...b, rows, error: rows.length ? "" : "No rows found. Try a closer crop." } : b));
      } catch (err) {
        if (run !== generation.current) return;
        void worker.current?.terminate().catch(() => {});
        worker.current = null;
        setBatches(old => old.map(b => b.id === batch.id ? { ...b, error: err instanceof Error ? err.message : "Could not read screenshot." } : b));
      } finally { clearTimeout(timer); }
    }
    if (run === generation.current) {
      processing.current = false;
      setProgress("");
      void worker.current?.terminate().catch(() => {});
      worker.current = null;
    }
  }

  function addImages(files: File[]) {
    if (applied) return;
    const added: Batch[] = [];
    setMessage("");
    for (const file of files) {
      if (!["image/png", "image/jpeg", "image/webp"].includes(file.type) || file.size > 16 * 1024 * 1024) {
        setMessage("Skipped unsupported file. Use PNG, JPEG or WebP up to 16 MB.");
        continue;
      }
      const url = URL.createObjectURL(file);
      urls.current.add(url);
      const id = ++serial.current;
      added.push({ id, title: "Screenshot " + id, url, rows: [] });
    }
    setBatches(old => [...old, ...added]);
    setReview(true);
    queue.current.push(...added);
    void processQueue();
  }
  function remove(batch: Batch) {
    if (batch.url) { URL.revokeObjectURL(batch.url); urls.current.delete(batch.url); }
    setBatches(old => old.filter(b => b.id !== batch.id));
  }
  function edit(batch: Batch, index: number, patch: Partial<Trade>) {
    setReplaceLines(null);
    setBatches(old => old.map(b => b.id !== batch.id ? b :
      { ...b, rows: b.rows.map((row, i) => i !== index ? row : { ...row, ...patch }) }));
  }
  const { entries, rows, invalid, totals } = useMemo(() => {
    const seen = new Set<string>();
    const rows: Purchase[] = [];
    let invalid = 0;
    const entries = batches.flatMap(batch => batch.rows.map((row, index) => {
      const parsed = validate(row);
      const error = typeof parsed === "string" ? parsed : "";
      let duplicate = false;
      if (row.selected) {
        if (typeof parsed === "string") invalid++;
        else {
          const signature = JSON.stringify([parsed.stamp, keyFor(parsed.item), parsed.quantity, parsed.price]);
          duplicate = seen.has(signature);
          seen.add(signature);
          rows.push(parsed);
        }
      }
      return { batch, row, index, error, duplicate };
    }));
    return { rows, entries, invalid, totals: summary(rows) };
  }, [batches]);
  const duplicates = entries.filter(e => e.duplicate).length;
  const names = new Set(totals.items.map(i => keyFor(i.item)));
  const matching = lines.filter(line => names.has(keyFor(line.item_name)));
  const ready = !!rows.length && !progress && !invalid && rows.length <= 1000;
  function apply() {
    try {
      const next = jobLines(rows, lines, replace && matching.length > 0);
      onApply(next);
      setApplied(true);
      setMessage("Purchases added to Build Inputs. Review the job, then use Save ledger. Clear this batch to start another.");
    } catch (err) { setMessage(String(err)); }
  }
  return <details className="market-purchases" onPaste={e => {
    const files = Array.from(e.clipboardData.files);
    if (files.length && !applied) { e.preventDefault(); addImages(files); }
  }}>
    <summary><ReceiptText size={18}/> Market purchases <span>Import transaction screenshots and calculate unit costs</span></summary>
    <div className="mp-body">
      {!applied && <>
        <div className="mp-drop" tabIndex={0} aria-label="Paste market screenshots" onDragOver={e => e.preventDefault()}
          onDrop={e => { e.preventDefault(); addImages(Array.from(e.dataTransfer.files)); }}>
          <strong>Click here and paste screenshots with Ctrl+V</strong>
          <span>Include Date, Quantity, Type, Unit Price and Total. Paste again to add another image, or drop files here.</span>
          <input aria-label="Choose transaction screenshots" type="file" multiple accept="image/png,image/jpeg,image/webp"
            onChange={e => { addImages(Array.from(e.target.files ?? [])); e.target.value = ""; }}/>
        </div>
        <details>
          <summary>Paste copied transaction rows</summary>
          <textarea rows={3} value={pasted} placeholder="Paste English EVE market transactions with ISK debits" onChange={e => setPasted(e.target.value)}/>
          <button type="button" disabled={!pasted.trim()} onClick={() => {
            const id = ++serial.current;
            const rows = parseTrades(pasted);
            setBatches(old => [...old, { id, title: "Paste " + id, rows }]);
            setPasted(""); setReview(true);
          }}>Read rows</button>
        </details>
      </>}
      <p>Images stay in your browser. Check the recognized rows against the originals. PDF export sends the selected purchase details to EQM.</p>
      {progress && <div role="status">{progress}</div>}
      {!!batches.length && <div className="mp-actions">
        {batches.map(b => <div key={b.id} className="mp-batch">
          {b.url ? <a href={b.url} target="_blank" rel="noreferrer">{b.title}</a> : b.title}
          <span>{b.error || b.rows.length + " rows"}</span>
          {!applied && <button type="button" disabled={!!progress} aria-label={"Remove " + b.title} onClick={() => remove(b)}><Trash2 size={14}/></button>}
        </div>)}
        <button type="button" onClick={clear}>{progress ? "Cancel and clear" : "Clear batch"}</button>
      </div>}
      {message && <p className="mp-warning" role="status">{message}</p>}
      {!!entries.length && <>
        <div className="mp-stats">
          <span><strong>{rows.length}</strong> valid purchases</span>
          <span><strong>{totals.items.length}</strong> items</span>
          <span><strong>{format(totals.total)}</strong> ISK paid</span>
          <span>{entries.length - rows.length - invalid} excluded</span>
        </div>
        {invalid > 0 && <p role="alert" className="mp-warning">Correct or exclude {invalid} invalid selected row(s) before exporting. Enter the debit as a positive amount.</p>}
        {duplicates > 0 && <p className="mp-warning">{duplicates} possible repeat(s) included. Uncheck overlapping rows. Keep separate purchases checked.</p>}
        {rows.length > 1000 && <p className="mp-warning">Use batches of up to 1,000 purchases.</p>}
        <div className="mp-actions">
          <button type="button" aria-pressed={review} onClick={() => setReview(true)}>Review rows</button>
          <button type="button" aria-pressed={!review} onClick={() => setReview(false)}>Average costs</button>
          <button type="button" disabled={!ready} onClick={() => downloadText(rows)}><Download size={15}/> Download TXT</button>
          {ready && <ReportDownload path="/manufacturing/purchases/pdf" body={{ rows }} filename="eqm-market-purchases.pdf" label="Purchases PDF"/>}
        </div>
        <div className="table-wrap" key={String(review)}>
          {review ? <table className="mp-review">
            <thead><tr>{["Use", "Source / date", "Item", "Quantity", "ISK / unit", "Debit (ISK)", "Check"].map(h => <th key={h}>{h}</th>)}</tr></thead>
            <tbody>{entries.map(({ batch, index, row, error, duplicate }, i) =>
              <tr key={batch.id + "-" + index} className={!row.selected ? "mp-excluded" : ""}>
                <td><input aria-label={"Use row " + (i + 1)} type="checkbox" disabled={applied} checked={row.selected} onChange={e => edit(batch, index, { selected: e.target.checked })}/></td>
                <td><details><summary>{batch.title}<br/>{row.stamp}</summary><small>{row.raw}</small></details></td>
                {(["item", "quantity", "price", "debit"] as const).map(field =>
                  <td key={field}><input aria-label={field + " row " + (i + 1)} value={row[field]} disabled={applied}
                    onChange={e => edit(batch, index, { [field]: e.target.value, warning: "Edited" })}/></td>)}
                <td className={error || duplicate || row.warning ? "mp-warning" : ""}>{[error, duplicate ? "Possible repeat" : "", row.warning].filter(Boolean).join(" · ") || "Balanced"}</td>
              </tr>)}</tbody>
          </table> : <table className="mp-summary">
            <thead><tr><th>Item</th><th>Buys</th><th>Quantity</th><th>Weighted ISK / unit</th><th>Paid (ISK)</th></tr></thead>
            <tbody>{totals.items.map(r => <tr key={r.item}><td>{r.item}</td><td>{r.count}</td><td>{r.quantity.toLocaleString("en-US")}</td><td>{format(r.average)}</td><td>{format(r.paid)}</td></tr>)}</tbody>
          </table>}
        </div>
        <p>Average cost is total paid divided by units. Build Inputs keeps separate unit prices to preserve the total. Inferred prices use rounded wallet debits and may differ by up to 0.50 ISK per transaction.</p>
      </>}
      {!applied && <div className="mp-actions">
        <button type="button" onClick={() => { const id = ++serial.current;
          setBatches(old => [...old, { id, title: "Manual " + id, rows: [blankTrade()] }]); setReview(true);
        }}>Add manual row</button>
        {!!entries.length && <>
          {!!matching.length && <label><input type="checkbox" checked={replace} onChange={e => setReplaceLines(e.target.checked ? lines : null)}/>
            Replace {matching.length} matching input row(s), including quantities and prices. Unchecked adds more.</label>}
          <button type="button" className="mp-apply" disabled={!ready || busy} onClick={apply}>
            {replace && matching.length ? "Replace matching inputs" : "Add to Build Inputs"}
          </button>
        </>}
      </div>}
    </div>
  </details>;
}
