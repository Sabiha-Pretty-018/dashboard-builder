"""Check generated dashboard files and optionally verify Streamlit startup."""
from __future__ import annotations

import argparse
import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _tail(path: Path, limit: int = 35) -> str:
    if not path.exists():
        return ""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(lines[-limit:])



def _run_app_test(app_file: Path, timeout: int):
    """Execute a generated app with Streamlit AppTest using an absolute path."""
    from streamlit.testing.v1 import AppTest

    return AppTest.from_file(
        str(app_file.resolve()),
        default_timeout=max(5, timeout),
    ).run()


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify a generated Streamlit dashboard.")
    parser.add_argument("--app-dir", required=True, help="Generated dashboard folder")
    parser.add_argument("--timeout", type=int, default=25, help="Startup timeout in seconds")
    parser.add_argument("--static-only", action="store_true", help="Skip launching Streamlit")
    args = parser.parse_args()

    app_dir = Path(args.app_dir).expanduser().resolve()
    app_file = app_dir / "dashboard_app.py"
    core_file = app_dir / "dashboard_core.py"
    config_file = app_dir / "dashboard_config.json"
    log_file = app_dir / "verify_startup.log"

    try:
        for required in (app_file, core_file, config_file):
            if not required.is_file():
                raise FileNotFoundError(f"Required generated file is missing: {required.name}")
        compile(app_file.read_text(encoding="utf-8"), str(app_file), "exec")
        compile(core_file.read_text(encoding="utf-8"), str(core_file), "exec")
        config = json.loads(config_file.read_text(encoding="utf-8"))
        data_rel = Path(config.get("data_file", ""))
        if data_rel.is_absolute():
            raise ValueError("The generated data path must be relative.")
        data_file = (app_dir / data_rel).resolve()
        if app_dir not in data_file.parents or not data_file.is_file():
            raise FileNotFoundError("The configured dataset is missing or resolves outside the app folder.")
        manifest_file = app_dir / "generation_manifest.json"
        if manifest_file.is_file():
            import hashlib
            manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
            digest = hashlib.sha256(data_file.read_bytes()).hexdigest()
            if digest != manifest.get("copy_sha256"):
                raise ValueError("The copied dataset checksum does not match the generation manifest.")
            print("PASS: copied dataset checksum matches the generation manifest.")
        print("PASS: generated files and JSON configuration are valid.")
        print("PASS: dataset path is relative and the copied dataset exists.")

        if args.static_only:
            print("STATIC VERIFICATION PASSED. Streamlit startup was not run.")
            return 0

        try:
            import streamlit  # noqa: F401
        except ImportError:
            print("Streamlit is not installed in this Python environment.", file=sys.stderr)
            print("Install project dependencies, then run this verification again.", file=sys.stderr)
            return 2

        # AppTest executes the dashboard script and surfaces Python exceptions before
        # the temporary server check, rather than relying on the health endpoint alone.
        try:
            # AppTest resolves relative paths from its caller's module directory.
            # _run_app_test therefore passes the generated script's absolute path.
            app_test = _run_app_test(app_file, args.timeout)
            if len(app_test.exception) > 0:
                messages = [getattr(item, "message", str(item)) for item in app_test.exception]
                raise RuntimeError("Dashboard script raised an exception: " + " | ".join(messages))
            print("PASS: dashboard script executed without Streamlit runtime exceptions.")
        except ImportError:
            print("WARNING: Streamlit AppTest is unavailable; continuing with the server startup check.")

        port = _free_port()
        env = dict(__import__("os").environ)
        env["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
        command = [
            sys.executable, "-m", "streamlit", "run", str(app_file),
            "--server.address=127.0.0.1", f"--server.port={port}",
            "--server.headless=true", "--browser.gatherUsageStats=false",
        ]
        with log_file.open("w", encoding="utf-8") as log_handle:
            process = subprocess.Popen(
                command,
                cwd=app_dir,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                env=env,
            )
            try:
                deadline = time.time() + max(5, args.timeout)
                healthy = False
                while time.time() < deadline:
                    if process.poll() is not None:
                        break
                    try:
                        with urllib.request.urlopen(
                            f"http://127.0.0.1:{port}/_stcore/health", timeout=1.5
                        ) as response:
                            if response.status == 200:
                                healthy = True
                                break
                    except (urllib.error.URLError, TimeoutError, ConnectionError):
                        time.sleep(0.5)
                if not healthy:
                    raise RuntimeError("Streamlit did not become healthy before the timeout. See verify_startup.log.")
                print(f"PASS: Streamlit started successfully on local port {port}.")
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
        print("STARTUP VERIFICATION PASSED. The temporary local server was stopped.")
        return 0
    except Exception as exc:
        print(f"VERIFICATION FAILED: {exc}", file=sys.stderr)
        details = _tail(log_file)
        if details:
            print("\nRecent startup log:\n" + details, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
