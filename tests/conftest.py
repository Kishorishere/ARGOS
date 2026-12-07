"""Test-wide setup: never write to the real token-spend log, never enforce
the real daily budget, and never read the user's real positions file."""
import os
import tempfile

os.environ["ARGOS_SPEND_LOG_DISABLED"] = "1"
# load_portfolio() honours $PAPER_PORTFOLIO_PATH first; a non-existent path
# → empty portfolio, so graph tests are independent of data/positions.json.
os.environ["PAPER_PORTFOLIO_PATH"] = os.path.join(tempfile.gettempdir(), "argos_test_no_portfolio.json")
# Live-run agent memo writes to data/cache/agent_memo — keep tests stateless.
os.environ["AGENT_MEMO"] = "0"
# The brief's "why things moved" section fetches prices/news per ticker.
os.environ["BRIEF_MOVES"] = "0"
