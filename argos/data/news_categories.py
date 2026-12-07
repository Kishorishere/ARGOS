"""Rule-based news taxonomy — 0 tokens, deterministic, auditable.

Why: Finnhub tags every item `category="company"` and ~74 % arrive via the
"Yahoo" aggregator, so neither field separates a material event from filler.
reports/explain_coverage showed that *some* company-naming headline exists on
~100 % of sessions, quiet or not. The research question is therefore not
"was there news?" but "was there news of a kind that moves prices?".

Each headline gets exactly one category, by first match in this order:

  commentary         listicles / opinion / "should you buy" / comparisons /
                     previews of events that have not happened / round-ups —
                     checked FIRST so "3 stocks to buy after earnings" is
                     not counted as an earnings event
  earnings           results, EPS / revenue beat or miss, earnings call
  guidance           outlook / forecast raised, cut, reaffirmed
  analyst            upgrade, downgrade, price target, initiation, rating
  corporate_action   M&A, buyback, dividend change, split, offering, stake sale
  management         CEO / CFO / chair appointed, resigns, steps down, fired
  product_business   launch, contract, order, partnership, deliveries
  ownership_flows    insider / fund / 13F buys and sells (holdings disclosed
                     with a lag — usually not price-moving news)
  legal_regulatory   lawsuit, SEC / DOJ / FTC / EU probe, antitrust, fine,
                     recall, export curbs, FDA
  reaction           reports OF a price move with no named cause
                     ("shares fall 6%", "why X stock is down today")
  macro              Fed, rates, inflation, jobs, tariffs, the broad market
  other              none of the above

Tiers (what the research measurement uses):
  event       earnings, guidance, analyst, corporate_action,
              legal_regulatory, management, product_business
  reaction    reaction
  noise       commentary, ownership_flows, other
  macro       macro

The rules are a hypothesis, not ground truth: their agreement with human
labels is measured by scripts/news_label_agreement.py (Cohen's kappa).
"""
from __future__ import annotations

import re
from typing import Iterable

RULES_VERSION = 1

EVENT = ("earnings", "guidance", "analyst", "corporate_action", "legal_regulatory",
         "management", "product_business")
TIER = {**{c: "event" for c in EVENT}, "reaction": "reaction", "macro": "macro",
        "commentary": "noise", "ownership_flows": "noise", "other": "noise"}
CATEGORIES = ("commentary",) + EVENT + ("ownership_flows", "reaction", "macro", "other")


def _rx(*parts: str) -> re.Pattern:
    return re.compile("|".join(parts), re.IGNORECASE)


# Headline-only patterns (the summary of a listicle often mentions earnings).
_COMMENTARY = _rx(
    r"^\s*\d+\s+(top|best|great|cheap|high|dividend|growth|ai|tech|unstoppable|magnificent|"
    r"no-brainer|stocks?|reasons?|things|ways|charts?|surprising|must|incredible|monster|"
    r"millionaire|smart|undervalued|beaten|ultra|blue|safe|passive|warren|wall)",
    r"\bstocks? to (buy|own|hold|watch|sell|avoid|consider)\b",
    r"\bshould you (buy|sell|own|invest)\b", r"\bis it (time|too late|a good time)\b",
    r"\bbetter (buy|stock|investment)\b", r"\b(buy|sell|hold)\?\s*$", r"\bis .{1,40} a (buy|sell|good)\b",
    r"\bvs\.?\s", r"\bversus\b", r"\bmillionaire", r"\bforever\b", r"\bbuy and hold\b",
    r"\bprediction\b", r"\bcould (soar|double|triple|make|turn|be the)\b", r"\bbillion(aire)?s? (are|is) (buying|selling)\b",
    r"\bmotley fool\b", r"\bpassive income\b", r"\bretire(ment)?\b", r"\bno-brainer\b",
    r"\bmy (top|favorite|playbook)\b", r"\bi('m| am) (buying|selling)\b", r"\bwhat (to|you need to|you should) (know|expect|watch)\b",
    r"\bhere'?s (how|what|my)\b", r"\b(top|best) (stocks?|picks?)\b",
    r"\bwatchlist\b", r"\bportfolio\b", r"\bwhich .{1,30} (stock|is) (better|the better)\b",
    r"\bworth buying\b", r"\bstill a buy\b", r"\bundervalued\b", r"\bovervalued\b", r"\bunderestimat", r"\bbuy (it|them) (before|now)\b",
    r"^\s*forget\b", r"^\s*meet the\b", r"\bunstoppable\b", r"\branks? among\b", r"\bhow much you would have\b",
    r"\bbull case\b", r"\bbear case\b", r"\((rating )?(upgrade|downgrade)\)",
    # previews: commentary about an event that has not happened yet
    r"\bahead of\b", r"\bpreview\b", r"\bthings to watch\b", r"\bbefore (it|they) reports?\b", r"\bloom(s)?\b",
    r"\bto (report|release|announce)\b", r"\bset to report\b", r"\bearnings (on deck|this week|next week)\b",
    # multi-stock round-ups: the company is one name in a list
    r"\bstocks (moving|with|that|on the move|to)\b", r"\bmost active\b", r"\bwhale (alerts?|activity)\b", r"\bsocial buzz\b",
    r"\bin today'?s session\b", r"\bmovers\b", r"\bunusual options\b",
)
_EARNINGS = _rx(
    r"\bearnings\b", r"\bq[1-4]\b", r"\b(first|second|third|fourth)[- ]quarter\b", r"\bquarterly (results|profit|revenue|sales)\b",
    r"\b(fiscal|fy)\s?20\d\d\b.*\bresults\b", r"\beps\b", r"\b(beats?|miss(es)?|tops?|exceeds?) (estimates|expectations|forecasts|views|consensus)\b",
    r"\b(profit|revenue|sales) (rises?|falls?|jumps?|drops?|beats?|miss(es)?|surges?|slumps?|grows?|declines?)\b",
    r"\bresults\b", r"\bconference call\b", r"\btranscript\b",
)
_GUIDANCE = _rx(
    r"\bguidance\b", r"\boutlook\b", r"\b(raises?|lifts?|cuts?|lowers?|reaffirms?|reiterates?|boosts?|trims?|slashes?|hikes?) "
    r"(its |full[- ]year |annual |fy |20\d\d )*(forecast|outlook|guidance|target|view|estimates?)\b",
    r"\bforecasts? (above|below|weak|strong|upbeat|downbeat|disappointing)\b", r"\bwarns?\b", r"\bprofit warning\b",
)
_ANALYST = _rx(
    r"\bupgrade[sd]?\b", r"\bdowngrade[sd]?\b", r"\bprice target\b", r"\bpt\b", r"\binitiates?\b.*\bcoverage\b",
    r"\b(initiated|reiterated|maintained) (at|with)\b", r"\b(overweight|underweight|outperform|underperform|equal[- ]weight)\b",
    r"\banalysts? (say|says|see|sees|expect|warn|raise|cut|bullish|bearish|lowers?|raises?)\b",
    r"\b(buy|sell|neutral|hold) rating\b", r"\bstock rating\b",
    r"\b(maintains|reiterates|keeps|reaffirms|assumes|resumes)\b.{0,20}\b(buy|sell|hold|neutral|overweight|underweight|outperform)\b",
)
_CORPORATE = _rx(
    r"\bacquir(e|es|ed|ing|ition)\b", r"\bmerg(e|er|es|ing)\b", r"\btakeover\b", r"\bbuy ?out\b", r"\bto buy\b.*\bfor \$",
    r"\bbuyback\b", r"\brepurchase\b", r"\bdividend (hike|increase|cut|raise|boost)\b", r"\b(raises?|hikes?|cuts?|boosts?|increases?) (its |quarterly )?dividend\b",
    r"\bstock split\b", r"\bspin[- ]?off\b", r"\bdivest", r"\b(share|stock|debt|bond|convertible) (sale|offering)\b",
    r"\bipo\b", r"\braises? \$\d", r"\bconvertible\b", r"\bsells? (its |a )?stake\b", r"\bdeal to (buy|sell|acquire)\b",
)
_OWNERSHIP = _rx(
    r"\binsider\b", r"\b13f\b", r"\b(buys?|bought|sells?|sold|adds?|added|trims?|trimmed|boosts?|lifts?|raises?|cuts?|reduces?) "
    r"(its )?(stake|holdings?|position|shares)\b", r"\b(stake|position) in\b", r"\bfunds? (bought|sold|buys|sells)\b",
    r"\b(acquires|acquired) (new )?(shares|stake|position)\b", r"\bshares (bought|sold) by\b", r"\binstitutional\b",
    r"\bhedge funds?\b", r"\bberkshire\b.*\b(buy|sell|stake)", r"\bbillionaire\b", r"\bsec filing\b",
    r"\b(takes|opens) (a )?(new )?position\b", r"\betfs? (bought|sold)\b",
)
_LEGAL = _rx(
    r"\blawsuit\b", r"\bsues?\b", r"\bsued\b", r"\bclass action\b", r"\bsettle(s|d|ment)?\b", r"\bprobe\b", r"\binvestigat",
    r"\bantitrust\b", r"\bsec\b", r"\bdoj\b", r"\bftc\b", r"\bjustice department\b", r"\bregulator", r"\bfined\b", r"\bfines? of\b",
    r"\bpenalt", r"\brecall", r"\bfda\b", r"\bexport (curbs?|controls?|restrictions?|ban)\b", r"\bcurbs\b", r"\bsanction", r"\bban(s|ned)?\b",
    r"\bcourt\b", r"\bjudge\b", r"\bverdict\b", r"\bsubpoena\b", r"\bnhtsa\b", r"\beuropean commission\b", r"\bcfius\b",
)
_MANAGEMENT = _rx(
    r"\b(ceo|cfo|coo|cto|chairman|chairwoman|chair|president|chief executive|chief financial)\b.*\b(resign|step(s|ping)? down|depart|"
    r"retire|appoint|named?|hire[sd]?|replace|ousted|fired|leav(e|es|ing)|exit|succe(ed|ssion))",
    r"\b(resigns?|steps? down|appoints?|names?) .{0,40}\b(ceo|cfo|chief|chair|president|director)\b",
    r"\bboard (shake[- ]?up|of directors)\b", r"\bleadership (change|shake)",
)
_PRODUCT = _rx(
    r"\blaunch(es|ed)?\b", r"\bunveil", r"\bintroduc(es|ed)\b", r"\brollout\b", r"\bcontract\b", r"\bwins? .{0,30}\b(deal|order|contract)\b",
    r"\border(s)? (for|from)\b", r"\bpartner(s|ship|ing)? with\b", r"\bpartnership\b", r"\bdeliver(y|ies)\b", r"\bproduction\b",
    r"\bagreement\b", r"\bsupply deal\b", r"\bexpan(ds|sion)\b", r"\bnew (chip|model|product|plant|factory|data ?cent(er|re))\b",
    r"\bsign(s|ed)\b.*\bdeal\b", r"\bannounces?\b", r"\bapprov(es|ed|al)\b",
)
_REACTION = _rx(
    r"\b(shares?|stocks?)\b.{0,40}\b(fall|falls|fell|drop|drops|dropped|slide|slides|slid|sink|sinks|sank|plunge|plunges|plunged|"
    r"tumble|tumbles|tumbled|jump|jumps|jumped|rise|rises|rose|soar|soars|soared|surge|surges|surged|rally|rallies|rallied|climb|climbs|"
    r"climbed|gain|gains|gained|slump|slumps|slumped|sell[- ]?off|rebound|rebounds|rebounded|sliding|falling|rising|soaring|sinking|"
    r"plunging|tumbling|jumping|surging|down|up)\b",
    r"\bwhy .{1,40} (stock|shares)\b", r"\b(is|are) (up|down|falling|rising|soaring|sinking|plunging|jumping|surging|moving|trading (higher|lower))\b",
    r"\bwhat'?s going on with\b", r"\bover(sold|bought)\b",
    r"\btoday\b", r"\d+(\.\d+)?%", r"\ball[- ]time high\b", r"\brecord (high|low|close)\b", r"\bhits? (a )?(record|new high|new low)\b",
    r"\b\d{1,2}[- ](year|month|week)[- ]low\b", r"\b52[- ]week\b",
    r"\bhigher\b|\blower\b", r"\bpremarket\b|\bpre-market\b|\bafter[- ]hours\b", r"\bmarket cap\b",
)
_MACRO = _rx(
    r"\bfed\b", r"\bfederal reserve\b", r"\bpowell\b", r"\brate (cut|hike)s?\b", r"\binterest rates?\b", r"\binflation\b", r"\bcpi\b",
    r"\bjobs report\b", r"\bpayrolls\b", r"\btariffs?\b", r"\btrade war\b", r"\brecession\b", r"\btreasur(y|ies)\b",
    r"\bs&p 500\b", r"\bdow jones\b", r"\bnasdaq (composite|100)\b", r"\bwall street\b", r"\bstock market\b", r"\bgdp\b",
    r"\bgovernment shutdown\b", r"\b(equity|stock) (indexes|indices|futures)\b", r"\bfutures\b", r"\boil prices?\b",
    r"\bgeopolitic", r"\bbond yields?\b",
)

_ORDER: list[tuple[str, re.Pattern]] = [
    ("commentary", _COMMENTARY),
    ("earnings", _EARNINGS),
    ("guidance", _GUIDANCE),
    ("analyst", _ANALYST),
    ("corporate_action", _CORPORATE),
    ("ownership_flows", _OWNERSHIP),
    ("legal_regulatory", _LEGAL),
    ("management", _MANAGEMENT),
    ("product_business", _PRODUCT),
    ("reaction", _REACTION),
    ("macro", _MACRO),
]


def categorize(item: dict) -> dict:
    """→ {"category", "tier", "matched"}: first rule that fires on the headline.
    `matched` is the literal text that triggered it (auditability)."""
    head = (item.get("headline") or "").strip()
    for cat, rx in _ORDER:
        m = rx.search(head)
        if m:
            return {"category": cat, "tier": TIER[cat], "matched": m.group(0)[:60]}
    return {"category": "other", "tier": "noise", "matched": None}


def annotate(items: Iterable[dict]) -> list[dict]:
    """Copy of items with `news_category`, `news_tier`, `news_matched` added."""
    out = []
    for it in items:
        c = categorize(it)
        out.append({**it, "news_category": c["category"], "news_tier": c["tier"], "news_matched": c["matched"]})
    return out


__all__ = ["categorize", "annotate", "CATEGORIES", "EVENT", "TIER", "RULES_VERSION"]
