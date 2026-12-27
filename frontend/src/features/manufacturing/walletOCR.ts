import { validate, parseTrades, crossCheck } from "./marketPurchases";
import type { Worker } from "tesseract.js";
import { walletTextFromWords } from "../plex/plexWalletParser";

export async function startOCR(progress: (text: string) => void) {
  const { createWorker } = await import("tesseract.js");
  const worker = await createWorker("eng", 1, {
    workerPath: "/ocr/worker.min.js", corePath: "/ocr", langPath: "/ocr", workerBlobURL: false,
    logger: m => progress(m.status + " " + Math.round(100 * (m.progress ?? 0)) + "%"),
  });
  return worker;
}

export async function readWallet(worker: Worker, url: string) {
  const image = new Image();
  image.src = url;
  await image.decode();
  const pixels = image.naturalWidth * image.naturalHeight;
  if (pixels > 16000000) throw Error("Crop the wallet table to less than 16 megapixels.");
  const scale = Math.min(2, Math.sqrt(7500000 / pixels));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(image.naturalWidth * scale);
  canvas.height = Math.round(image.naturalHeight * scale);
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  if (!ctx) throw Error("Image processing is unavailable.");
  ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
  const buffer = ctx.getImageData(0, 0, canvas.width, canvas.height);
  const p = buffer.data;
  let brightness = 0;
  for (let i = 0; i < p.length; i += 16) brightness += p[i + 1];
  const dark = brightness * 16 / p.length < 140;
  // Isolate light text and red debits against the scene behind translucent EVE windows.
  function prepare(threshold: number, contrast: number) {
    if (!dark) return;
    const clean = ctx!.createImageData(canvas.width, canvas.height);
    for (let i = 0; i < p.length; i += 4) {
      const ink = Math.max(p[i], p[i + 1], p[i + 2]);
      clean.data[i] = clean.data[i + 1] = clean.data[i + 2] = 255 - Math.max(0, ink - threshold) * contrast;
      clean.data[i + 3] = 255;
    }
    ctx!.putImageData(clean, 0, 0);
  }
  const { PSM } = await import("tesseract.js");
  prepare(123, 5);
  await worker.setParameters({ tessedit_pageseg_mode: PSM.SINGLE_BLOCK, preserve_interword_spaces: "1" });
  const rows = parseTrades((await worker.recognize(canvas)).data.text);
  if (rows.length && !rows.some(r => typeof validate(r) === "string")) return rows;

  prepare(100, 3.5);
  await worker.setParameters({ tessedit_pageseg_mode: PSM.SPARSE_TEXT });
  const { data } = await worker.recognize(canvas, {}, { blocks: true });
  const words = (data.blocks ?? []).flatMap(b => b.paragraphs.flatMap(p => p.lines.flatMap(l => l.words)));
  const alternate = parseTrades(words.length ? walletTextFromWords(words) : data.text);
  if (!rows.some(r => r.item)) return alternate;
  const checked = crossCheck(rows, alternate);
  if (!dark || !checked.some(r => r.selected && typeof validate(r) === "string")) return checked;

  // Read the debit column in isolation. Only accept a third reading if the
  // number of red lines agrees and the amount balances the same row.
  const red = ctx.createImageData(canvas.width, canvas.height);
  red.data.fill(255);
  for (let i = 0; i < p.length; i += 4) {
    const strength = p[i] - Math.max(p[i + 1], p[i + 2]);
    red.data[i] = red.data[i + 1] = red.data[i + 2] = 255 - Math.max(0, strength - 75) * 3;
  }
  ctx.putImageData(red, 0, 0);
  const wide = document.createElement("canvas");
  wide.width = Math.round(canvas.width * 1.25);
  wide.height = canvas.height;
  wide.getContext("2d")!.drawImage(canvas, 0, 0, wide.width, wide.height);
  await worker.setParameters({ tessedit_pageseg_mode: PSM.SINGLE_BLOCK });
  const values = (await worker.recognize(wide)).data.text.split(/\r?\n/).map(line =>
    line.match(/[-−]\s*([\d,.]+)\s*ISK/i)?.[1]).filter(Boolean);
  if (values.length !== checked.filter(r => r.selected).length) return checked;
  let cursor = 0;
  return checked.map(row => {
    if (!row.selected) return row;
    const trial = { ...row, debit: values[cursor++]!, warning: "Debit rechecked" };
    return typeof validate(row) === "string" && typeof validate(trial) !== "string" ? trial : row;
  });
}
