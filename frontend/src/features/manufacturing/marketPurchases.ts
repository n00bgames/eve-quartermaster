import type { ManufacturingLineItem } from "../../types/manufacturing";

export type Trade = {
  stamp: string; item: string; quantity: string; price: string; debit: string;
  selected: boolean; raw: string; warning: string;
};
export type Purchase = { stamp: string; item: string; quantity: number; price: string };
export const blankTrade = (): Trade => ({
  stamp: "", item: "", quantity: "", price: "", debit: "", selected: true, raw: "", warning: "",
});

function cents(text: string) {
  const value = text.trim();
  if (!/^(?:\d{1,13}|\d{1,3}(?:,\d{3}){1,4})(?:\.\d{1,2})?$/.test(value)) return 0n;
  const [whole, decimals = ""] = value.replace(/,/g, "").split(".");
  return BigInt(whole + decimals.padEnd(2, "0"));
}
export function money(value: bigint, digits = 2) {
  const n = value.toString().padStart(digits + 1, "0");
  return n.slice(0, -digits) + "." + n.slice(-digits);
}

export function validate(row: Trade) {
  const item = row.item.trim().replace(/\s+/g, " ");
  if (!item || item.length > 255) return "Check item";
  if (!/^(?:\d{1,10}|\d{1,3}(?:,\d{3}){1,3})$/.test(row.quantity.trim())) return "Check quantity";
  const quantity = Number(row.quantity.replace(/,/g, ""));
  if (!quantity || quantity > 2147483647) return "Check quantity";
  const price = cents(row.price);
  if (!price || price > 999999999999999n) return "Check unit price";
  if (row.debit) {
    const delta = price * BigInt(quantity) - cents(row.debit);
    const tolerance = row.debit.includes(".") ? 0n : 50n;
    if (!cents(row.debit) || delta > tolerance || delta < -tolerance) return "Debit mismatch";
  }
  return { item, quantity, price: money(price), stamp: row.stamp };
}

function cleanNumber(value: string) {
  // EVE uses English grouping. A third digit after a dot cannot be fractional ISK.
  return value.replace(/\.(?=\d{3}(?:[,.]|$))/g, ",");
}

export function parseTrades(text: string): Trade[] {
  const trades: Trade[] = [];
  for (const raw of text.split(/\r?\n/)) {
    let line = raw.trim().replace(/[−–—]/g, "-").replace(/\s+/g, " ");
    if (!line || /^date\b.*\b(?:quantity|qty)\b/i.test(line)) continue;
    const stamp = line.match(/20\d\d[./-]\d\d[./-]\d\d \d\d:\d\d(?::\d\d)?/)?.[0] ?? "";
    line = line.replace(stamp, "").trim();
    const row = { ...blankTrade(), raw, stamp };
    const fields = line.match(/^(.*?)\s+(\S+)\s*[iIl1]s[kK]\s*([+-]?)\s*([\d.,]+)\s*[iIl1]s[kK]\b/i);
    if (!fields) {
      trades.push({ ...row, selected: false, warning: "Unreadable row" });
      continue;
    }
    const [, prefix, price, sign, debit] = fields;
    const amountFirst = prefix.match(/^([\d,.]+)\s+(.+)$/);
    const nameFirst = !amountFirst && prefix.match(/^(.+)\s+([\d,.]+)$/);
    row.item = amountFirst?.[2] || (nameFirst && nameFirst[1]) || prefix;
    row.item = row.item.replace(/\b0O(?=[a-z])/g, "O").replace(/\b0(?=[a-z]{3,})/g, "O");
    row.quantity = cleanNumber(amountFirst?.[1] || (nameFirst && nameFirst[2]) || "");
    row.price = cleanNumber(price);
    row.debit = cleanNumber(debit);
    const paid = cents(row.debit), displayed = cents(row.price);
    const count = /^[\d,]{1,14}$/.test(row.quantity) ? BigInt(row.quantity.replace(/,/g, "") || "0") : 0n;
    if (paid && count && paid !== displayed * count) {
      const inferred = (paid + count / 2n) / count;
      const diff = inferred * count - paid;
      const precision = !row.price.includes(".") ? 100n : row.price.split(".")[1].length === 1 ? 10n : 1n;
      const tolerance = row.debit.includes(".") ? 0n : 50n;
      if (inferred && diff >= -tolerance && diff <= tolerance && precision > 1n &&
          ((inferred + precision / 2n) / precision) * precision === displayed) {
        row.price = money(inferred);
        row.warning = "Inferred from debit";
      }
    }
    if (sign !== "-") {
      row.warning = "Sale or missing minus";
      row.selected = false;
    }
    trades.push(row);
  }
  return trades;
}

// Keep the first pass in order. Only substitute another reading if the
// name and debit match and the replacement independently balances.
export function crossCheck(primary: Trade[], other: Trade[]) {
  return primary.map((row) => {
    if (!row.selected || typeof validate(row) !== "string") return row;
    const candidates = other.filter(a => a.item === row.item && a.debit === row.debit && a.stamp === row.stamp);
    const alt = candidates.length === 1 ? candidates[0] : undefined;
    if (alt?.selected && alt.item === row.item && alt.debit === row.debit && typeof validate(alt) !== "string")
      return { ...alt, warning: "Second reading" };
    return row;
  });
}

export const keyFor = (item: string) => item.trim().replace(/\s+/g, " ").toLowerCase();

export function summary(rows: Purchase[]) {
  const groups = new Map<string, { item: string; quantity: number; paid: bigint; count: number }>();
  let total = 0n;
  for (const row of rows) {
    const key = keyFor(row.item);
    const group = groups.get(key) ?? { item: row.item, quantity: 0, paid: 0n, count: 0 };
    const paid = cents(row.price) * BigInt(row.quantity);
    group.quantity += row.quantity;
    group.paid += paid;
    group.count++;
    groups.set(key, group);
    total += paid;
  }
  return { total: money(total), items: [...groups.values()].sort((a, b) => a.item.localeCompare(b.item)).map(group => {
    const count = BigInt(group.quantity);
    return { ...group, paid: money(group.paid), average: money((group.paid * 10000n + count / 2n) / count, 6) };
  }) };
}

export function exportText(rows: Purchase[]) {
  const { total, items } = summary(rows);
  return ["EQM • Market purchases", "Item\tBuys\tQuantity\tWeighted ISK/unit\tPaid ISK",
    ...items.map(r => [r.item, r.count, r.quantity, r.average, r.paid].join("\t")),
    "Total paid (ISK)\t" + total, "", "Date / time\tItem\tQuantity\tISK/unit\tPaid ISK",
    ...rows.map(r => [r.stamp, r.item, r.quantity, r.price, money(cents(r.price) * BigInt(r.quantity))].join("\t")),
  ].join("\r\n");
}

const minerals = new Set(["tritanium", "pyerite", "mexallon", "isogen", "nocxium", "zydrine", "megacyte", "morphite"]);

// Collapse identical fills only. The ledger stores unit prices to two decimals.
export function jobLines(rows: Purchase[], existing: ManufacturingLineItem[], replace: boolean) {
  const batches = new Map<string, ManufacturingLineItem>();
  const matches = new Set(rows.map(r => keyFor(r.item)));
  for (const row of rows) {
    const name = keyFor(row.item);
    const key = JSON.stringify([name, row.price]);
    const same = existing.find(line => keyFor(line.item_name) === name);
    const line = batches.get(key) ?? {
      item_name: row.item, exact_name: true, category: same?.category ?? (minerals.has(name) ? "mineral" : "item"),
      quantity: 0, price_paid: Number(row.price), unit_price: same?.unit_price ?? null,
    };
    line.quantity += row.quantity;
    batches.set(key, line);
  }
  const keep = existing.filter(line => !replace || !matches.has(keyFor(line.item_name)));
  const result = [...keep, ...batches.values()];
  if (result.filter(l => l.item_name.trim() && l.quantity > 0).length > 250)
    throw Error("This exceeds the ledger’s 250 input rows. Select fewer purchases or export the report.");
  return result;
}
