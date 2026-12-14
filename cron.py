from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
PUBLIC_DIR = PROJECT_DIR / "public"
VENV_PYTHON = PROJECT_DIR / ".venv" / "Scripts" / "python.exe"
NOTEBOOK = PROJECT_DIR / "forecast.ipynb"
KERNEL_NAME = "electricity-forecast"


def main() -> int:
    if not VENV_PYTHON.exists():
        print("Project virtual environment is missing. Run run.bat once to create it.", file=sys.stderr)
        return 1
    if not NOTEBOOK.exists():
        print(f"Notebook not found: {NOTEBOOK}", file=sys.stderr)
        return 1

    current = Path(sys.executable).resolve()
    expected = VENV_PYTHON.resolve()
    if os.path.normcase(str(current)) != os.path.normcase(str(expected)):
        return subprocess.call([str(VENV_PYTHON), str(Path(__file__).resolve())], cwd=PROJECT_DIR)

    print("Refreshing result.json by executing the notebook...", flush=True)
    try:
        subprocess.run(
            [str(VENV_PYTHON), "-m", "nbconvert", "--to", "notebook", "--execute", "--inplace",
             f"--ExecutePreprocessor.kernel_name={KERNEL_NAME}", "--ExecutePreprocessor.timeout=3600",
             str(NOTEBOOK)],
            cwd=PROJECT_DIR, check=True,
        )
    except subprocess.CalledProcessError as error:
        print(f"Notebook execution failed with exit code {error.returncode}.", file=sys.stderr, flush=True)
        return error.returncode or 1

    result = PUBLIC_DIR / "resources" / "result.json"
    if not result.exists():
        print("Notebook finished but public/resources/result.json was not created.", file=sys.stderr)
        return 1
    print(f"Updated {result}. The HTTP server remains running; refresh the status page to read it.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
