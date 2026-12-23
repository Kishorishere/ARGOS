// Final defence deck. Every number is sourced from docs/plan/2026-12-08_decision_autopsy_plan.md
// (Parts H-K) and reports/{autopsy/brain_forensics,brain_v2,kronos_rule,replay_decision}.
// Build: node docs/defence/build_final_deck.js
const path = require("path");
const pptxgen = require("pptxgenjs");
const SKILL = process.env.PPTX_SKILL_DIR ||
  "C:/Users/Dell/.claude/skills/synced/fd898a04-577a-4ce0-b3e5-cb14d23a7f8f_97c50ace-0f48-4e38-ab41-9d034ca39dd8/pptx";
const { applyTheme } = require(path.join(SKILL, "scripts", "apply_theme.js"));

// Midterm deck palette (navy / ice / coral / amber), Cambria + Calibri.
const THEME = {
  name: "Argos Defence",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1C1C28", lt1: "FFFFFF", dk2: "1E2761", lt2: "F3F4F8",
    accent1: "F96167", accent2: "FBBF24", accent3: "22A35A", accent4: "A7BFE8",
    accent5: "6B7280", accent6: "E5484D", hlink: "1E2761", folHlink: "6B7280",
  },
};
const H = THEME.colors; // hex, for hex-only options (chart colors, grid lines)
const OUT = path.join(__dirname, "Argos_final_defence.pptx");
const FOOT = "Argos  ·  Final Defence  ·  Fuse-AI Fellowship";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Argos: final defence";
pres.author = "Kishor Timilsena";
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "DARK",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 0.7, w: 11.7, h: 1.2, fontSize: 40,
      bold: true, color: C.background1, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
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
  catAxisLabelFontSize: 13, valAxisLabelFontSize: 11, dataLabelFontSize: 13, titleFontSize: 14, titleColor: H.dk1,
};
const pctChart = (slide, labels, values, colors, o) => slide.addChart(pres.charts.BAR, [{ name: "share", labels, values }], {
  ...chartText, barDir: "col", chartColors: colors, showValue: true, dataLabelPosition: "outEnd",
  dataLabelFormatCode: '0"%"', valAxisMinVal: 0, valAxisMaxVal: 100, valAxisMajorUnit: 25, valAxisLabelFormatCode: '0"%"',
  valGridLine: { color: "E5E7EB", size: 0.75 }, catGridLine: { style: "none" }, showLegend: false, barGapWidthPct: 60,
  objectName: id("chart"), ...o,
});
const verdict = (slide, x, y, text, fill) => {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: 2.3, h: 0.45, rectRadius: 0.22, fill: { color: fill },
    line: { color: fill }, objectName: id("pill") });
  T(slide, text, { x, y, w: 2.3, h: 0.45, fontSize: 14, bold: true, color: C.background1, align: "center", valign: "middle" });
};

// 1 ── Title
pres.addSection({ title: "Opening" });
let s = pres.addSlide({ masterName: "DARK", sectionTitle: "Opening" });
s.addText("ARGOS", { placeholder: "title" });
T(s, "Can a multi-agent LLM trading desk call next week's move?", { x: 0.8, y: 2.2, w: 11.5, h: 0.8, fontSize: 28, color: C.accent4, fontFace: "Cambria" });
T(s, "Four pre-registered tests, and an honest answer", { x: 0.8, y: 3.0, w: 11.5, h: 0.6, fontSize: 20, color: C.background1, italic: true });
T(s, "Kishor Timilsena  ·  Final Defence  ·  December 2026", { x: 0.8, y: 6.3, w: 11.5, h: 0.4, fontSize: 14, color: C.accent4 });
s.addNotes("Opening. At the mid-term we showed the desk and its audit trail. Since then we asked the harder question: does it actually have skill? This talk is the answer, measured on data the system had never seen.");

// 2 ── Answer up front
s = pres.addSlide({ masterName: "DARK", sectionTitle: "Opening" });
s.addText("The answer, up front", { placeholder: "title" });
[["11", "stocks, June to November 2026"], ["286", "scored decisions, journalled end to end"], ["0 of 4", "pre-registered tests passed"]]
  .forEach(([big, small], i) => {
    const x = 0.8 + i * 4.0;
    T(s, big, { x, y: 2.1, w: 3.6, h: 1.2, fontSize: 60, bold: true, color: i === 2 ? C.accent1 : C.background1, fontFace: "Cambria" });
    T(s, small, { x, y: 3.35, w: 3.6, h: 0.7, fontSize: 16, color: C.accent4 });
  });
T(s, [
  { text: "On unseen data, no part of Argos showed measurable 1-week direction skill. ", options: { bold: true } },
  { text: "The best measured output was to abstain: HOLD beat every trading policy we tried." },
], { x: 0.8, y: 4.7, w: 11.7, h: 1.1, fontSize: 20, color: C.background1 });
s.addNotes("Lead with the answer. 11 stocks, 286 scored decisions, four tests written down before they ran, none passed. That is a research result, not a failure of the project: the instrument works, and it tells us the agents have no 1-week edge. Everything after this slide is how we know.");

// 3 ── What changed since mid-term
pres.addSection({ title: "Method" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
s.addText("Since the mid-term: from \"does it run\" to \"is it right\"", { placeholder: "title" });
[
  ["1", "No look-ahead", "Test dates (Jun-Nov 2026) fall after the LLM's knowledge cutoff, so the model cannot remember the answer."],
  ["2", "Every contribution journalled", "Each decision stores every agent's prompt, verdict and confidence, plus the Kronos forecast, risk votes and final action."],
  ["3", "Scored like a trading desk", "Five zones per horizon instead of up/down, compared with always-HOLD, always-BUY and always-SELL."],
  ["4", "Pre-registered tests", "Hypothesis, dates and success rule written down before any test decision ran. Negative results reported as-is."],
].forEach(([num, head, body], i) => {
  const x = 0.6 + (i % 2) * 6.15, y = 1.6 + Math.floor(i / 2) * 2.55;
  card(s, x, y, 5.95, 2.3);
  badge(s, x + 0.3, y + 0.3, num, i === 3 ? C.accent1 : C.text2);
  T(s, head, { x: x + 1.0, y: y + 0.3, w: 4.7, h: 0.5, fontSize: 20, bold: true, color: C.text2, valign: "middle" });
  T(s, body, { x: x + 1.0, y: y + 0.9, w: 4.7, h: 1.2, fontSize: 15, color: C.text1, valign: "top" });
});
s.addNotes("Four changes to the test bench. The key one for credibility is number 4: we wrote the success rule down before running, so we could not move the goalposts afterwards.");

// 4 ── Scoring
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
s.addText("Scored like a trader, not like a coin toss", { placeholder: "title" });
const zones = [
  ["DOWN", "≤ -5%", "SELL", C.accent6, 0], ["GRAY-", "-5% to -2%", "SELL or HOLD", C.accent6, 55],
  ["FLAT", "-2% to +2%", "HOLD", C.background2, 0], ["GRAY+", "+2% to +5%", "BUY or HOLD", C.accent3, 55],
  ["UP", "≥ +5%", "BUY", C.accent3, 0],
];
zones.forEach(([name, range, ok, fill, tr], i) => {
  const x = 0.6 + i * 2.44;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.7, w: 2.3, h: 1.3, rectRadius: 0.1, fill: { color: fill, transparency: tr },
    line: { color: name === "FLAT" ? H.accent5 : fill, width: 1 }, objectName: id("zone") });
  T(s, name, { x, y: 1.85, w: 2.3, h: 0.5, fontSize: 22, bold: true, color: name === "FLAT" ? C.text2 : (tr ? C.text1 : C.background1), align: "center" });
  T(s, range, { x, y: 2.4, w: 2.3, h: 0.4, fontSize: 15, color: name === "FLAT" ? C.text1 : (tr ? C.text1 : C.background1), align: "center" });
  T(s, "Correct:", { x, y: 3.2, w: 2.3, h: 0.35, fontSize: 13, color: C.accent5, align: "center" });
  T(s, ok, { x, y: 3.5, w: 2.3, h: 0.45, fontSize: 17, bold: true, color: C.text2, align: "center" });
});
T(s, "Move over the next 5 trading days (1-week bands shown)", { x: 0.6, y: 1.25, w: 12, h: 0.35, fontSize: 14, color: C.accent5 });
card(s, 0.6, 4.4, 12.1, 1.95);
T(s, [
  { text: "A trade the wrong way is a failure. HOLD through a big move is a missed move, also a failure.", options: { bullet: true, breakLine: true } },
  { text: "Other horizons: 1 day 0.8% / 2%, 1 month 4% / 10%, 1 year 8% / 15% (dynamic per trader profile).", options: { bullet: true, breakLine: true } },
  { text: "Every policy is compared, on the same dates, with always-HOLD, always-BUY and always-SELL, using a paired exact McNemar test.", options: { bullet: true } },
], { x: 0.9, y: 4.6, w: 11.5, h: 1.8, fontSize: 16, color: C.text1, paraSpaceAfter: 8, valign: "top" });
s.addNotes("This is how a desk thinks: small moves are noise, and holding is correct there. Gray zones are forgiving. The baselines matter most: on a calm stock, always-HOLD scores very high, so any system has to beat doing nothing.");

// 5 ── Finding 1
pres.addSection({ title: "Findings" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Findings" });
s.addText("Finding 1: the original desk almost never traded", { placeholder: "title" });
T(s, "64 / 65", { x: 0.6, y: 1.7, w: 4.2, h: 1.2, fontSize: 66, bold: true, color: C.accent1, fontFace: "Cambria" });
T(s, "decisions were HOLD (RKLB, SMCI, CRWD; Jun-Aug 2026)", { x: 0.6, y: 2.95, w: 4.2, h: 0.8, fontSize: 16, color: C.text1 });
T(s, "Re-running the same evidence gave the same answers: the HOLD comes from the design, not from chance.", { x: 0.6, y: 4.1, w: 4.2, h: 1.4, fontSize: 15, color: C.accent5, italic: true });
s.addChart(pres.charts.BAR, [{ name: "weeks", labels: ["PM chose HOLD", "Risk sized it to 0 shares", "Risk manager vetoed"], values: [16, 10, 8] }], {
  ...chartText, x: 5.3, y: 1.5, w: 7.4, h: 5.2, barDir: "bar", chartColors: [H.dk2], showValue: true, dataLabelPosition: "outEnd",
  showTitle: true, title: "Where 34 trade-worthy weeks were stopped (RKLB + SMCI, 1 week)",
  valGridLine: { color: "E5E7EB", size: 0.75 }, catGridLine: { style: "none" }, showLegend: false, valAxisHidden: true,
  barGapWidthPct: 50, objectName: id("chart"),
});
s.addNotes("The first autopsy result. Three gates in a row each blocked trades. The portfolio manager could not short, the risk manager vetoed on an earnings date 20 sessions away, and the sizing rule rounded small trades to zero.");

// 6 ── Test: decision layer
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Findings" });
s.addText("Fixing the decision layer: it traded, but only its lean", { placeholder: "title" });
T(s, "Exploratory: falling stocks (RKLB + SMCI, n = 52)", { x: 0.6, y: 1.5, w: 5.9, h: 0.4, fontSize: 16, bold: true, color: C.text2 });
pctChart(s, ["Original", "Fixed desk", "Always SELL"], [35, 56, 54], [H.accent5, H.dk2, H.accent4], { x: 0.6, y: 1.9, w: 5.9, h: 3.6 });
T(s, "Pre-registered: balanced stock (CRWD, n = 26)", { x: 6.8, y: 1.5, w: 5.9, h: 0.4, fontSize: 16, bold: true, color: C.text2 });
pctChart(s, ["Original", "Fixed desk", "Always BUY"], [19, 19, 50], [H.accent5, H.dk2, H.accent4], { x: 6.8, y: 1.9, w: 5.9, h: 3.6 });
verdict(s, 10.4, 5.6, "Test I: FAILED", C.accent1);
T(s, [
  { text: "The 56% was a bearish lean meeting a falling market: it caught 64% of down weeks and 8% of up weeks.", options: { bullet: true, breakLine: true } },
  { text: "On CRWD it shorted into rallies (+5%, +6%, +12.5% weeks). Test H (same idea on SMCI): 27% vs 27%, also failed.", options: { bullet: true } },
], { x: 0.6, y: 5.6, w: 9.5, h: 1.2, fontSize: 15, color: C.text1, paraSpaceAfter: 6, valign: "top" });
s.addNotes("Soft accuracy, 1 week. Left looked like a win until you see always-SELL at 54%. The pre-registered test on CRWD, a stock with as many up weeks as down weeks, exposed it: 19%, the same as the original, against 50% for always-BUY. The fixes add action, not direction.");

// 7 ── Finding 2: brain forensics
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Findings" });
s.addText("Finding 2: where the inputs lose the signal", { placeholder: "title" });
[
  ["83% vs 37%", "News follows the price", "Sentiment matched the PAST week 83% of the time and the NEXT week 37%. Headlines describe moves that already happened."],
  ["12%", "Fundamentals are stale", "A 10-Q/10-K landed inside the 1-week look-back on only 12% of decisions. Quarterly numbers are already in the price."],
  ["+0.04", "Debate confidence is noise", "Correlation of the bull-bear confidence gap with next week's move. The judge never sided with the bull (0 of 65)."],
  ["86%", "Kronos was flattened", "The forecast score capped at a 2% move, so 86% of forecasts hit the cap: a 2% and a 30% forecast counted the same."],
].forEach(([stat, head, body], i) => {
  const x = 0.6 + (i % 2) * 6.15, y = 1.5 + Math.floor(i / 2) * 2.7;
  card(s, x, y, 5.95, 2.45);
  T(s, stat, { x: x + 0.3, y: y + 0.2, w: 5.4, h: 0.75, fontSize: 32, bold: true, color: C.accent1, fontFace: "Cambria", valign: "middle" });
  T(s, head, { x: x + 0.3, y: y + 0.95, w: 5.4, h: 0.45, fontSize: 18, bold: true, color: C.text2, valign: "middle" });
  T(s, body, { x: x + 0.3, y: y + 1.45, w: 5.4, h: 0.9, fontSize: 14, color: C.text1, valign: "top" });
});
s.addNotes("Zero-token forensics on the 65 dev decisions: every input measured against what the price did next. Each card is a design defect with a fix, and Brain v2 fixed all four.");

// 8 ── Test J
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Findings" });
s.addText("Brain v2: behaviour changed, accuracy did not", { placeholder: "title" });
pctChart(s, ["Original desk", "Decision fixes", "Brain v2", "Always HOLD", "Always SELL", "Always BUY"], [59, 51, 49, 59, 38, 33],
  [H.accent5, H.accent4, H.dk2, H.accent3, H.accent6, H.accent6],
  { x: 0.6, y: 1.5, w: 7.6, h: 5.2, showTitle: true, title: "1-week soft accuracy, 39 unseen dates (CRWD 13, AMZN 26)" });
card(s, 8.6, 1.5, 4.1, 5.2);
T(s, [
  { text: "Brain v2: Kronos read against the stock's normal move, fundamentals only when a report is fresh, a priced-in check on news, and identical bull/bear prompts.", options: { breakLine: true } },
  { text: " ", options: { breakLine: true, fontSize: 8 } },
  { text: "Same Kronos forecast in every arm, so only the brain differs.", options: { bullet: true, breakLine: true } },
  { text: "Brain v2 vs decision fixes: +4 / -5, p = 1.0.", options: { bullet: true, breakLine: true } },
  { text: "Priced-in news abstained on 39 of 39 dates.", options: { bullet: true } },
], { x: 8.85, y: 1.7, w: 3.65, h: 4.2, fontSize: 15, color: C.text1, paraSpaceAfter: 6, valign: "top" });
verdict(s, 9.5, 6.05, "Test J: FAILED", C.accent1);
s.addNotes("Pre-registered Part J. Brain v2 traded 19 times and was wrong-way on 5. On AMZN, a calm stock, holding was right 77% of the time and every trading arm scored lower. Note also: the dev-set finding that the bear always wins did not replicate here, so part of the bearish lean was the falling market.");

// 9 ── Test K
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Findings" });
s.addText("The one promising signal shrank to chance on fresh stocks", { placeholder: "title" });
pctChart(s, ["Dev set (n=14)", "Test J (n=14)", "Test K (n=39)"], [57, 64, 56], [H.accent4, H.accent4, H.dk2],
  { x: 0.6, y: 1.5, w: 6.6, h: 5.2, showTitle: true, title: "Strong Kronos forecasts: direction right (50% = coin flip)" });
card(s, 7.6, 1.5, 5.1, 5.2);
T(s, "Test K: a pure rule, no LLM", { x: 7.9, y: 1.7, w: 4.6, h: 0.45, fontSize: 18, bold: true, color: C.text2 });
T(s, "Trade only when Kronos forecasts a move at least 0.75x the stock's normal weekly move. 7 untested stocks x 26 weeks.", { x: 7.9, y: 2.2, w: 4.6, h: 1.1, fontSize: 14, color: C.text1 });
T(s, "70%", { x: 7.9, y: 3.4, w: 2.2, h: 0.9, fontSize: 44, bold: true, color: C.text2, fontFace: "Cambria" });
T(s, "the rule", { x: 7.9, y: 4.3, w: 2.2, h: 0.4, fontSize: 14, color: C.accent5 });
T(s, "76%", { x: 10.2, y: 3.4, w: 2.2, h: 0.9, fontSize: 44, bold: true, color: C.accent3, fontFace: "Cambria" });
T(s, "always HOLD", { x: 10.2, y: 4.3, w: 2.2, h: 0.4, fontSize: 14, color: C.accent5 });
T(s, "Direction right 22 / 39 (p = 0.52). Worse than holding on 6 of 7 stocks.", { x: 7.9, y: 4.9, w: 4.6, h: 0.8, fontSize: 14, color: C.text1 });
verdict(s, 9.0, 5.9, "Test K: FAILED", C.accent1);
s.addNotes("Kronos's large forecasts looked like the one input with direction. We pre-registered it with nothing tuned, on 182 decisions across 7 fresh stocks. It was right 56% of the time, which is chance. Earlier 57-64% figures were on 14 decisions each: noise.");

// 10 ── Scoreboard
pres.addSection({ title: "Conclusions" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Conclusions" });
s.addText("Scoreboard: four pre-registered tests, all reported", { placeholder: "title" });
const hd = (t) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: C.text2 } } });
const rows = [
  [hd("Test"), hd("What changed"), hd("Unseen data"), hd("Result (1-week soft accuracy)"), hd("Verdict")],
  ["H", "Decision layer + zone rule", "SMCI, 26 dates", "27% vs 27% original", "Failed"],
  ["I", "Decision layer (shorts, horizon risk)", "CRWD, 26 dates", "19% vs 50% always-BUY", "Failed"],
  ["J", "Brain v2 (all four input fixes)", "CRWD + AMZN, 39", "49% vs 59% always-HOLD", "Failed"],
  ["K", "Kronos strong forecast, no LLM", "7 stocks, 182", "70% vs 76% always-HOLD", "Failed"],
].map((r, i) => i === 0 ? r : r.map((c, j) => ({ text: c, options: j === 4 ? { bold: true, color: C.accent1 } : {} })));
s.addTable(rows, { x: 0.6, y: 1.6, w: 12.1, colW: [0.9, 3.6, 2.3, 3.8, 1.5], fontSize: 16, color: C.text1,
  fontFace: "Calibri", border: { type: "solid", pt: 0.75, color: "E5E7EB" }, rowH: 0.6, valign: "middle", objectName: id("table") });
card(s, 0.6, 5.0, 12.1, 1.6);
T(s, "Each was written down before its data was run. Exploratory wins (56% on RKLB + SMCI, 64% for Kronos on 14 decisions) all failed to replicate on unseen data.",
  { x: 0.9, y: 5.15, w: 11.5, h: 1.3, fontSize: 17, color: C.text2, valign: "middle" });
s.addNotes("This slide is the core of the defence. Four honest tests. The pattern: every exploratory win shrank to chance when tested properly. That is exactly why pre-registration matters.");

// 11 ── What it means
s = pres.addSlide({ masterName: "DARK", sectionTitle: "Conclusions" });
s.addText("What this means", { placeholder: "title" });
[
  ["Abstention is the right output", "At 1 week on these stocks, HOLD beat every trading policy. Choosing not to trade is a correct answer, not a failure (selective prediction)."],
  ["More LLM layers added noise", "Each layer stacked on a weak signal traded more and scored lower. Brain v2 traded 19 times on 39 dates; holding did better."],
  ["Good runs were regime luck", "A bearish lean looks like skill in a falling market. Only a balanced, unseen stock can tell the two apart."],
].forEach(([head, body], i) => {
  const x = 0.8 + i * 4.0;
  T(s, head, { x, y: 2.1, w: 3.6, h: 1.0, fontSize: 22, bold: true, color: C.accent2, fontFace: "Cambria", valign: "top" });
  T(s, body, { x, y: 3.2, w: 3.6, h: 2.6, fontSize: 16, color: C.background1, valign: "top" });
});
T(s, "The instrument works: it shows, with receipts, where the edge is not.", { x: 0.8, y: 6.0, w: 11.7, h: 0.6, fontSize: 20, italic: true, color: C.accent4 });
s.addNotes("Three lessons. The first one is the paper's framing from the start: abstention as a valid output. We now have evidence for it, not just a slogan.");

// 12 ── Trust + limits
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Conclusions" });
s.addText("Why these results can be trusted, and where they stop", { placeholder: "title" });
card(s, 0.6, 1.5, 7.0, 3.9);
T(s, "What makes them trustworthy", { x: 0.9, y: 1.7, w: 6.4, h: 0.5, fontSize: 18, bold: true, color: C.text2 });
T(s, [
  "Pre-registered hypothesis, dates and success rule",
  "Dates after the LLM's knowledge cutoff",
  "Paired arms: the same Kronos forecast replayed in each",
  "Constant-action baselines + exact McNemar on every claim",
  "Every prompt, verdict and token journalled per decision",
  "Negative results and one erratum reported as-is",
].map((t, i, a) => ({ text: t, options: { bullet: true, breakLine: i < a.length - 1 } })),
  { x: 0.9, y: 2.3, w: 6.4, h: 4.2, fontSize: 16, color: C.text1, paraSpaceAfter: 8, valign: "top" });
card(s, 7.9, 1.5, 4.8, 3.9, C.background2);
T(s, "Limits", { x: 8.2, y: 1.7, w: 4.2, h: 0.5, fontSize: 18, bold: true, color: C.accent1 });
T(s, [
  "n = 13 to 182 per test: preliminary",
  "One window: June to November 2026",
  "1-week horizon only",
  "One LLM (gpt-6-luna) and one forecaster (Kronos-base)",
  "Large caps plus 4 volatile names",
].map((t, i, a) => ({ text: t, options: { bullet: true, breakLine: i < a.length - 1 } })),
  { x: 8.2, y: 2.3, w: 4.2, h: 4.2, fontSize: 16, color: C.text1, paraSpaceAfter: 8, valign: "top" });
T(s, [
  { text: "The claim is narrow: ", options: { bold: true } },
  { text: "no measurable 1-week skill in this window with these models. Not \"LLMs can never trade\"." },
], { x: 0.6, y: 5.75, w: 12.1, h: 0.8, fontSize: 18, color: C.text2, valign: "middle" });
s.addNotes("Pre-empt the obvious questions. The claim is narrow: no measurable 1-week skill in this window with these models. It is not 'LLMs can never trade'.");

// 13 ── Next
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Conclusions" });
s.addText("Next: where an edge could still exist", { placeholder: "title" });
[
  ["1", "Longer horizons", "1 month and 1 year, where fundamentals and fresh filings can matter (the 1-month fundamentals calls were 6 of 7 right, n too small)."],
  ["2", "LLMs as vetoes and explainers", "Use the agents for event risk and the reasons behind a trade, not for calling direction."],
  ["3", "Learned weights, done properly", "Walk-forward training on hundreds of decisions with a locked final test set. Signals without an LLM make that cheap."],
  ["4", "Event windows", "Earnings and filing days, where news is new and not yet priced in."],
].forEach(([num, head, body], i) => {
  const y = 1.5 + i * 1.3;
  badge(s, 0.6, y + 0.15, num, C.text2);
  T(s, head, { x: 1.35, y: y - 0.05, w: 3.7, h: 1.0, fontSize: 19, bold: true, color: C.text2, valign: "middle" });
  T(s, body, { x: 5.2, y: y - 0.05, w: 7.5, h: 1.0, fontSize: 15, color: C.text1, valign: "middle" });
});
s.addNotes("Each next step follows from a finding: fundamentals are stale at 1 week but not at 1 year; news is priced in except around events; LLM direction calls are noise, but their reasoning is auditable.");

// 14 ── Close
s = pres.addSlide({ masterName: "DARK", sectionTitle: "Conclusions" });
s.addText("Thank you. Questions?", { placeholder: "title" });
T(s, "Every number in this deck is reproducible from the repository:", { x: 0.8, y: 2.3, w: 11.7, h: 0.5, fontSize: 18, color: C.accent4 });
T(s, [
  "docs/plan/2026-12-08_decision_autopsy_plan.md  (Parts H-K)",
  "reports/autopsy/brain_forensics/   reports/brain_v2/   reports/kronos_rule/",
  "logs/decisions/  (every prompt, verdict and forecast, per decision)",
].map((t, i, a) => ({ text: t, options: { bullet: true, breakLine: i < a.length - 1 } })),
  { x: 0.8, y: 2.9, w: 11.7, h: 2.0, fontSize: 16, color: C.background1, fontFace: "Courier New", paraSpaceAfter: 8, valign: "top" });
s.addNotes("Close by pointing at the receipts. Any reviewer can rerun any decision.");

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
