// Only pass printable fields to the renderer. No account IDs, links or raw report.
export type CardStat = { group: string; label: string; value: string };
export type Card = {
  title: string;
  scope: string;
  stats: CardStat[];
  page: string;
};

const paper = "#f1f6fa";
const gold = "#f6c575";
const muted = "#a1b7cd";

function sky(ctx: CanvasRenderingContext2D) {
  const gradient = ctx.createLinearGradient(0, 0, 1100, 300);
  gradient.addColorStop(0, "#0c1927");
  gradient.addColorStop(1, "#173345");
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, 1200, 330);
  // Fixed star positions keep each edit visually stable.
  for (let i = 0; i < 285; i++) {
    ctx.fillStyle = "rgba(221,240,255," + (0.09 + (i % 6) / 14) + ")";
    ctx.fillRect((i * 173.51) % 1200, (i * i * 1.647) % 324, i % 3 + 1, 2);
  }
  ctx.save();
  ctx.translate(987, 300);
  const glow = ctx.createRadialGradient(-96, -147, 16, -96, -147, 335);
  glow.addColorStop(0, "#b2fbff");
  glow.addColorStop(.25, "#29869c");
  glow.addColorStop(1, "rgba(8,43,60,0)");
  ctx.fillStyle = glow;
  ctx.fillRect(-450, -300, 665, 335);
  const planet = ctx.createRadialGradient(41, 62, 158, 0, 0, 238);
  planet.addColorStop(0, "#07101d");
  planet.addColorStop(.78, "#0b2233");
  planet.addColorStop(.95, "#165470");
  planet.addColorStop(1, "#92eeff");
  ctx.fillStyle = planet;
  ctx.beginPath();
  ctx.arc(0, 0, 238, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = "#f6c575ab";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.ellipse(0, 0, 460, 84, -.46, 0, 2 * Math.PI);
  ctx.stroke();
  ctx.strokeStyle = "#e3f2ff7a";
  ctx.setLineDash([2, 11]);
  ctx.beginPath();
  ctx.arc(0, 0, 268, 0, 2 * Math.PI);
  ctx.stroke();
  ctx.restore();
  const fade = ctx.createLinearGradient(0, 168, 0, 330);
  fade.addColorStop(0, "#09121d00");
  fade.addColorStop(1, "#09121d");
  ctx.fillStyle = fade;
  ctx.fillRect(0, 168, 1200, 162);
}

export function drawCard(canvas: HTMLCanvasElement, card: Card) {
  const rows = Math.ceil(card.stats.length / 2);
  canvas.width = 1200;
  canvas.height = 408 + rows * 152;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  if (!ctx) throw new Error("Canvas unavailable");
  const text = (s: string, x: number, y: number, size: number, color: string, width: number, weight = 600) => {
    ctx.fillStyle = color;
    ctx.font = weight + " " + size + "px 'Segoe UI', Arial, sans-serif";
    if (ctx.measureText(s).width > width) {
      const fit = Math.max(18, Math.floor(size * width / ctx.measureText(s).width));
      ctx.font = weight + " " + fit + "px 'Segoe UI', Arial, sans-serif";
    }
    ctx.fillText(s, x, y, width);
  };
  ctx.fillStyle = "#09121d";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.save();
  ctx.beginPath();
  ctx.rect(0, 0, canvas.width, 330);
  ctx.clip();
  sky(ctx);
  ctx.restore();
  ctx.fillStyle = gold;
  for (const x of [56, 69, 82]) ctx.fillRect(x, 56, 7, 24);
  text("E V E   Q U A R T E R M A S T E R", 106, 78, 24, gold, 550, 700);
  text(card.title, 50, 185, 86, paper, 825, 750);
  text(card.scope, 56, 248, 35, "#b7d2e3", 745);
  card.stats.forEach(({ group, label, value }, i) => {
    const wide = i === card.stats.length - 1 && i % 2 === 0;
    const x = 52 + (i % 2) * 556;
    const y = 300 + Math.floor(i / 2) * 152;
    const w = wide ? 1096 : 540;
    const accent = group === "Ship kills" ? "#5bdaca" : group === "Ship losses" ? "#ff9481" : gold;
    ctx.fillStyle = "#122333";
    ctx.fillRect(x, y, w, 136);
    ctx.fillStyle = accent;
    ctx.fillRect(x, y, 5, 136);
    text(group.toUpperCase(), x + 26, y + 31, 20, accent, w - 52, 700);
    text(label, x + 26, y + 64, 27, "#cfdeeb", w - 52, 500);
    text(value, x + 24, y + 116, 47, paper, w - 52, 700);
  });
  text("EQM    /    YEARLY WRAP", 52, canvas.height - 43, 23, gold, 450, 700);
  ctx.textAlign = "right";
  text("Recorded activity · UTC" + card.page, 1148, canvas.height - 43, 24, muted, 590);
}
