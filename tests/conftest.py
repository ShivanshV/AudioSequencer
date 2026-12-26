import os
import subprocess
from pathlib import Path

import pytest


def _default_samples_dir() -> Path:
    """The main checkout's ``samples/`` (worktrees share it via the common git dir)."""
    here = Path(__file__).resolve().parent
    try:
        common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                cwd=here, capture_output=True, text=True, check=True).stdout.strip()
        return Path(common).parent / "samples"
    except (OSError, subprocess.CalledProcessError):
        return here.parent / "samples"


@pytest.fixture(scope="session")
def samples_dir() -> Path:
    """User sample files (gitignored, D-006). Override with AUDIOSEQ_SAMPLES; skips if absent."""
    path = Path(os.environ.get("AUDIOSEQ_SAMPLES") or _default_samples_dir())
    if not path.is_dir():
        pytest.skip(f"samples not found at {path} (set AUDIOSEQ_SAMPLES)")
    return path
