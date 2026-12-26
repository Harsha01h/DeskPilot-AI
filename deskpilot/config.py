import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')
DEMO_EMPLOYEE = 'E102'  # Fixed server-side identity, not real authentication.

def env(name: str, default: str) -> str:
    return os.getenv(name) or default
