"""Load settings relative to the repository, including the optional local .env."""
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
INDEX_DIR = ROOT / CFG["index_dir"]
