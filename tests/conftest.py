"""Test-wide setup: never write to the real token-spend log and never
enforce the real daily budget from inside the test suite."""
import os

os.environ["ARGOS_SPEND_LOG_DISABLED"] = "1"
