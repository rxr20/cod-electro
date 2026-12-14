from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from http import HTTPStatus
from urllib.parse import urlparse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
VENV_DIR = PROJECT_DIR / ".venv"
REQUIREMENTS = PROJECT_DIR / "requirements.txt"
PUBLIC_DIR = PROJECT_DIR / "public"
STATUS_PAGE = PROJECT_DIR / "status.html"
ROOT_INDEX_PAGE = PROJECT_DIR / "index.html"
INDEX_PAGE = PUBLIC_DIR / "index.html"
PORT = 8099  # 80999 is invalid: TCP ports range from 0 to 65535.
KERNEL_NAME = "electricity-forecast"


def python_version(executable: Path) -> tuple[int, int] | None:
    try:
        result = subprocess.run(
            [str(executable), "-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
            capture_output=True, text=True, timeout=10, check=True,
        )
        major, minor = result.stdout.strip().split(".")[:2]
        return int(major), int(minor)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def find_base_python() -> Path:
    candidates: list[Path] = []
    user_profile = Path.home()
    known_python = user_profile / "PycharmProjects" / "UdemyLearnPython" / ".venv" / "Scripts" / "python.exe"
    candidates.append(known_python)

    if os.name == "nt":
        try:
            found = subprocess.run(["where.exe", "python"], capture_output=True, text=True, timeout=10)
            candidates.extend(Path(line.strip()) for line in found.stdout.splitlines() if line.strip())
        except (OSError, subprocess.SubprocessError):
            pass
        launcher = shutil.which("py")
        if launcher:
            try:
                found = subprocess.run([launcher, "-0p"], capture_output=True, text=True, timeout=10)
                for line in found.stdout.splitlines():
                    match = re.search(r"([A-Za-z]:\\.*?python\.exe)\s*$", line, re.IGNORECASE)
                    if match:
                        candidates.append(Path(match.group(1)))
            except (OSError, subprocess.SubprocessError):
                pass

    candidates.append(Path(sys.executable))
    unique: dict[str, Path] = {}
    for candidate in candidates:
        if candidate.is_file():
            unique[str(candidate.resolve()).lower()] = candidate.resolve()

    preference = {(3, 12): 0, (3, 13): 1, (3, 11): 2, (3, 10): 3, (3, 14): 4}
    supported = []
    for candidate in unique.values():
        version = python_version(candidate)
        if version in preference:
            supported.append((preference[version], candidate))
    if not supported:
        raise RuntimeError("Python 3.10–3.14 was not found. Install Python and run this again.")
    return min(supported, key=lambda item: item[0])[1]


def venv_python() -> Path:
    return VENV_DIR / "Scripts" / "python.exe" if os.name == "nt" else VENV_DIR / "bin" / "python"


def prepare_environment() -> Path:
    executable = venv_python()
    if not executable.exists():
        base_python = find_base_python()
        print(f"Creating project virtual environment with {base_python} ...", flush=True)
        subprocess.run([str(base_python), "-m", "venv", str(VENV_DIR)], check=True)

    check_code = (
        "import importlib.util,json; "
        "modules=['ipykernel','nbconvert','numpy','pandas','matplotlib','sklearn','xgboost','lightgbm']; "
        "print(json.dumps([m for m in modules if importlib.util.find_spec(m) is None]))"
    )
    result = subprocess.run([str(executable), "-c", check_code], capture_output=True, text=True, check=True)
    missing = json.loads(result.stdout.strip())
    if missing:
        print(f"Installing missing dependencies: {', '.join(missing)}", flush=True)
        subprocess.run(
            [str(executable), "-m", "pip", "install", "-r", str(REQUIREMENTS)],
            cwd=PROJECT_DIR, check=True,
        )

    launcher = PROJECT_DIR / "kernel_launcher.py"
    launcher.write_text(
        "import asyncio\n"
        "import sys\n"
        "if sys.platform == 'win32':\n"
        "    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())\n"
        "from ipykernel.kernelapp import IPKernelApp\n"
        "IPKernelApp.launch_instance()\n",
        encoding="utf-8",
    )
    kernel_dir = VENV_DIR / "share" / "jupyter" / "kernels" / KERNEL_NAME
    kernel_dir.mkdir(parents=True, exist_ok=True)
    kernel_spec = {
        "argv": [str(executable), str(launcher), "-f", "{connection_file}", "--ip=127.0.0.1"],
        "display_name": "Python (Electricity Forecast)",
        "language": "python",
        "metadata": {"debugger": True},
    }
    (kernel_dir / "kernel.json").write_text(json.dumps(kernel_spec, indent=2) + "\n", encoding="utf-8")
    return executable


def prepare_page() -> None:
    PUBLIC_DIR.mkdir(exist_ok=True)
    if not INDEX_PAGE.exists():
        source_page = STATUS_PAGE if STATUS_PAGE.exists() else ROOT_INDEX_PAGE
        if source_page.exists():
            source_page.rename(INDEX_PAGE)
            print(f"Moved {source_page.name} to public/index.html.", flush=True)
    if not INDEX_PAGE.exists():
        raise FileNotFoundError("public/index.html was not found.")
    config_path = PUBLIC_DIR / "resources" / "config.json"
    if not config_path.exists():
        raise FileNotFoundError("resources/config.json was not found.")
    json.loads(config_path.read_text(encoding="utf-8"))



class ProjectHandler(SimpleHTTPRequestHandler):
    def send_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlparse(self.path).path.rstrip("/") or "/"
        if path in {"/status", "/api/v1/status"}:
            return self.send_json({"time": datetime.now().astimezone().isoformat(timespec="seconds"), "status": "operational"})
        if path in {"/api", "/api/v1"}:
            return self.send_json({"endpoints": ["/api/v1/status", "/api/v1/latest"]})
        if path not in {"/latest", "/api/latest", "/api/status", "/api/forecast", "/api/code", "/api/v1/latest", "/api/v1/forecast", "/api/v1/code"}:
            return super().do_GET()

        try:
            resources = PUBLIC_DIR / "resources"
            result = json.loads((resources / "result.json").read_text(encoding="utf-8"))
            config = json.loads((resources / "config.json").read_text(encoding="utf-8"))
            consumption = float(result["estimatedConsumption"])
            prediction_hour = datetime.fromisoformat(result["predictionHour"])
            end_time = prediction_hour + timedelta(hours=1)
            steps = config["consumptionSteps"]
            green, yellow, orange = (float(steps[key]) for key in ("green", "yellow", "orange"))
            if not green < yellow < orange:
                raise ValueError("Consumption thresholds must be strictly increasing.")
            code_type = "green" if consumption < green else "yellow" if consumption < yellow else "orange" if consumption < orange else "red"
            status_info = config["statusCodes"][code_type]
            weekdays_ro = ("Luni", "Marți", "Miercuri", "Joi", "Vineri", "Sâmbătă", "Duminică")
            latest = {
                **result,
                "day": weekdays_ro[prediction_hour.weekday()],
                "startTime": prediction_hour.isoformat(),
                "endTime": end_time.isoformat(),
                "codeType": code_type,
                "status": status_info["code"],
                "subtitle": status_info["subtitle"],
                "recommendation": status_info["recommendation"],
                "unit": "MW",
            }
            if path in {"/api/code", "/api/v1/code"}:
                return self.send_json({key: latest[key] for key in ("codeType", "status", "subtitle", "recommendation")})
            if path in {"/api/forecast", "/api/v1/forecast"}:
                return self.send_json({key: latest[key] for key in ("predictionHour", "estimatedConsumption", "unit", "day", "startTime", "endTime")})
            if path == "/api/status":
                return self.send_json({"time": datetime.now().astimezone().isoformat(timespec="seconds"), "status": "operational", **{key: latest[key] for key in ("codeType", "status", "startTime", "endTime")}})
            return self.send_json(latest)
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            return self.send_json({"error": str(error)}, HTTPStatus.SERVICE_UNAVAILABLE)


def serve() -> None:
    handler = lambda *args, **kwargs: ProjectHandler(*args, directory=str(PUBLIC_DIR), **kwargs)
    server = ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    url = f"http://127.0.0.1:{PORT}/"
    print(f"Serving the status page at {url}", flush=True)
    print("This server stays running while cron.py refreshes the prediction.", flush=True)
    print("Press Ctrl+C in this window to stop the server.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping the local server.", flush=True)
    finally:
        server.server_close()


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "serve"
    if command == "prepare":
        prepare_environment()
        prepare_page()
        print("Environment and status page are ready.", flush=True)
    elif command == "serve":
        if not INDEX_PAGE.exists():
            raise FileNotFoundError("Run server.py prepare first so public/index.html is available.")
        serve()
    else:
        raise RuntimeError("Usage: server.py [prepare|serve]")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError, json.JSONDecodeError) as error:
        print(f"ERROR: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1)
