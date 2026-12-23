// Final defence deck. Every number comes from the report named in that slide's notes.
// Build: node docs/defence/build_defence_deck.js
const path = require("path");
const pptxgen = require("pptxgenjs");
const SKILL = process.env.PPTX_SKILL_DIR ||
  "C:/Users/Dell/.claude/skills/synced/fd898a04-577a-4ce0-b3e5-cb14d23a7f8f_97c50ace-0f48-4e38-ab41-9d034ca39dd8/pptx";
const { applyTheme } = require(path.join(SKILL, "scripts", "apply_theme.js"));

const THEME = {
  name: "Argos Defence", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: { dk1: "1F2A2E", lt1: "FFFFFF", dk2: "0F3D3E", lt2: "EEF4F3", accent1: "D98324", accent2: "2A7F7A",
    accent3: "B23A48", accent4: "9DB8B5", accent5: "5B6B70", accent6: "F3D9B8", hlink: "2A7F7A", folHlink: "5B6B70" },
};
const H = THEME.colors;
const OUT = path.join(__dirname, "Argos_defence_deck.pptx");

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Argos: can a team of AI agents call the market?";
pres.author = "Kishor Timilsena";
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "DARK", background: { color: C.text2 },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.8, y: 0.7, w: 11.7, h: 1.6, fontSize: 40,
    bold: true, color: C.background1, valign: "top", align: "left", margin: 0 }, text: "" } }],
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: C.background1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.45, w: 12.1, h: 0.8, fontSize: 32,
      bold: true, color: C.text2, valign: "middle", align: "left", margin: 0 }, text: "" } },
    { text: { text: "Argos  |  Final defence", options: { x: 0.6, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent5, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: H.accent5, align: "right" },
});

let n = 0;
const id = (s) => `${s} ${++n}`;
const T = (s, text, o) => s.addText(text, { isTextBox: true, margin: 0, fontSize: 16, color: C.text1, valign: "top", objectName: id("Text"), ...o });
const box = (s, x, y, w, h, fill = C.background2) => s.addShape(pres.shapes.ROUNDED_RECTANGLE,
  { x, y, w, h, rectRadius: 0.1, fill: { color: fill }, line: { color: fill }, objectName: id("Card") });
const label = (s, text, x, y, w, h, fill, color, o = {}) => s.addText(text, { shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.1,
  x, y, w, h, fill: { color: fill }, line: { color: fill }, color, fontSize: 14, bold: true, align: "center", valign: "middle",
  margin: 0.05, objectName: id("Box"), ...o });
const arrow = (s, x, y, w) => s.addShape(pres.shapes.LINE, { x, y, w, h: 0, line: { color: C.accent5, width: 1.75, endArrowType: "triangle" }, objectName: id("Arrow") });
const SRC = (s, text) => T(s, text, { x: 0.6, y: 6.62, w: 12.1, h: 0.3, fontSize: 11, color: C.accent5 });
const chart = (extra) => ({ catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt",
  titleFontFace: "+mn-lt", legendFontFace: "+mn-lt", catAxisLabelColor: H.dk1, valAxisLabelColor: H.dk1, dataLabelColor: H.dk1,
  titleColor: H.dk1, legendColor: H.dk1, catAxisLabelFontSize: 13, valAxisLabelFontSize: 12, dataLabelFontSize: 14, titleFontSize: 14,
  legendFontSize: 13, valGridLine: { color: "DDE5E4", size: 0.5 }, catGridLine: { style: "none" }, showTitle: true, showLegend: false, ...extra });
const table = (s, rows, o) => s.addTable(rows.map((r, i) => r.map((c, j) => {
  const cell = typeof c === "object" ? c : { text: c };
  const head = i === 0;
  return { text: cell.text, options: { fontSize: o.fontSize || 14, bold: head || j === 0, color: head ? C.background1 : C.text1,
    fill: { color: head ? C.text2 : i % 2 ? C.background1 : C.background2 }, valign: "middle", ...(cell.o || {}) } };
})), { border: { type: "none" }, margin: [0.04, 0.1, 0.04, 0.1], objectName: id("Table"), ...o });

let section;
const sec = (title) => { section = title; pres.addSection({ title }); };
const slide = (title, notes, masterName = "CONTENT") => {
  const s = pres.addSlide({ masterName, sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  s.addNotes(notes);
  return s;
};

sec("Problem and literature");
// ---------------- main
{
  const s = slide("Can a team of AI agents call the market?",
    `Good morning. I'm Kishor, and my project is called Argos. I built a team of AI agents that works like a trading desk. Then I tested whether it can call the market.`, "DARK");
  T(s, "Argos: building a multi-agent trading desk, then testing whether it works", { x: 0.8, y: 2.35, w: 9.5, h: 1.0, fontSize: 22, color: C.accent6 });
  [["Fundamentals", 0.8], ["News", 2.75], ["Technicals", 4.7], ["Forecast", 6.65], ["Debate", 8.6], ["Risk", 10.55]].forEach(([t, x]) =>
    label(s, t, x, 4.1, 1.75, 0.7, C.accent2, C.background1, { fontSize: 16 }));
  T(s, "Kishor Timilsena\nFuse-AI Fellowship, December 2026", { x: 0.8, y: 5.75, w: 8, h: 0.8, fontSize: 18, color: C.background1 });
}
// ---------------- main
{
  const s = slide("The problem", `I was reading papers on finance and on AI agents, and I found a group that joined the two. Take a trading firm, and give each person's job to an AI agent. I loved the idea. But some of those papers also claimed huge returns, and that made me curious. So I had three questions. Can such a team call where a stock goes next? Do the big returns survive costs and larger samples? And if direction can't be called, can anything else?`);
  T(s, "Where it began", { x: 0.6, y: 1.55, w: 5.3, h: 0.4, fontSize: 20, bold: true, color: C.accent2 });
  T(s, [{ text: "I was reading papers on finance and on AI agents, and some of them joined the two: give each job in a trading firm to an AI agent.", options: { breakLine: true } },
        { text: "The analysts, the committee, the risk manager and the portfolio manager all become agents.", options: { breakLine: true } },
        { text: "Several of these papers then report returns far above the market." }], { x: 0.6, y: 2.1, w: 5.3, h: 4.0, fontSize: 20, paraSpaceAfter: 14 });
  T(s, "What I set out to answer", { x: 6.6, y: 1.55, w: 6.1, h: 0.4, fontSize: 20, bold: true, color: C.accent2 });
  ["Can a team of AI agents call where a stock goes next?", "Do the reported returns survive costs, fair baselines and larger samples?", "If direction is out of reach, can anything else be predicted?"].forEach((t, i) => {
    const y = 2.1 + i * 1.45;
    box(s, 6.6, y, 6.1, 1.2);
    label(s, `${i + 1}`, 6.85, y + 0.3, 0.6, 0.6, C.accent1, C.background1, { shape: pres.shapes.OVAL, rectRadius: undefined, fontSize: 18 });
    T(s, t, { x: 7.75, y, w: 4.7, h: 1.2, fontSize: 19, valign: "middle" });
  });
}
// ---------------- main
{
  const s = slide("Literature: large returns, short tests",
    `These are four well-known systems, two with a single agent and two with several. TradingAgents reports a Sharpe ratio of 8.2. For comparison, holding the US market gave about 0.9. Now look at the test windows. Every one is between three and eight months, on a few large stocks, and none of them states a trading cost. That was the gap I wanted to test.

[Q&A] FinAgent's return is annual; the others cover the window. TradingAgents' authors say in a footnote that their Sharpe is above the range they expected. Source: docs/research/direction_edge_sources.md, section 1a.`);
  table(s, [
    ["System", "Agents", "Test window", "Stock", "Reported return", "Buy and hold", "Reported Sharpe"],
    ["FinMem (2023)", "Single", "Oct 2022 to Apr 2023", "TSLA", "+61.8%", "-18.6%", "2.68"],
    ["FinAgent (2024)", "Single", "Jun 2023 to Jan 2024", "TSLA", "+92.3% a year", "+37.4% a year", "2.01"],
    ["FinCon (2024)", "Multiple", "Oct 2022 to Jun 2023", "TSLA", "+82.9%", "+6.4%", "1.97"],
    ["TradingAgents (2024)", "Multiple", "Jan to Mar 2024", "AAPL", "+26.6%", "-5.2%", { text: "8.21", o: { bold: true, color: C.accent1 } }],
  ], { x: 0.6, y: 1.6, w: 12.1, colW: [2.4, 1.2, 2.5, 0.9, 1.8, 1.7, 1.6], rowH: 0.55 });
  T(s, "A Sharpe ratio measures return per unit of risk. Buying the US market and holding it scored about 0.9 over 2019 to 2026.",
    { x: 0.6, y: 4.75, w: 5.7, h: 1.2, fontSize: 18 });
  T(s, "All four tests cover 3 to 8 months. None reports a trading-cost rate, and TradingAgents gives no significance test.",
    { x: 7.0, y: 4.75, w: 5.7, h: 1.2, fontSize: 18 });
  SRC(s, "Refs [1] to [4]. One headline stock shown per paper. Market Sharpe: SPY 0.88, reports/rules/summary.md");
}
sec("System and method");
// ---------------- main
{
  const s = slide("The Argos system",
    `This is what I built. Three analysts read the chart, the accounts and the news. Kronos, a time-series model, forecasts the price. A gate decides whether the day is worth a debate. If it is, a bull and a bear argue, and a judge picks the stronger case without knowing who wrote which. The risk manager can veto, and the portfolio manager makes the call. Every step goes into a journal, so I can open any saved decision and ask why.

[Q&A] Code: argos/graph.py and argos/nodes. The signal model (argos/learn) sits beside the desk and makes its own BUY, SELL or HOLD decision.`);
  const X = [0.6, 2.365, 4.13, 5.895, 7.66, 9.425, 11.19], W = 1.5, my = 3.05;
  const head = ["Evidence", "Analysts", "Forecast", "Debate", "Judge", "Risk", "Decision"];
  head.forEach((t, i) => T(s, t, { x: X[i], y: 1.45, w: W, h: 0.35, fontSize: 14, bold: true, align: "center", color: C.accent5 }));
  ["Prices", "Filings", "News"].forEach((t, i) => label(s, t, X[0], 1.95 + i * 0.95, W, 0.7, C.background2, C.text1));
  ["Technicals", "Fundamentals", "Sentiment"].forEach((t, i) => label(s, t, X[1], 1.95 + i * 0.95, W, 0.7, C.accent2, C.background1));
  label(s, "Kronos", X[2], 2.35, W, 0.7, C.accent1, C.background1);
  label(s, "Skip or debate gate", X[2], 3.4, W, 0.75, C.background2, C.text1);
  label(s, "Bull", X[3], 2.35, W, 0.7, C.accent2, C.background1);
  label(s, "Bear", X[3], 3.4, W, 0.75, C.accent3, C.background1);
  label(s, "Blind judge", X[4], 2.75, W, 0.95, C.text2, C.background1);
  label(s, "Risk manager", X[5], 2.75, W, 0.95, C.text2, C.background1);
  label(s, "Portfolio manager", X[6], 2.75, W, 0.95, C.text2, C.background1);
  for (let i = 0; i < 6; i++) arrow(s, X[i] + W + 0.02, 3.225, 0.225);
  T(s, "BUY, SELL or HOLD", { x: 10.7, y: 3.85, w: 2.0, h: 0.4, fontSize: 14, bold: true, align: "right", color: C.accent1 });
  label(s, "Journal: every prompt, answer, confidence, vote and final action", 0.6, 4.95, 12.09, 0.6, C.background2, C.text1, { fontSize: 16 });
  label(s, "Backtest and evaluation: costs, buy-and-hold, always-up, confidence intervals", 0.6, 5.75, 12.09, 0.6, C.background2, C.text1, { fontSize: 16 });
}
// ---------------- main
{
  const s = slide("How I tested it",
    `I tested at two levels. The signal model made a BUY, SELL or HOLD decision for 244 stocks, every week for almost eleven years. That gives 251,720 scored decisions. The AI agents are slower and cost money, so there the count is 720 judged debates. For the edge tests I wrote the pass rule down before I ran them. And I always compared with two simple rivals: say up every time, or just hold the stock.

[Q&A] 251,720 = 126,226 one-week + 125,494 one-month decisions on the same 126,470 stock-weeks, so the two horizons overlap. One week: 9,323 BUY, 5,387 SELL, 111,516 HOLD. NVIDIA alone has 1,137 of them. Rule: argmax policy in scripts/diagnostics/signal_ml.py; data: ml_oos.pkl; report: reports/signal_census/ml.md. The 720 judge verdicts are counted in logs/llm_cache.sqlite and include re-runs of the same dates; 461 desk decisions have full journals in logs/decisions. The signal model is not an LLM agent; say so if asked. Early agent studies were exploratory.`);
  [["251,720", "BUY, SELL or HOLD decisions scored", "signal model, 244 stocks, 2016 to 2026"],
   ["720", "debates judged by the AI agents", "461 desk decisions with a full journal"],
   ["1,548", "Kronos price forecasts scored", "987 more wait on free GPU time"]].forEach(([a, b, c], i) => {
    const x = 0.6 + i * 4.13;
    box(s, x, 1.55, 3.85, 2.2);
    T(s, a, { x: x + 0.25, y: 1.7, w: 3.4, h: 0.85, fontSize: 48, bold: true, color: C.accent2, fontFace: THEME.headFontFace });
    T(s, b, { x: x + 0.25, y: 2.65, w: 3.4, h: 0.35, fontSize: 16, bold: true });
    T(s, c, { x: x + 0.25, y: 3.08, w: 3.4, h: 0.35, fontSize: 14, color: C.accent5 });
  });
  table(s, [
    ["Rule", "Why it is there"],
    ["Write the pass rule before the run", "So I cannot move the target after seeing the result"],
    ["Subtract trading costs", "A small edge can disappear once each trade costs 0.10%"],
    ["Compare with \"always up\" and buy-and-hold", "In a rising market, saying BUY every time looks clever"],
    ["Give a 95% interval", "17 trades prove far less than 126,000"],
  ], { x: 0.6, y: 4.1, w: 12.1, colW: [5.0, 7.1], rowH: 0.46, fontSize: 16 });
}
sec("Results");
// ---------------- main
{
  const s = slide("Result 1: 82% right, and holding earned more",
    `My first result looked just like the papers. On NVIDIA in 2024 my desk was right 82 percent of the time. In the first quarter its Sharpe was 4.5. I was very excited. Then I asked, compared to what? All 17 calls were BUY, in a year when NVIDIA tripled. The desk turned 100 dollars into 184. Holding the stock gave 304. And over all 316 decisions I re-scored, the desk was right 75 percent of the time, while always saying up scored 72. With 36 trades, I can't tell those two apart.

[Q&A] 82% is the full year, 14 of 17. January to March alone was 6 of 7, +45.5%. Agents ran on GPT-4o and GPT-4o-mini. Source: reports/edge_hunt/protocol_compare.md.`);
  const desk = [110.3, 116.4, 116.4, 122.0, 122.0, 129.0, 129.0, 146.2, 146.2, 146.2, 146.2, 151.3, 145.5, 138.8, 142.1, 134.0, 134.0, 134.0, 135.2, 135.2, 135.2, 135.2, 135.2, 135.2, 135.2, 135.2, 148.7, 148.7, 148.7, 148.7, 149.5, 166.5, 182.4, 183.9, 183.9, 184.1, 184.1, 184.1, 184.1, 184.1, 184.1, 184.1, 184.1, 184.1, 184.1, 184.1, 184.1, 184.1, 184.1, 184.1, 184.1, 184.1, 184.1];
  const hold = [110.3, 116.4, 123.6, 129.6, 140.8, 148.9, 139.3, 157.8, 172.4, 184.3, 179.3, 185.6, 178.4, 170.2, 174.3, 164.4, 172.3, 180.6, 182.2, 190.2, 229.0, 234.1, 243.1, 272.6, 254.1, 247.2, 271.9, 261.5, 253.7, 214.7, 215.8, 240.4, 263.4, 265.5, 219.8, 220.0, 235.3, 246.0, 238.2, 270.5, 267.9, 292.3, 287.5, 284.8, 301.9, 299.3, 278.7, 295.4, 284.5, 274.7, 295.4, 291.4, 304.0];
  const labels = desk.map((_, i) => `Week ${i + 1}`);
  s.addChart(pres.charts.LINE, [{ name: "Buy and hold NVIDIA", labels, values: hold }, { name: "Argos desk", labels, values: desk }],
    chart({ x: 0.5, y: 1.4, w: 7.6, h: 5.1, chartColors: [C.accent4, C.accent1], lineSize: 3, lineDataSymbol: "none", showLegend: true, legendPos: "b",
      title: "Value of $100 through 2024, before costs", valAxisMinVal: 50, valAxisMaxVal: 350, catAxisLabelFrequency: 8, objectName: "NVIDIA 2024 chart",
      altText: "Line chart: buy and hold ends at 304 dollars, the Argos desk at 184" }));
  table(s, [
    ["NVIDIA, 2024", "Desk", "Hold"],
    ["Calls right", { text: "82%", o: { bold: true, color: C.accent1 } }, "n/a"],
    ["Return", "+84%", { text: "+204%", o: { bold: true } }],
    ["Best quarter Sharpe", "4.53", { text: "5.83", o: { bold: true } }],
  ], { x: 8.5, y: 1.55, w: 4.2, colW: [2.2, 1.0, 1.0], rowH: 0.45 });
  T(s, "14 of 17 calls were right. All 17 were BUY, in a year when the stock tripled.", { x: 8.5, y: 3.55, w: 4.2, h: 0.75, fontSize: 17 });
  box(s, 8.5, 4.75, 4.2, 1.65);
  T(s, [{ text: "All 316 decisions, 8 stocks", options: { bold: true, breakLine: true } },
        { text: "Desk right on 75.0% of 36 trades", options: { breakLine: true } },
        { text: "\"Always up\", same weeks: 72.2%", options: { breakLine: true } },
        { text: "95% interval: 58.9% to 86.2%" }], { x: 8.75, y: 4.95, w: 3.8, h: 1.3, fontSize: 16 });
  SRC(s, "reports/edge_hunt/protocol_compare.md");
}
// ---------------- main
{
  const s = slide("Result 2: the TradingAgents test, on my system",
    `Next I took the test from the TradingAgents paper: Apple, January to March 2024, a decision every trading day, scored their way. I ran it on my system. They reported plus 26.6 percent. I got minus 9, about the same as holding Apple. My agents bought ten times and never sold, so they rode the stock down. To be clear, I used their test setup with my own system and a smaller model, and only Apple finished. So their result did not reproduce here. I did not test their code.

[Q&A] My buy-and-hold is -8.9%, theirs is -5.2%, so entry and exit days differ a little. Model: Gemini 3.5 Flash-Lite, free tier. 64 decisions journalled, 62 scored. Source: reports/edge_hunt/ta_replication.md; plan P2 in docs/plan/edge_hunt.md.`);
  s.addChart(pres.charts.BAR, [{ name: "Return", labels: ["TradingAgents reported", "My desk", "Buy and hold (my run)"], values: [26.62, -9.04, -8.93] }],
    chart({ x: 0.5, y: 1.4, w: 7.0, h: 5.1, barDir: "col", chartColors: [H.accent4, H.accent1, H.accent2], invertedColors: [H.accent1], barGapWidthPct: 70,
      title: "Apple, January to March 2024: return (%)", showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "+0.0;-0.0",
      catAxisLabelPos: "low", valAxisMinVal: -20, valAxisMaxVal: 40, objectName: "Apple replication chart",
      altText: "Bar chart: TradingAgents reported +26.6 percent, my desk -9.0, buy and hold -8.9" }));
  table(s, [
    ["", "Reported", "My desk", "Hold"],
    ["Sharpe ratio", "8.21", "-2.41", "-1.83"],
    ["Largest fall", "0.91%", "10.75%", "n/a"],
    ["Next-day calls", "n/a", "40.0%", "40.0%*"],
  ], { x: 7.9, y: 1.55, w: 4.8, colW: [1.6, 1.1, 1.1, 1.0], rowH: 0.48 });
  T(s, "* \"always up\" on the same 40 days", { x: 7.9, y: 3.55, w: 4.8, h: 0.3, fontSize: 12, color: C.accent5 });
  T(s, "Limits of this test", { x: 7.9, y: 4.15, w: 4.8, h: 0.35, fontSize: 18, bold: true, color: C.accent3 });
  T(s, [{ text: "Their test setup, run on my system", options: { bullet: true, breakLine: true } },
        { text: "A different model: Gemini 3.5 Flash-Lite", options: { bullet: true, breakLine: true } },
        { text: "One stock and one quarter, so preliminary", options: { bullet: true, breakLine: true } },
        { text: "Google stopped part-way; Amazon never ran", options: { bullet: true } }],
    { x: 7.9, y: 4.6, w: 4.8, h: 1.8, fontSize: 16, paraSpaceAfter: 5 });
  SRC(s, "reports/edge_hunt/ta_replication.md. Reported figures: TradingAgents [1], Table 1.");
}
// ---------------- main
{
  const s = slide("Result 3: size is predictable, direction is not",
    `This is the result I trust most, because the sample is large. I gave the signal model 55 signals and asked two things. Will the stock go up or down? And will it make a big move? A score of 0.5 is guessing. On direction it scored 0.52. On size it scored 0.79. So we can tell that a storm is coming, and still not know which way the wind will blow.

[Q&A] AUC, one-week horizon, 126,226 unseen stock-weeks. Direction accuracy 52.7% against 54.2% for always up. Source: reports/signal_census/ml.md.`);
  s.addChart(pres.charts.BAR, [{ name: "AUC", labels: ["Up or down?", "Big move or small?"], values: [0.519, 0.786] }],
    chart({ x: 0.5, y: 1.4, w: 6.6, h: 5.1, barDir: "col", chartColors: [H.accent3, H.accent2], barGapWidthPct: 80, title: "Next week: how well a model separates the two outcomes (AUC)",
      showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", valAxisMinVal: 0.5, valAxisMaxVal: 0.9, valAxisMajorUnit: 0.1,
      valAxisLabelFormatCode: "0.0", objectName: "Direction versus size chart", altText: "Bar chart: AUC 0.52 for direction and 0.79 for move size; 0.5 is guessing" }));
  T(s, "126,226", { x: 7.6, y: 1.55, w: 5.1, h: 0.95, fontSize: 54, bold: true, color: C.accent2, fontFace: THEME.headFontFace });
  T(s, "stock-weeks the model had never seen, 2016 to 2026", { x: 7.6, y: 2.6, w: 5.1, h: 0.65, fontSize: 18 });
  table(s, [["Direction accuracy", "Share right"], ["Model with 55 signals", "52.7%"], ["Saying \"up\" every time", "54.2%"]],
    { x: 7.6, y: 3.6, w: 5.1, colW: [3.5, 1.6], rowH: 0.48, fontSize: 16 });
  T(s, "The chart starts at 0.5 because 0.5 is what guessing scores. A perfect model scores 1.0.", { x: 7.6, y: 5.4, w: 5.1, h: 0.8, fontSize: 16, color: C.accent5 });
  SRC(s, "reports/signal_census/ml.md");
}
// ---------------- main
{
  const F = { text: "Failed", o: { bold: true, color: C.accent3 } }, P = { text: "Passed", o: { bold: true, color: C.accent2 } };
  const s = slide("Result 4: ten ideas for an edge, one passed",
    `I didn't want to stop there, so I went hunting for an edge. These are ten of the ideas I tested. Kronos on NVIDIA, buying on fear, insider trades, company filings: they all failed. I stacked four strategies, and the Sharpe rose from 0.80 to 1.15. That looks good, but it could still be luck, so by my own rule it failed. One idea passed: ranking stocks against each other every month. It doesn't say whether the market will rise. It says which stocks should do better than the rest.

[Q&A] Details of the ranker are on the backup slide. Sources: reports/edge_hunt/*.md, reports/experiments/book_review.md.`);
  table(s, [
    ["What I tried", "Result (returns are after costs; 95% interval in brackets)", "Verdict"],
    ["Kronos on NVIDIA's weekly direction", "46.7% right over 92 weeks; \"always up\" 54.3%", F],
    ["Buying when the market is fearful", "+0.51 points a month [-0.82, +1.84]", F],
    ["Weekly reversal", "-0.19% a week [-0.54, +0.14]", F],
    ["Drift after earnings", "-0.60% a month [-1.44, +0.06]", F],
    ["Insider buying and selling", "Picks right went from 52.7% to 51.8%", F],
    ["Wording changes in 11,676 company filings", "-0.36% a month [-0.62, -0.11]", F],
    ["Trend following on 9 funds", "+0.09% a month [-0.08, +0.26]", F],
    ["AI agent reviewing 396 stock picks", "Dropped picks did better than the ones it kept", F],
    ["Stacking four strategies", "Sharpe 0.80 to 1.15; gain +0.34 [-0.16, +0.84]", F],
    ["Ranking stocks against each other, monthly", "+1.31% a month [+0.55, +2.10]", P],
  ], { x: 0.6, y: 1.4, w: 12.1, colW: [4.8, 6.0, 1.3], rowH: 0.455, fontSize: 15 });
  SRC(s, "reports/edge_hunt/ and reports/experiments/book_review.md. Pass rules: docs/plan/edge_hunt.md");
}
sec("Discussion");
// ---------------- main
{
  const s = slide("Four other studies point the same way",
    `I'm not alone in this. Four other studies point the same way. FINSABER re-ran two of these systems with costs, on a much wider set of stocks, and simply holding won. Profit Mirage found that TradingAgents' Sharpe fell by 56 percent after the model's training cutoff. And GPT-4o called the S&P 500's direction 81 percent of the time before its cutoff, and 46 percent after. Some of that early skill may be memory.

[Q&A] Source: docs/research/direction_edge_sources.md, sections 1b and 1c.`);
  table(s, [
    ["Study", "What they did", "What happened"],
    ["FINSABER (2025) [5]", "Re-ran FinMem and FinAgent on 91 past S&P 500 stocks, with costs", "Sharpe: hold 0.32, FinAgent 0.09, FinMem -0.25"],
    ["Profit Mirage (2025) [6]", "Compared agents before and after the model's training cutoff", "TradingAgents' Sharpe fell 56%"],
    ["StockBench (2025) [7]", "14 models, 20 stocks, March to June 2025", "Best model +2.5%, passive baseline +0.4%"],
    ["Lopez-Lira et al. (2025) [8]", "Asked GPT-4o for the S&P 500's next-day direction", "81% right before its cutoff, 46% after"],
  ], { x: 0.6, y: 1.6, w: 12.1, colW: [3.0, 5.1, 4.0], rowH: 0.72, fontSize: 16 });
  box(s, 0.6, 5.45, 12.1, 0.95);
  T(s, "In these studies, longer windows, costs and unseen data all brought the results down.", { x: 0.9, y: 5.45, w: 11.5, h: 0.95, fontSize: 20, bold: true, valign: "middle", color: C.text2 });
}
// ---------------- main
{
  const s = slide("Discussion: why direction is so hard to call",
    `So why is direction so hard? This is my reading. A price moves because thousands of people and machines act at once, and every trade changes the situation for the next one. By the time an agent reads the news, the price has often moved. And once an edge is published, people trade it away. On the right is what I measured, and it fits.

[Q&A] The left column is my interpretation. The news figure rests on 30 calls (reports/autopsy/brain_forensics). Filing wording: published at 0.34 to 0.58% a month, not found here (reports/edge_hunt/lazy_prices.md).`);
  T(s, "What I think is happening", { x: 0.6, y: 1.5, w: 5.9, h: 0.4, fontSize: 18, bold: true, color: C.accent5 });
  T(s, "What I measured", { x: 7.5, y: 1.5, w: 5.2, h: 0.4, fontSize: 18, bold: true, color: C.accent2 });
  [["Thousands of people and machines act at once, and each trade changes the conditions for the next", "55 signals together gave a direction score of 0.52, where 0.50 is guessing"],
   ["Public news is already in the price when an agent reads it", "News mood matched the past week 83% of the time and the next week 37% (30 calls)"],
   ["Once an edge is published, others trade it away", "The published filing-wording effect was absent in 216 months of data"],
   ["In a rising market, any system that says BUY looks smart", "All 17 NVIDIA calls were BUY, and holding earned more"]].forEach(([a, b], i) => {
    const y = 2.05 + i * 1.13;
    label(s, a, 0.6, y, 5.9, 0.93, C.background2, C.text1, { fontSize: 16, bold: false, align: "left", margin: 10 });
    arrow(s, 6.65, y + 0.465, 0.7);
    label(s, b, 7.5, y, 5.2, 0.93, C.accent2, C.background1, { fontSize: 16, bold: false, align: "left", margin: 10 });
  });
}
// ---------------- main
{
  const s = slide("Limitations and next steps",
    `There are limits. The agents traded only 36 times in the decisions I re-scored. My TradingAgents test covers one stock on my own system. Free GPU time ran out, so some runs had no Kronos. The next steps follow from that: more stocks, their released code, and only dates the model has not seen.

[Q&A] Desk journals with a Kronos forecast: 345; without: 118. Unfinished ranking test: 987 of 4,048 forecasts done.`);
  table(s, [
    ["Limitation", "What it means", "Next step"],
    ["The agents traded 36 times in 316 re-scored decisions", "I found no skill, but the sample is small", "Run more stocks, only on dates after the model's cutoff"],
    ["TradingAgents test: one stock, on my system", "Their result did not reproduce here; their code is untested", "Run their released code on the same days"],
    ["Free Colab GPU time ran out", "Some desk runs had no Kronos, and its ranking test is unfinished", "Finish the 3,061 forecasts still missing"],
    ["Newer models may remember 2024", "That would help the agents, and they still did not win", "Keep 2024 out of future tests"],
    ["US stocks, weekly and monthly calls", "I cannot speak for other markets or day trading", "Test other markets"],
  ], { x: 0.6, y: 1.55, w: 12.1, colW: [4.1, 4.3, 3.7], rowH: 0.8, fontSize: 16 });
}
// ---------------- main
{
  const s = slide("Conclusion",
    `So, can a team of AI agents call the market? In my tests, no. The system itself works. It gathers evidence, argues both sides and records every step. But a market has too many moving parts, and I found no skill at calling its direction. When you see a huge return, ask how long the test was, what it cost, and what holding would have made. I now use Argos for research, and the trader decides. Thank you. I'm happy to take questions.

[Demo] Play the demo video after this slide.`, "DARK");
  [["The desk works as a system", "It gathers evidence, argues both sides and records every step."],
   ["I found no skill at calling direction", "The agents, Kronos, a model with 55 signals: none clearly beat saying \"up\" every time."],
   ["Short tests in rising markets mislead", "82% on NVIDIA was real, and holding the stock still earned more."],
   ["Agents can help with research", "Argos now prepares the evidence and the risks. The trader decides."]].forEach(([a, b], i) => {
    const y = 1.95 + i * 1.22;
    label(s, `${i + 1}`, 0.8, y + 0.05, 0.6, 0.6, C.accent1, C.background1, { shape: pres.shapes.OVAL, rectRadius: undefined, fontSize: 18 });
    T(s, a, { x: 1.75, y, w: 10.6, h: 0.42, fontSize: 22, bold: true, color: C.background1 });
    T(s, b, { x: 1.75, y: y + 0.45, w: 10.6, h: 0.4, fontSize: 18, color: C.accent6 });
  });
}
sec("Backup");
// ---------------- backup
{
  const s = slide("References",
    `[Q&A only] Leave this up during questions.`);
  const refs = [
    "[1] Xiao et al. TradingAgents: Multi-Agents LLM Financial Trading Framework. arXiv:2412.20138",
    "[2] Yu et al. FinMem: A Performance-Enhanced LLM Trading Agent with Layered Memory and Character Design. arXiv:2311.13743",
    "[3] Zhang et al. (FinAgent) A Multimodal Foundation Agent for Financial Trading. arXiv:2402.18485",
    "[4] Yu et al. FinCon: A Synthesized LLM Multi-Agent System with Conceptual Verbal Reinforcement. arXiv:2407.06567",
    "[5] Li et al. (FINSABER) Can LLM-based Financial Investing Strategies Outperform the Market in Long Run? arXiv:2505.07078",
    "[6] Li et al. Profit Mirage: Revisiting Information Leakage in LLM-based Financial Agents. arXiv:2510.07920",
    "[7] Chen et al. StockBench: Can LLM Agents Trade Stocks Profitably In Real-world Markets? arXiv:2510.02209",
    "[8] Lopez-Lira, Tang and Zhu. The Memorization Problem: Can We Trust LLMs' Economic Forecasts? arXiv:2504.14765",
    "[9] Shi et al. Kronos: A Foundation Model for the Language of Financial Markets. arXiv:2508.02739",
  ];
  T(s, refs.map((r, i) => ({ text: r, options: { breakLine: i < refs.length - 1 } })), { x: 0.6, y: 1.55, w: 12.1, h: 4.1, fontSize: 16, paraSpaceAfter: 8 });
  box(s, 0.6, 5.85, 12.1, 0.8);
  T(s, "Test rules: docs/plan/edge_hunt.md     Results: reports/     Agent decisions: logs/decisions/", { x: 0.9, y: 5.85, w: 11.5, h: 0.8, fontSize: 16, valign: "middle" });
}

// ---------------- backup
{
  const s = slide("Backup: the ranking model that passed",
    `[Q&A only] A statistical model orders the stocks each month, buys the top ten percent and shorts the bottom ten percent. Trained on one group, tested on 184 stocks it had never seen. A different rebalance week gives +1.00% instead of +1.31%. The 184 names were listed from memory, so failed companies are under-represented. Flat 0.20% cost, no borrowing fee. Sources: reports/edge_hunt/replication.md, sector_pairs.md.`);
  s.addChart(pres.charts.BAR, [{ name: "Return", labels: ["2016 to 2019", "2020 to 2023", "2024 to 2026"], values: [1.531, 1.074, 1.353] }],
    chart({ x: 0.5, y: 1.4, w: 6.8, h: 5.1, barDir: "col", chartColors: [C.accent2], barGapWidthPct: 70, title: "Top 10% minus bottom 10%, average % a month after costs",
      showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "+0.00", valAxisMinVal: 0, valAxisMaxVal: 2, valAxisMajorUnit: 0.5, valAxisLabelFormatCode: "0.0",
      objectName: "Ranker by period chart", altText: "Bar chart: monthly return +1.53, +1.07 and +1.35 percent in the three periods" }));
  T(s, "+1.31%", { x: 7.7, y: 1.55, w: 5, h: 0.95, fontSize: 54, bold: true, color: C.accent2, fontFace: THEME.headFontFace });
  T(s, "a month on 184 stocks the model had never seen (95% interval +0.55 to +2.10, 142 months)", { x: 7.7, y: 2.6, w: 5, h: 0.95, fontSize: 18 });
  T(s, [{ text: "About 53% of picks are right, so it needs many picks at once", options: { bullet: true, breakLine: true } },
        { text: "It is a statistical model, with no AI agents in it", options: { bullet: true, breakLine: true } },
        { text: "With a different rebalance week it made +1.00% a month", options: { bullet: true, breakLine: true } },
        { text: "Failed companies are under-represented, which may flatter it", options: { bullet: true, breakLine: true } },
        { text: "Share-borrowing fees are not included", options: { bullet: true } }], { x: 7.7, y: 3.75, w: 5, h: 2.7, fontSize: 16, paraSpaceAfter: 6 });
  SRC(s, "reports/edge_hunt/replication.md, reports/edge_hunt/sector_pairs.md");
}
// ---------------- backup
{
  const s = slide("Backup: how the agents behaved",
    `[Q&A only] In 212 debates neither side ever changed its position. The longer argument won 66% of the time; that is a correlation, and a 16-debate follow-up did not confirm that length causes it. Agents almost never invented a number. Sources: reports/debate/summary.md Q1, Q3, Q8; reports/rejudge/pilot1.md; reports/autopsy/brain_forensics.`);
  [["0 of 212", "debates where the bull or the bear changed sides", C.accent3],
   ["66%", "of verdicts went to the longer argument (137 of 209)", C.accent1],
   ["83% vs 37%", "How often news mood agreed with last week's price move, and with next week's (30 calls)", C.accent1],
   ["3 of 7,832", "numbers quoted by the agents were missing from their evidence", C.accent2]].forEach(([a, b, col], i) => {
    const x = 0.6 + (i % 2) * 6.2, y = 1.55 + Math.floor(i / 2) * 2.5;
    box(s, x, y, 5.9, 2.2);
    T(s, a, { x: x + 0.3, y: y + 0.2, w: 5.3, h: 0.85, fontSize: 42, bold: true, color: col, fontFace: THEME.headFontFace });
    T(s, b, { x: x + 0.3, y: y + 1.15, w: 5.3, h: 0.85, fontSize: 18 });
  });
  SRC(s, "reports/debate/summary.md (212 decisions, 4 stocks, 2024), reports/autopsy/brain_forensics/ (65 decisions, 2026)");
}
// ---------------- backup
{
  const s = slide("Backup: what I set out to improve",
    `[Q&A only] The four things I tried to do better than the systems I read about.`);
  [["Clear roles", "Each agent has one job and one kind of evidence. The judge does not see who is the bull and who is the bear."],
   ["Real statistics", "Indicators, volatility, earnings dates and valuation are calculated in code and handed to the agents."],
   ["A time-series model", "Kronos, trained on price candles from 45 exchanges, forecasts a range of future paths."],
   ["A full record", "Every prompt, answer, confidence and vote is saved, so a decision can be checked months later."]].forEach(([h, b], i) => {
    const x = 0.6 + (i % 2) * 6.2, y = 1.6 + Math.floor(i / 2) * 2.45;
    box(s, x, y, 5.9, 2.15);
    T(s, h, { x: x + 0.3, y: y + 0.25, w: 5.3, h: 0.45, fontSize: 22, bold: true, color: C.accent2 });
    T(s, b, { x: x + 0.3, y: y + 0.8, w: 5.3, h: 1.15, fontSize: 18 });
  });
}
(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
