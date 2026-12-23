// Final report as a Word document in IEEE conference layout (US Letter, two columns, Times, black only).
// Needs the npm package "docx" (set NODE_PATH if it is installed elsewhere).
// Build: python docs/paper/build_report_figures.py && node docs/paper/build_report.js
const fs = require("fs"), path = require("path");
const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun, Footer, PageNumber, AlignmentType, HeadingLevel,
  WidthType, BorderStyle, LevelFormat, VerticalAlign, SectionType } = require("docx");

const FONT = "Times New Roman", COL = 5040, FULL = 10440; // 3.5 in columns, 0.25 in gap, 0.625 in side margins
const sections = [];
let out;
const section = (columns) => { out = []; sections.push({ columns, children: out }); };

// Citations are {key}; numbers follow the order of first use, as IEEE asks.
const REFS = {
  ta: 'Y. Xiao, E. Sun, D. Luo, and W. Wang, "TradingAgents: Multi-agents LLM financial trading framework," *arXiv:2412.20138*, 2024.',
  finmem: 'Y. Yu *et al.*, "FinMem: A performance-enhanced LLM trading agent with layered memory and character design," *arXiv:2311.13743*, 2023.',
  finagent: 'W. Zhang *et al.*, "A multimodal foundation agent for financial trading: Tool-augmented, diversified, and generalist," *arXiv:2402.18485*, 2024.',
  fincon: 'Y. Yu *et al.*, "FinCon: A synthesized LLM multi-agent system with conceptual verbal reinforcement for enhanced financial decision making," *arXiv:2407.06567*, 2024.',
  finsaber: 'W. W. Li, H. Kim, M. Cucuringu, and T. Ma, "Can LLM-based financial investing strategies outperform the market in long run?" *arXiv:2505.07078*, 2025.',
  mirage: 'X. Li, Y. Zeng, X. Xing, J. Xu, and X. Xu, "Profit Mirage: Revisiting information leakage in LLM-based financial agents," *arXiv:2510.07920*, 2025.',
  stockbench: 'Y. Chen *et al.*, "StockBench: Can LLM agents trade stocks profitably in real-world markets?" *arXiv:2510.02209*, 2025.',
  memory: 'A. Lopez-Lira, Y. Tang, and M. Zhu, "The memorization problem: Can we trust LLMs\' economic forecasts?" *arXiv:2504.14765*, 2025.',
  kronos: 'Y. Shi *et al.*, "Kronos: A foundation model for the language of financial markets," *arXiv:2508.02739*, 2025.',
  debate: 'Y. Du, S. Li, A. Torralba, J. B. Tenenbaum, and I. Mordatch, "Improving factuality and reasoning in language models through multiagent debate," *arXiv:2305.14325*, 2023.',
  lgbm: 'G. Ke *et al.*, "LightGBM: A highly efficient gradient boosting decision tree," in *Proc. NeurIPS*, 2017.',
  gkx: 'S. Gu, B. Kelly, and D. Xiu, "Empirical asset pricing via machine learning," *Rev. Financial Studies*, vol. 33, no. 5, pp. 2223-2273, 2020.',
  lazy: 'L. Cohen, C. Malloy, and Q. Nguyen, "Lazy prices," *J. Finance*, vol. 75, no. 3, pp. 1371-1415, 2020.',
  fama: 'E. F. Fama, "Efficient capital markets: A review of theory and empirical work," *J. Finance*, vol. 25, no. 2, pp. 383-417, 1970.',
  lo: 'A. W. Lo, "The adaptive markets hypothesis: Market efficiency from an evolutionary perspective," *J. Portfolio Management*, vol. 30, no. 5, pp. 15-29, 2004.',
  judge: 'L. Zheng *et al.*, "Judging LLM-as-a-judge with MT-Bench and Chatbot Arena," *arXiv:2306.05685*, 2023.',
};
const cited = [];
const tidy = (t) => t
  .replace(/\{(\w+)\}/g, (_, k) => { if (!REFS[k]) throw new Error("unknown reference " + k); if (!cited.includes(k)) cited.push(k); return `[${cited.indexOf(k) + 1}]`; })
  .replace(/(^|[\s[(])-(?=\d)/g, "$1\u2212").replace(/(\d)-(?=\d)/g, "$1\u2013")
  .replace(/(^|[\s([*])"/g, "$1\u201C").replace(/"/g, "\u201D").replace(/'/g, "\u2019");
const runs = (t, o = {}) => tidy(t).split(/(\*[^*]+\*)/).filter(Boolean).map((s) =>
  s.startsWith("*") ? new TextRun({ text: s.slice(1, -1), ...o, italics: !o.italics }) : new TextRun({ text: s, ...o }));

const P = (t, o = {}) => out.push(new Paragraph({ children: runs(t), alignment: AlignmentType.BOTH, indent: { firstLine: 202 }, spacing: { after: 0, line: 240 }, ...o }));
const ROMAN = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"];
let n1 = 0, n2 = 0, nt = 0, nf = 0;
const H1 = (t, numbered = true) => { n2 = 0; out.push(new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: (numbered ? `${ROMAN[++n1]}. ` : "") + t, smallCaps: true })] })); };
const H2 = (t) => out.push(new Paragraph({ heading: HeadingLevel.HEADING_2, children: runs(`${String.fromCharCode(65 + n2++)}. ${t}`, { italics: true }) }));
const LI = (items, ref) => items.forEach((t) => out.push(new Paragraph({ children: runs(t), alignment: AlignmentType.BOTH, numbering: { reference: ref, level: 0 }, spacing: { after: 20 } })));

const TBL = (caption, widths, rows, width = COL) => {
  const c = (children, before, after) => out.push(new Paragraph({ children, alignment: AlignmentType.CENTER, keepNext: true, spacing: { before, after } }));
  c([new TextRun({ text: `TABLE ${ROMAN[++nt]}`, size: 16 })], 160, 0);
  c(runs(caption, { size: 16, smallCaps: true }), 0, 60);
  const sum = widths.reduce((a, b) => a + b, 0), cw = widths.map((w) => Math.round((w / sum) * width));
  cw[cw.length - 1] += width - cw.reduce((a, b) => a + b, 0);
  const line = { style: BorderStyle.SINGLE, size: 6, color: "000000" }, none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  out.push(new Table({ width: { size: width, type: WidthType.DXA }, columnWidths: cw, alignment: AlignmentType.CENTER, rows: rows.map((r, i) => new TableRow({ tableHeader: i === 0, cantSplit: true,
    children: r.map((t, j) => new TableCell({ width: { size: cw[j], type: WidthType.DXA }, verticalAlign: VerticalAlign.CENTER, margins: { top: 25, bottom: 25, left: 50, right: 50 },
      borders: { top: i === 0 ? line : none, left: none, right: none, bottom: i === 0 || i === rows.length - 1 ? line : none },
      children: [new Paragraph({ children: runs(t, { size: 16, bold: i === 0 }), keepNext: i < rows.length - 1 })] })) })) }));
  out.push(new Paragraph({ children: [new TextRun({ text: "", size: 12 })], spacing: { after: 60 } }));
};
const FIG = (file, w, caption, alt) => {
  const data = fs.readFileSync(path.join(__dirname, "figures", file));
  const pw = data.readUInt32BE(16), ph = data.readUInt32BE(20);
  out.push(new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120 },
    children: [new ImageRun({ type: "png", data, transformation: { width: w, height: Math.round((w * ph) / pw) }, altText: { name: file, title: file, description: alt } })] }));
  out.push(new Paragraph({ children: runs(`Fig. ${++nf}. ${caption}`, { size: 16 }), alignment: AlignmentType.BOTH, spacing: { before: 40, after: 160 } }));
};

// ---------------------------------------------------------------- title
section(1);
out.push(new Paragraph({ heading: HeadingLevel.TITLE, text: "Can a Team of AI Agents Call the Market? Building and Testing Argos, a Multi-Agent Trading Research Desk" }));
[["Kishor Timilsena", {}], ["Fuse-AI Fellowship", { italics: true }], ["kishor.timilsena@fuse.ai", {}]].forEach(([t, o], i) =>
  out.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: i === 2 ? 240 : 0 }, children: [new TextRun({ text: t, size: i ? 20 : 22, ...o })] })));

// ---------------------------------------------------------------- abstract
section(2);
const lead = (label, t) => out.push(new Paragraph({ alignment: AlignmentType.BOTH, indent: { firstLine: 202 }, spacing: { after: 100 },
  children: [new TextRun({ text: `${label}\u2014`, bold: true, italics: true, size: 18 }), ...runs(t, { bold: true, size: 18 })] }));
lead("Abstract", 'Several recent papers hand the jobs of a trading firm to language-model agents and report returns far above the market. I built a system of this kind, called Argos, and tested whether it can call the direction of a stock. Argos has three analysts, a time-series forecaster, a bull and a bear who debate, a blind judge, a risk manager and a portfolio manager. A separate signal model makes the same BUY, SELL or HOLD decision at scale. I scored 251,720 decisions by the signal model and 316 by the agents against simple baselines such as holding the stock. The agents were right on 82% of their NVIDIA calls in 2024, but all 17 calls were BUY and holding the stock earned more. Over the 316 decisions they were right on 75.0% of 36 trades, while always saying "up" was right on 72.2%. Under the test conditions of the TradingAgents paper, my system did not reproduce the reported Apple result. The signal model reached an AUC of 0.52 on direction and 0.79 on the size of a move. Of ten ideas for an edge, only a monthly ranking of stocks against each other passed. I found no evidence that the system can call direction, and I now use it as a research assistant.');
lead("Index Terms", "multi-agent systems, large language models, stock prediction, backtesting, reproducibility");

// ---------------------------------------------------------------- I
H1("Introduction");
P("This project started with reading. I was going through papers on finance and papers on AI agents, and found a group that joined the two. A trading firm is a set of people with different jobs: some read accounts, some read news, some argue about a trade, and someone watches the risk. These papers give each job to an AI agent and let the agents decide together.");
P("I liked the idea and wanted to build a better version of it. The results also made me curious. TradingAgents {ta} reports a Sharpe ratio of 8.21 on Apple over three months, while holding the US market from 2019 to 2026 gave about 0.9. I wanted to know whether a system like that would hold up if I built one and tested it for longer.");
P("I worked on three questions:");
LI(["Can a team of AI agents call where a stock goes next?", "Do the reported returns survive trading costs, fair baselines and larger samples?", "If direction is out of reach, can anything else about a stock be predicted?"], "q");
P("The rest of the report covers the system, the tests and the results. Most of the tests failed, and I report those too.");

// ---------------------------------------------------------------- II
H1("Related Work");
H2("Trading Systems Built From Language Models");
P("FinMem {finmem} and FinAgent {finagent} each use one main agent with memory and tools. FinCon {fincon} and TradingAgents {ta} use several agents with separate roles. Table I shows one headline result from each. The test windows run from three to eight months and cover a few large stocks. None of the four papers states a trading-cost rate, and TradingAgents gives no significance test. Its authors say themselves that the Sharpe ratio is higher than they expected.");
TBL("Reported Results, One Stock per Paper", [2.05, 0.85, 1.75, 1.05, 1.05, 0.95], [
  ["System", "Stock", "Window", "Return", "Hold", "Sharpe"],
  ["FinMem {finmem}", "TSLA", "10/22 to 4/23", "+61.8%", "-18.6%", "2.68"],
  ["FinAgent {finagent}", "TSLA", "6/23 to 1/24", "+92.3%*\u2020*", "+37.4%*\u2020*", "2.01"],
  ["FinCon {fincon}", "TSLA", "10/22 to 6/23", "+82.9%", "+6.4%", "1.97"],
  ["TradingAgents {ta}", "AAPL", "1/24 to 3/24", "+26.6%", "-5.2%", "8.21"]]);
out.push(new Paragraph({ children: runs("\u2020 Annualized. Hold is the return from buying and holding the stock.", { size: 16 }), spacing: { after: 140 } }));
H2("Later Tests of These Systems");
P("Four later studies are more cautious. FINSABER {finsaber} re-ran FinMem and FinAgent with costs on 91 past members of the S&P 500. Holding the stocks gave a Sharpe ratio of 0.32, FinAgent 0.09 and FinMem -0.25. Profit Mirage {mirage} compared results from before a model's training cutoff with results from after it, and the Sharpe ratio of TradingAgents fell by 56%. StockBench {stockbench} ran 14 models on 20 stocks from March to June 2025. The best one returned 2.5%, and a passive portfolio returned 0.4%.");
P("Lopez-Lira, Tang and Zhu {memory} looked at memory. GPT-4o named the next-day direction of the S&P 500 correctly 81% of the time before its training cutoff and 46% after it. A model tested on dates it was trained on may simply remember what happened.");
H2("Prediction in Finance Research");
P("In an efficient market, public information is already in the price {fama}. Lo {lo} argues that efficiency varies over time, and that opportunities fade as people compete for them. Gu, Kelly and Xiu {gkx} show that machine learning can find small monthly signals across thousands of stocks. Their gains come from comparing stocks with each other, which is a different task from calling the direction of one stock. My own results split along the same line.");

// ---------------------------------------------------------------- III
H1("The Argos System");
P("Fig. 1 shows the desk. Evidence comes in on the left, passes through the agents, and leaves as a decision on the right.");
section(1);
FIG("fig1_pipeline.png", 660, "The Argos desk. Every step is written to the journal.", "Pipeline from evidence through analysts, Kronos forecast, gate, bull and bear debate, judge, risk manager and portfolio manager, with a journal underneath");
section(2);
H2("The Agents");
P("Three analysts work in parallel. One reads price indicators, one reads company filings and one reads news. Each returns a signal, a confidence between 0 and 1, and its reasons. A gate then decides whether the day is worth a debate. On a quiet day the desk holds.");
P("If there is a debate, a bull and a bear argue from the same evidence, an approach taken from work on multi-agent debate {debate}. A judge picks the stronger case without being told which side wrote it. The risk manager checks a set of rules, for example whether an earnings date falls inside the holding period, and can veto the trade. The portfolio manager makes the final BUY, SELL or HOLD decision and sets the size. I count HOLD as a real answer, since staying out is often the right thing for a desk to do. Later versions run the price-indicator analyst and the risk manager as fixed rules to save tokens.");
H2("The Time-Series Model");
P("Kronos {kronos} is a foundation model trained on price candles from 45 exchanges. It gives the desk a range of possible price paths. I ran it on free Google Colab GPUs, so I could not use it as often as I wanted.");
H2("The Signal Model");
P("Running the agents on every stock and every week would have cost too much. I built a signal model that makes the same kind of decision without a language model. It uses LightGBM {lgbm} on 55 signals covering price, volume, volatility, market state, earnings and analyst changes. For each stock and week it estimates the chance of a rise, a fall and a large move, then picks whichever of BUY, SELL and HOLD is most likely to be scored correct. Each test year is predicted by a model that has seen only earlier years.");
H2("The Ranking Model");
P("A second LightGBM model compares stocks with each other. Once a month it orders them by how well it expects them to do against the rest, buys the top 10% and sells short the bottom 10%.");
H2("The Journal");
P("Argos saves every agent decision with its prompts, answers, confidence values, votes, final action and code version. When a result looked too good, I could open the decisions behind it and see what had happened.");

// ---------------------------------------------------------------- IV
H1("Method");
H2("Amount of Testing");
P("I tested at two levels and keep them apart in this report. The signal model gives a large sample. The agents give a small one, because each decision takes several model calls. The two horizons of the signal model use the same stock-weeks, so they overlap.");
TBL("What Was Tested", [1.75, 0.95, 3.2], [
  ["Part", "Count", "Detail"],
  ["Signal model decisions", "251,720", "244 US stocks, 2016 to 2026: 126,226 one-week and 125,494 one-month"],
  ["Debates judged", "720", "Saved judge verdicts, including re-runs of the same dates"],
  ["Agent decisions, full journal", "461", "212 from 2024, 104 from 2026, 39 for a repaired version, 89 for the TradingAgents test, 17 with the gate"],
  ["Kronos forecasts scored", "1,548", "987 more belong to an unfinished test"]]);
H2("Rules");
P("For the edge tests I wrote down the hypothesis, the dates and the pass rule before each run. The re-scoring in Section V-A and the study of agent behaviour in Section V-F came after the decisions were made, so they are descriptive. Returns in the edge tests are after costs of 0.10% per trade, or 0.20% for a long and short pair. I compare results with holding the stock, always saying \"up\", or always holding back. Square brackets show 95% intervals: Wilson intervals for hit rates and block bootstrap intervals for returns.");
H2("Measures");
P("Accuracy is the share of BUY and SELL calls that matched the direction of the price. The Sharpe ratio is return per unit of risk. AUC measures how well a model separates two outcomes, where 0.5 is guessing and 1.0 is perfect. I also use a trading score. It counts HOLD as right when the price stays within 5% in a week, and a trade as right when the price moves at least 2% its way.");

// ---------------------------------------------------------------- V
H1("Results");
H2("NVIDIA in 2024");
P("My first result looked like the ones in the papers. Running on GPT-4o and GPT-4o-mini, the desk made 17 calls on NVIDIA in 2024 and got 14 right, or 82%. From January to March it got 6 of 7, with a return of 45.5% and a Sharpe ratio of 4.53. These are small, preliminary samples.");
P("Holding the stock did better. All 17 calls were BUY, in a year when the price tripled. Putting the full amount into each call turned $100 into $184, and simply holding turned it into $304 (Fig. 2). Holding also had the higher Sharpe ratio in the desk's best quarter, at 5.83.");
FIG("fig2_nvda.png", 325, "Value of $100 in NVIDIA in 2024, before costs, with the full amount invested on every BUY.", "Line chart: holding ends at 304 dollars and the desk at 184 dollars");
P("Even $184 is generous to the desk. Its own positions were tiny, about 0.4% of the account on average and never above 1.3%. Simulated at those sizes, the account grew by 2.0% over the year.");
P("I then re-scored 316 weekly decisions on eight stocks (Table III). The desk held back on 89% of them and traded 36 times. The interval around its accuracy is wide and includes the score of always saying \"up\", so I cannot tell the two apart. In the 104 decisions from 2026 it traded only twice.");
TBL("The Agent Desk Over 316 Decisions", [2.0, 2.1, 1.9], [
  ["", "Agent desk", "Baseline"],
  ["Accuracy, 36 trades", "75.0% [58.9, 86.2]", "72.2%, always \"up\""],
  ["Weekly return after costs", "+0.18% [-0.01, +0.38]", "+0.54%, always long"]]);
H2("The TradingAgents Test on My System");
P("Next I took the test conditions from the TradingAgents paper, which are Apple on every trading day from January to March 2024, scored with their measures. I ran my own system under them. I used Gemini 3.5 Flash-Lite because I was limited to free access.");
TBL("Apple, January to March 2024", [1.9, 1.5, 1.3, 1.5], [
  ["", "TradingAgents, reported", "My system", "Hold (my run)"],
  ["Return", "+26.62%", "-9.04%", "-8.93%"],
  ["Sharpe ratio", "8.21", "-2.41", "-1.83"],
  ["Largest fall", "0.91%", "10.75%", "not computed"],
  ["Next-day accuracy, 40 days held", "not reported", "40.0%", "40.0%, always \"up\""]]);
P("I did not get their result. My agents bought ten times, never sold, and followed the stock down. The test has limits. It used my system and a different model, and I did not run the authors' code. I had planned three stocks, but only Apple finished. Google stopped part-way with no trades, and Amazon has no completed decisions. The paper gives -5.2% for holding Apple where I measured -8.9%, so our entry and exit days differ. What I can say is that a similar design did not reproduce the return. That does not show the paper is wrong.");
H2("Repairing the Desk");
P("On 2026 data the desk almost never traded, and I went looking for the cause. The portfolio manager could not sell short. The risk rules blocked trades because of distant earnings dates, and small positions were rounded to zero. I fixed these faults, then changed how the agents used their inputs, and tested each change on new data against a rule written in advance (Table V).");
TBL("Four Pre-Registered Tests, One-Week Trading Score", [2.3, 1.8, 0.75, 1.5], [
  ["Change tested", "New 2026 data", "Score", "Compared with"],
  ["Repaired decision rules", "SMCI, 26 weeks", "27%", "27%, original"],
  ["Repaired rules with short selling", "CRWD, 26 weeks", "19%", "50%, always BUY"],
  ["Rebuilt use of inputs", "CRWD, AMZN, 39 decisions", "49%", "59%, always HOLD"],
  ["Trade only on strong Kronos forecasts", "7 stocks, 182 decisions", "70%", "76%, always HOLD"]]);
P("All four failed. An earlier version had scored 56% on two falling stocks, but always selling scored 54% on the same weeks. The repaired desk traded more often and was no better at direction.");
H2("Direction and Size Over 126,226 Stock-Weeks");
P("I trust this result most, because the sample is large and the model had seen none of it. The signal model could tell a big move from a small one, with an AUC of 0.79. On direction it scored 0.52, which is close to guessing (Fig. 3).");
FIG("fig3_auc.png", 315, "One-week AUC of the signal model on 126,226 unseen stock-weeks. The axis starts at 0.5, the score of a guess.", "Bar chart: 0.52 for direction, 0.79 for size of move");
P("Its direction calls were right 52.7% of the time, and always saying \"up\" was right 54.2% of the time. Keeping only its most confident tenth of calls raised accuracy to 58.8%, but \"up\" scored 59.0% on those same rows. The one-month figures were 53.6% and 57.6%.");
P("Scored on its BUY, SELL and HOLD decisions, the model reached 76.9% on the one-week trading score, and always holding back reached 76.6%. The gap of 0.3 points [-0.4, +1.1] could be chance. At one month the gain was 1.0 point [+0.1, +2.1]. That is small, and it probably comes from the model's skill at size.");
H2("Ten Ideas for an Edge");
P("I then looked for anything that could beat chance after costs. Table VI lists ten of the tests.");
TBL("Ten Tests for an Edge, After Costs", [2.35, 2.95, 0.8], [
  ["Idea", "Result", "Verdict"],
  ["Kronos on NVIDIA's weekly direction", "46.7% right over 92 weeks; always \"up\" 54.3%", "Failed"],
  ["Buying when the market is fearful", "+0.51 points a month [-0.82, +1.84]", "Failed"],
  ["Weekly reversal", "-0.19% a week [-0.54, +0.14]", "Failed"],
  ["Drift after earnings", "-0.60% a month [-1.44, +0.06]", "Failed"],
  ["Insider buying and selling", "Picks right fell from 52.7% to 51.8%", "Failed"],
  ["Wording changes in 11,676 filings", "-0.36% a month [-0.62, -0.11]", "Failed"],
  ["Trend following on nine funds", "+0.09% a month [-0.08, +0.26]", "Failed"],
  ["AI agent reviewing 396 picks", "Dropped picks did better than kept ones", "Failed"],
  ["Stacking four strategies", "Sharpe 0.80 to 1.15; gain +0.34 [-0.16, +0.84]", "Failed"],
  ["Ranking stocks monthly", "+1.31% a month [+0.55, +2.10]", "Passed"]]);
P("Stacking came closest among the failures. Combining four strategies raised the Sharpe ratio from 0.80 to 1.15, but over 119 months a gain of that size could still be luck. It missed the pass rule I had set, so I count it as failed.");
P("The ranking model passed. I trained it on one group of stocks and tested it on 184 mid-sized companies it had never seen. It earned 1.31% a month after costs over 142 months, and was positive in all three periods (Fig. 4). Only about 53% of its picks were right, so it needs many picks at once to work.");
FIG("fig4_ranker.png", 315, "Average monthly return of the ranking model on 184 unseen stocks, top 10% minus bottom 10%.", "Bar chart: +1.53, +1.07 and +1.35 percent a month in three periods");
P("This result needs some care. With a different rebalancing week the return drops to 1.00% a month. I listed the 184 companies from memory, so companies that failed are under-represented, and the costs leave out the fee for borrowing shares. The ranking model is also a statistical model with no AI agents in it.");
H2("How the Agents Behaved");
P("The journal let me study the agents as well as their trades. In 212 debates from 2024, neither the bull nor the bear ever changed position between rounds, so the second round added argument without changing anyone's mind.");
P("The judge picked the longer argument in 137 of 209 cases, or 66% [59, 72]. Language-model judges are known to favour length {judge}, but a longer argument may also hold more evidence, and a follow-up with 16 debates did not confirm that length was the cause. The judge was also overconfident. Its Brier score was 0.281, and a constant guess would have scored 0.244 (lower is better).");
P("The news analyst mostly described the past. In 30 directional calls from 2026, its mood matched the previous week's move 83% of the time and the next week's move 37% of the time. The agents were careful with figures, though. Of 7,832 numbers they quoted, only 3 were missing from the evidence they had been given.");

// ---------------------------------------------------------------- VI
H1("Discussion");
P("On the first question, I found no sign that a team of agents can call direction. The agents, Kronos and the signal model work in different ways, and none of them clearly beat saying \"up\" every time.");
P("On the second, my own good-looking return did not survive a fair comparison. The 82% was a real number, but the stock was rising and every call was BUY, so it said little about skill. A short window in a rising stock can make an ordinary system look excellent, especially when costs and a baseline are left out. The studies in Section II-B found much the same with other systems and other data.");
P("The third question has a better answer. The size of a move can be predicted fairly well, and stocks can be ranked against each other with a small advantage. A trader could use the first to manage risk and the second to choose between stocks.");
P("Why direction is so hard is a matter of interpretation, and this is mine. A price is the result of a great many people and machines acting at once, and every trade changes the conditions for the next one. Interest rates, politics, earnings and rumours all feed into it. By the time an agent reads the news, other people have read it too and the price has often moved, which fits what I saw from the news analyst. Edges also seem to fade once they are known. Changes in the wording of company filings used to predict returns {lazy}, and I found no such effect in 216 months of data. An agent reading the same public information as everyone else has no head start.");
P("I still think the system is useful. It gathers evidence quickly, argues both sides, quotes its sources accurately and leaves a record. So I changed its job. Argos now collects the evidence, shows the bull and bear cases, lists the risks and suggests a maximum position, and it leaves the decision to buy or sell to the trader.");

// ---------------------------------------------------------------- VII
H1("Limitations");
P("The agent sample is small. The agents traded 36 times in the 316 decisions I re-scored, which is enough to say I found no skill and not enough to say agents can never have any. The TradingAgents test covers one stock, on my own system.");
P("GPU time was limited. Some desk runs had no Kronos forecast, and a test of Kronos as a ranking tool stopped at 987 of 4,048 forecasts. Gemini 3.5 was trained after early 2024 and may remember the prices in the Apple test. That would have helped the agents, and they still lost money.");
P("The 2024 runs had a data leak. One risk vote read current market data from Nepal in place of the US data for that date. It voted to block a trade once in 212 decisions. I have fixed the code but have not re-run those decisions.");
P("The price data has problems of its own. The 244 stocks are companies that are large today, which flatters any strategy that only buys. Free data also contains errors, and one bankrupt company showed a false gain of over 29,000%. The ranking result holds when returns are capped at 50%.");
P("I tested US stocks at horizons of a day, a week and a month, so other markets and trading within the day remain open. I have also not yet checked the position sizes that Argos now suggests against outcomes.");

// ---------------------------------------------------------------- VIII
H1("Changes Since the Mid-Term Report");
P("Later work showed that several statements in my mid-term report were wrong. The full list is in the errata file named in the Appendix. The 2024 decisions came from GPT-4o and GPT-4o-mini, and the mid-term report named Gemini models. It also said that Argos had a higher Sharpe ratio than its baselines on three of four stocks. After I fixed an error in the baseline code, it had no advantage over them.");
P("I had also said that the gap in confidence between bull and bear came from the evidence. The two prompts were not identical and the bear always spoke second, so I cannot claim that. The accuracy gain I reported for the gate on KO came from a simulation with about 11 trades and is preliminary.");

// ---------------------------------------------------------------- IX
H1("Conclusion");
P("I built a team of AI agents that works like a trading desk and tested whether it can call the market. It is good at gathering evidence and arguing over it. I found no evidence that it can call direction. My best-looking result, 82% on NVIDIA, earned less than holding the stock, and in a much larger test of 126,226 stock-weeks the size of a move was predictable while its direction was close to a coin flip.");
P("After this work, when I read about a trading system with a very high return, I look for the length of the test, the trading costs and the return from holding the stock.");
P("The next step is to run the released TradingAgents code on the same days as my system. After that I want to test the agents on more stocks, using only dates after each model's training cutoff, and finish the Kronos ranking test. The move-size forecast could also set position sizes, which would then need checking against outcomes.");

// ---------------------------------------------------------------- references, appendix
H1("References", false);
const unused = Object.keys(REFS).filter((k) => !cited.includes(k));
if (unused.length) throw new Error("never cited: " + unused);
cited.slice().forEach((k) => out.push(new Paragraph({ children: runs(REFS[k], { size: 16 }), alignment: AlignmentType.LEFT, numbering: { reference: "ref", level: 0 }, spacing: { after: 30 } })));
section(1);
H1("Appendix", false);
TBL("Where Each Result Is Stored in the Project Repository", [2.2, 7.8], [
  ["Result", "File"],
  ["Test plans and pass rules", "docs/plan/edge_hunt.md; docs/plan/2026\u201112\u201108_decision_autopsy_plan.md"],
  ["Section V-A", "reports/edge_hunt/protocol_compare.md; reports/nasdaq_focus/summary.json"],
  ["Section V-B", "reports/edge_hunt/ta_replication.md"],
  ["Section V-C", "reports/autopsy/two_stock_pooled.md; reports/replay_decision/crwd_kbase/summary.md; reports/brain_v2/summary.md; reports/kronos_rule/summary.md"],
  ["Section V-D", "reports/signal_census/ml.md; data/cache/signal_panel/ml_oos.pkl"],
  ["Section V-E", "reports/edge_hunt/; reports/experiments/book_review.md"],
  ["Section V-F", "reports/debate/summary.md; reports/rejudge/pilot1.md; reports/autopsy/brain_forensics/"],
  ["Mid-term corrections", "docs/paper/ERRATA_midterm.md"],
  ["Agent decisions", "logs/decisions/"],
  ["Literature figures", "docs/research/direction_edge_sources.md"]], FULL);

// ---------------------------------------------------------------- document
const h = (size, before, after, extra = {}) => ({ run: { font: FONT, size, bold: false, italics: false, color: "000000" }, paragraph: { spacing: { before, after }, keepNext: true, ...extra } });
const num = (reference, text, hanging, size) => ({ reference, levels: [{ level: 0, format: LevelFormat.DECIMAL, text, alignment: AlignmentType.LEFT, style: { run: { size }, paragraph: { indent: { left: hanging, hanging } } } }] });
const doc = new Document({
  creator: "Kishor Timilsena", title: "Can a Team of AI Agents Call the Market?",
  hyphenation: { autoHyphenation: true },
  styles: { default: { document: { run: { font: FONT, size: 20, color: "000000" } },
    title: h(44, 0, 160, { alignment: AlignmentType.CENTER }), heading1: h(20, 180, 80, { alignment: AlignmentType.CENTER }), heading2: h(20, 120, 50) } },
  numbering: { config: [num("q", "%1)", 400, 20), num("ref", "[%1]", 380, 16)] },
  sections: sections.map((s, i) => ({ children: s.children,
    properties: { type: i ? SectionType.CONTINUOUS : undefined, column: { count: s.columns, space: 360 },
      page: { size: { width: 12240, height: 15840 }, margin: { top: 1080, bottom: 1300, left: 900, right: 900, footer: 600 } } },
    ...(i ? {} : { footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], size: 16 })] })] }) } }) })),
});
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(path.join(__dirname, "Argos_final_report.docx"), b); console.log("ok", nt, "tables", nf, "figures", cited.length, "references"); });
