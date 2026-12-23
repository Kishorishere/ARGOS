// Final defence deck: Argos as a research helper. Every number is from docs/FINAL_RESULTS.md and the
// reports it cites (reports/edge_hunt/*). Build: node docs/defence/build_research_helper_deck.js
const path = require("path");
const pptxgen = require("pptxgenjs");
const SKILL = process.env.PPTX_SKILL_DIR ||
  "C:/Users/Dell/.claude/skills/synced/fd898a04-577a-4ce0-b3e5-cb14d23a7f8f_97c50ace-0f48-4e38-ab41-9d034ca39dd8/pptx";
const { applyTheme } = require(path.join(SKILL, "scripts", "apply_theme.js"));

const THEME = {
  name: "Argos Research",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1C1C28", lt1: "FFFFFF", dk2: "1E2761", lt2: "F3F4F8",
    accent1: "F96167", accent2: "FBBF24", accent3: "22A35A", accent4: "A7BFE8",
    accent5: "6B7280", accent6: "E5484D", hlink: "1E2761", folHlink: "6B7280",
  },
};
const H = THEME.colors;
const OUT = path.join(__dirname, "Argos_research_helper_deck.pptx");
const FOOT = "Argos  ·  Final Defence  ·  Fuse-AI Fellowship";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Argos: an AI research desk for traders";
pres.author = "Kishor Timilsena";
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "DARK",
  background: { color: C.text2 },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.8, y: 0.7, w: 11.7, h: 1.2, fontSize: 40,
    bold: true, color: C.background1, valign: "top", align: "left", margin: 0 }, text: "" } }],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.4, w: 12.1, h: 0.9, fontSize: 30,
      bold: true, color: C.text2, valign: "top", align: "left", margin: 0 }, text: "" } },
    { text: { text: FOOT, options: { x: 0.6, y: 7.0, w: 8, h: 0.3, fontSize: 10, color: C.accent5, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: H.accent5, align: "right" },
});

let n = 0;
const id = (s) => `${s}_${++n}`;
const T = (slide, text, o) => slide.addText(text, { isTextBox: true, margin: 0, objectName: id("text"), ...o });
const card = (slide, x, y, w, h, fill = C.background2) =>
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill },
    line: { color: fill }, objectName: id("card") });
const badge = (slide, x, y, label, fill = C.accent1) => {
  slide.addShape(pres.shapes.OVAL, { x, y, w: 0.5, h: 0.5, fill: { color: fill }, line: { color: fill }, objectName: id("badge") });
  T(slide, label, { x, y, w: 0.5, h: 0.5, fontSize: 16, bold: true, color: C.background1, align: "center", valign: "middle" });
};
const chartText = {
  catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", titleFontFace: "+mn-lt",
  catAxisLabelColor: H.dk1, valAxisLabelColor: H.accent5, dataLabelColor: H.dk1,
  catAxisLabelFontSize: 13, valAxisLabelFontSize: 11, dataLabelFontSize: 14, titleFontSize: 14, titleColor: H.dk1,
};
const table = (slide, rows, o) => slide.addTable(rows.map((r, i) => r.map((c) => ({
  text: String(c), options: { bold: i === 0, color: i === 0 ? H.lt1 : H.dk1, fill: { color: i === 0 ? H.dk2 : (i % 2 ? H.lt2 : H.lt1) },
    fontFace: "Calibri", fontSize: 15, valign: "middle", margin: [4, 8, 4, 8] } }))), { objectName: id("table"), border: { type: "none" }, ...o });

// 1 ── Title
pres.addSection({ title: "Opening" });
let s = pres.addSlide({ masterName: "DARK", sectionTitle: "Opening" });
s.addText("ARGOS", { placeholder: "title" });
T(s, "An AI research desk for traders", { x: 0.8, y: 2.2, w: 11.5, h: 0.8, fontSize: 32, color: C.accent4, fontFace: "Cambria" });
T(s, "What six months of testing taught us about AI agents and stock direction", { x: 0.8, y: 3.05, w: 11.5, h: 0.6, fontSize: 20, color: C.background1, italic: true });
T(s, "Kishor Timilsena  ·  Final Defence  ·  December 2026", { x: 0.8, y: 6.3, w: 11.5, h: 0.4, fontSize: 14, color: C.accent4 });
s.addNotes("We set out to build AI agents that make trading decisions. We tested them carefully. This talk is what we found, and how it changed what Argos is.");

// 2 ── The answer up front
s = pres.addSlide({ masterName: "DARK", sectionTitle: "Opening" });
s.addText("The answer, up front", { placeholder: "title" });
[["53%", "of picks right overall\n(140 monthly books, 2016-2026)"], ["82%", "best case: NVDA in its\n2024 boom (17 calls)"], ["40%", "worst case: AAPL, Q1 2024\n(fresh run, 40 days)"]]
  .forEach(([big, small], i) => {
    const x = 0.8 + i * 4.0;
    T(s, big, { x, y: 2.0, w: 3.6, h: 1.2, fontSize: 64, bold: true, color: i === 0 ? C.accent2 : C.background1, fontFace: "Cambria" });
    T(s, small, { x, y: 3.3, w: 3.6, h: 0.9, fontSize: 16, color: C.accent4 });
  });
T(s, [
  { text: "Accuracy swings with the stock and the period. ", options: { bold: true } },
  { text: "The market is too volatile for AI agents to make the decision. So Argos now helps the trader research, and the trader decides." },
], { x: 0.8, y: 4.8, w: 11.7, h: 1.1, fontSize: 20, color: C.background1 });
s.addNotes("53% is the overall hit rate of our best component, the stock ranker, over 140 monthly books of mid-cap picks (reports/edge_hunt/sector_pairs.md); a coin flip is 50%. On a booming stock it looked like 82%; on AAPL in early 2024 it was 40%. That spread is the main finding.");

// 3 ── What we built first
pres.addSection({ title: "What we built" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "What we built" });
s.addText("Version 1: a desk of AI agents that decided trades", { placeholder: "title" });
const v1 = ["Technicals\nRSI, MACD, Bollinger", "Kronos\nprice forecast", "Fundamentals\n& news", "Bull vs Bear\ndebate", "Judge", "Risk manager", "Portfolio manager\nBUY / SELL / HOLD"];
v1.forEach((t, i) => {
  const x = 0.6 + i * 1.75;
  card(s, x, 2.0, 1.6, 1.6, i >= 4 ? C.accent4 : C.background2);
  T(s, t, { x: x + 0.08, y: 2.0, w: 1.44, h: 1.6, fontSize: 13, bold: true, color: C.text2, align: "center", valign: "middle" });
});
T(s, "Every agent's prompt, answer and confidence was saved, so any decision can be checked afterwards.",
  { x: 0.6, y: 4.1, w: 12, h: 0.5, fontSize: 18, color: C.text1 });
T(s, "Question: can this desk call where a stock goes next?", { x: 0.6, y: 4.8, w: 12, h: 0.5, fontSize: 20, bold: true, color: C.accent1 });
s.addNotes("The first Argos was a full desk: analysts, a time-series forecaster called Kronos, a bull and a bear arguing, a judge, a risk manager and a portfolio manager who made the final call. Everything was journalled.");

// 4 ── How we tested
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "What we built" });
s.addText("How we tested it", { placeholder: "title" });
[
  ["1", "Rules first", "Each test's pass rule was written down before it ran, so results could not be tuned after the fact."],
  ["2", "Unseen data", "Tested on stocks and dates the models had not been built on."],
  ["3", "Real costs", "Trading costs taken out of every return."],
  ["4", "Fair baselines", "Compared with a coin flip, with \"always up\", and with simply buying and holding."],
].forEach(([num, head, body], i) => {
  const x = 0.6 + (i % 2) * 6.15, y = 1.6 + Math.floor(i / 2) * 2.55;
  card(s, x, y, 5.95, 2.3);
  badge(s, x + 0.3, y + 0.3, num, C.text2);
  T(s, head, { x: x + 1.0, y: y + 0.3, w: 4.7, h: 0.5, fontSize: 20, bold: true, color: C.text2, valign: "middle" });
  T(s, body, { x: x + 1.0, y: y + 0.9, w: 4.7, h: 1.2, fontSize: 16, color: C.text1, valign: "top" });
});
s.addNotes("Four rules. The important one is the last: a stock that rose most weeks makes \"buy\" look smart. We always compared with that.");

// 5 ── Accuracy swings
pres.addSection({ title: "Results" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Accuracy depends on the stock and the period", { placeholder: "title" });
s.addChart(pres.charts.BAR, [{ name: "Accuracy", labels: ["NVDA 2024\n(boom year)", "Stock ranker\noverall", "Agents, one stock,\nnext week (about)", "Kronos on NVDA\n2025-26", "AAPL Q1 2024\n(fresh run)"],
  values: [82, 53, 50, 47, 40] }], {
  ...chartText, x: 0.6, y: 1.4, w: 7.6, h: 5.3, barDir: "col", chartColors: [H.accent3, H.dk2, H.accent5, H.accent5, H.accent1],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '0"%"', valAxisMinVal: 0, valAxisMaxVal: 100,
  valAxisMajorUnit: 25, valAxisLabelFormatCode: '0"%"', valGridLine: { color: "E5E7EB", size: 0.75 }, catGridLine: { style: "none" },
  showLegend: false, barGapWidthPct: 50, objectName: id("chart"),
});
card(s, 8.6, 1.6, 4.1, 4.9);
T(s, [
  { text: "A coin flip scores 50%.", options: { bold: true, breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "The 82% came while NVDA rose in most weeks and the desk mostly said BUY.", options: { breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "The 40% came on a falling AAPL.", options: { breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "Same system, very different numbers.", options: { bold: true } },
], { x: 8.9, y: 1.85, w: 3.5, h: 4.4, fontSize: 17, color: C.text1, valign: "top" });
s.addNotes("Ranker: 53% of about 5,000 picks beat or trailed the average as called. Agents on one stock: about 50%, no better than chance (docs/FINAL_RESULTS.md). Kronos-base on NVDA: 46.7% over 92 weeks, against 54.3% for always-up. AAPL fresh run: 40% of 40 days, exactly what always-up scored.");

// 6 ── Why 82% is not skill
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Why the 82% is not skill", { placeholder: "title" });
table(s, [
  ["NVDA, 2024", "Our desk", "Just buy and hold"],
  ["Accuracy on its calls", "82% (14 of 17)", "-"],
  ["Best quarter (Jan-Mar), Sharpe", "4.53", "5.83"],
  ["Whole year, return", "+84%", "+204%"],
], { x: 0.6, y: 1.6, w: 8.2, colW: [3.6, 2.3, 2.3] });
card(s, 9.2, 1.6, 3.5, 3.0);
T(s, "In a boom, saying BUY looks brilliant. Holding the stock did better.", { x: 9.45, y: 1.8, w: 3.0, h: 2.6, fontSize: 18, bold: true, color: C.text2, valign: "middle" });
T(s, "Many published AI-trading results come from one short, rising window with no costs. Scored that way, our desk looks just as good. Scored properly, it does not beat holding the stock.",
  { x: 0.6, y: 4.9, w: 12, h: 1.2, fontSize: 17, color: C.text1 });
s.addNotes("Same 2024 decisions on GPT-4o. The best quarter happens to be Jan-Mar 2024, the window used by the TradingAgents paper. Holding NVDA beat the desk on every measure.");

// 7 ── Fresh replication
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("A fresh test on a well-known paper's setup", { placeholder: "title" });
T(s, "TradingAgents (2024) reported a Sharpe of 8.21 on AAPL, Jan-Mar 2024. We ran our full desk on the same stock, the same days and the same measures.",
  { x: 0.6, y: 1.35, w: 12, h: 0.8, fontSize: 17, color: C.text1 });
table(s, [
  ["AAPL, Jan-Mar 2024", "Our desk (fresh run)", "Buy and hold", "TradingAgents reported"],
  ["Return", "-9.04%", "-8.93%", "+26.62%"],
  ["Sharpe ratio", "-2.41", "-1.83", "8.21"],
  ["Next-day direction", "40% (always-up: 40%)", "-", "not reported"],
], { x: 0.6, y: 2.4, w: 12.1, colW: [3.0, 3.2, 2.5, 3.4] });
T(s, "64 decisions, every trading day, no failed calls. The headline number did not reproduce.",
  { x: 0.6, y: 4.9, w: 12, h: 0.5, fontSize: 19, bold: true, color: C.accent1 });
T(s, "Our desk, not their code. One stock, one quarter: preliminary.", { x: 0.6, y: 5.5, w: 12, h: 0.4, fontSize: 14, italic: true, color: C.accent5 });
s.addNotes("Run in December 2026 on Gemini 3.5 Flash-Lite. The model may even have seen 2024 data, which should help it, and it still tracked the stock down. Reports: reports/edge_hunt/ta_replication.md.");

// 8 ── What did hold up
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("What did hold up: ranking stocks against each other", { placeholder: "title" });
[["+1.31%", "a month, top 10% minus bottom 10%, after costs"], ["184", "stocks it had never seen, 2016-2026"], ["53%", "of picks right; positive in every era"]]
  .forEach(([big, small], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 1.6, 3.9, 2.6);
    T(s, big, { x: x + 0.3, y: 1.8, w: 3.3, h: 1.1, fontSize: 48, bold: true, color: C.text2, fontFace: "Cambria" });
    T(s, small, { x: x + 0.3, y: 2.95, w: 3.3, h: 1.0, fontSize: 16, color: C.text1 });
  });
T(s, "It does not say whether the market goes up or down. It says which stocks will do better than the others. Small edge, real, and checked on new data (95% range +0.55% to +2.10% a month).",
  { x: 0.6, y: 4.6, w: 12, h: 1.2, fontSize: 18, color: C.text1 });
s.addNotes("This is a machine-learning ranker, not the agents. It passed every check we set, including a replication on 184 mid-cap stocks it was never trained on (p = 0.003).");

// 9 ── The pivot
pres.addSection({ title: "New direction" });
s = pres.addSlide({ masterName: "DARK", sectionTitle: "New direction" });
s.addText("So we changed what Argos is", { placeholder: "title" });
T(s, [
  { text: "From: ", options: { color: H.accent4 } }, { text: "AI agents that decide the trade", options: { bold: true, breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "To: ", options: { color: H.accent4 } }, { text: "AI agents that do the research, and a trader who decides", options: { bold: true } },
], { x: 0.8, y: 2.3, w: 11.7, h: 1.8, fontSize: 28, color: C.background1, fontFace: "Cambria" });
T(s, "The agents are good at gathering evidence, arguing both sides and spotting risks. They are not reliable at calling direction. The new design uses the first and leaves the second to the trader.",
  { x: 0.8, y: 4.6, w: 11.7, h: 1.4, fontSize: 19, color: C.accent4 });
s.addNotes("This is not giving up on AI. It is putting it where the measurements say it helps.");

// 10 ── The new flow
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "New direction" });
s.addText("Argos today: a research helper", { placeholder: "title" });
const flow = [
  ["Watchlist", "Your stocks, tracked. Earnings, filings, news and price events flagged."],
  ["Chart & numbers", "Price chart, RSI, Bollinger bands and key technical values."],
  ["Kronos forecast", "A range of possible paths, not a single call."],
  ["Long horizon only", "Fundamentals and news analysis."],
  ["Bull & Bear", "Both sides argued, side by side."],
  ["Risk manager", "Flags risks, suggests % of portfolio and how long to hold."],
];
flow.forEach(([head, body], i) => {
  const x = 0.6 + (i % 3) * 4.1, y = 1.5 + Math.floor(i / 3) * 2.45;
  card(s, x, y, 3.9, 2.2);
  badge(s, x + 0.25, y + 0.25, String(i + 1), i === 5 ? C.accent1 : C.text2);
  T(s, head, { x: x + 0.9, y: y + 0.25, w: 2.85, h: 0.5, fontSize: 19, bold: true, color: C.text2, valign: "middle" });
  T(s, body, { x: x + 0.3, y: y + 0.9, w: 3.4, h: 1.2, fontSize: 15, color: C.text1, valign: "top" });
});
T(s, "Then the trader decides. The trader is the judge.", { x: 0.6, y: 6.45, w: 12, h: 0.45, fontSize: 19, bold: true, color: C.accent1 });
s.addNotes("The judge and the portfolio manager are gone. The risk manager is now an AI that reads everything above and writes down the risks, a suggested position size and a horizon. The trader makes the call.");

// 11 ── Limitations
pres.addSection({ title: "Close" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Close" });
s.addText("Limitations", { placeholder: "title" });
[
  "It cannot reliably predict direction: about 50% for one stock, next week.",
  "Results swing by stock and period, from 40% to 82%.",
  "Kronos leaned bearish on NVDA in 92% of weeks while NVDA mostly rose.",
  "Some tests are small (one stock, one quarter) and are marked preliminary.",
  "Newer AI models may remember 2024 prices, which flatters any 2024 test.",
  "Free price data has errors; extreme returns were capped at ±50%.",
].forEach((t, i) => {
  badge(s, 0.6, 1.55 + i * 0.85, String(i + 1), i < 2 ? C.accent1 : C.text2);
  T(s, t, { x: 1.35, y: 1.55 + i * 0.85, w: 11.3, h: 0.5, fontSize: 18, color: C.text1, valign: "middle" });
});
s.addNotes("The first limitation is the headline finding: the system does not predict direction. That is why it now supports the trader instead of replacing them.");

// 12 ── Close
s = pres.addSlide({ masterName: "DARK", sectionTitle: "Close" });
s.addText("Thank you", { placeholder: "title" });
T(s, [
  { text: "AI agents did not beat the market at calling direction.", options: { breakLine: true } },
  { text: "They do help a trader research faster, see both sides, and size risk.", options: { breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "Every number here comes from saved, checkable logs.", options: { bold: true } },
], { x: 0.8, y: 2.3, w: 11.7, h: 2.6, fontSize: 24, color: C.background1, fontFace: "Cambria" });
T(s, "Questions", { x: 0.8, y: 6.0, w: 11.5, h: 0.5, fontSize: 20, color: C.accent4 });
s.addNotes("Close on the evidence: every figure can be traced to a journal and a report in the repository.");

pres.writeFile({ fileName: OUT }).then(() => applyTheme(OUT, THEME)).then(() => console.log("wrote", OUT));
