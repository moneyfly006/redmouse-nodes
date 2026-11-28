from pathlib import Path
import os

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
NODES_DIR = REPO_ROOT / "nodes"
ARTIFACTS_DIR = REPO_ROOT / "artifacts"
# Scratch data goes to the cache dir only; CI runners start clean every run.
CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache")) / "redmouse-nodes"
NODES_DIR.mkdir(exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)
