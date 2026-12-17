"""Build the fork's Control archive and a portable copy with its verified CUDA engine."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import package_terminal
import smoke_terminal


def tool(name, *args):
    subprocess.run([sys.executable, Path(__file__).with_name(name), *args], check=True)


def add_launcher(root):
    if os.name == "nt":
        (root / "strata.cmd").write_text(r"""@echo off
setlocal DisableDelayedExpansion
set "STRATA_COMPONENTS_DIR=%~dp0components"
set "STRATA_UPDATE_FEED=%STRATA_COMPONENTS_DIR%"
"%~dp0bin\strata.cmd" %*
""", encoding="ascii")
    else:
        script = root / "strata"
        script.write_text("""#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
export STRATA_COMPONENTS_DIR="$root/components"
export STRATA_UPDATE_FEED="$STRATA_COMPONENTS_DIR"
exec "$root/bin/strata" "$@"
""", encoding="ascii")
        script.chmod(0o755)


def check_portable(root, python, sandbox):
    env, _ = smoke_terminal.clean_env(sandbox)
    # Hosted runners lack a GPU. Select CUDA explicitly for the metadata probe.
    env["STRATA_ENGINE_BACKEND"] = "cuda"
    components = str(root / "components")
    subprocess.run([
        root / python, "-s", "-c",
        "from strata_control.shape_engine import qwen4_kv_capabilities; "
        "pairs = qwen4_kv_capabilities()['pairs']; print(pairs); "
        "raise SystemExit(0 if len(set(pairs)) == 17 and '6/4' in pairs else 1)",
    ], cwd=root, env={**env, "STRATA_COMPONENTS_DIR": components}, check=True, timeout=120)

    launcher = root / ("strata.cmd" if os.name == "nt" else "strata")
    cmd = smoke_terminal.as_command([
        str(launcher), "launch", "--plan", "--family", "qwen4-35b-a3b",
        "--model", "GSQ-RCO-IQ2_S", "--context", "32k", "--k", "kvarn6", "--v", "kvarn4",
        "--kv-tail", "128", "--parallel", "1", "--mtp", "off", "--loop", "off",
        "--vision", "off", "--no-tui", "--output", "json",
    ])
    plan = json.loads(subprocess.check_output(cmd, cwd=sandbox, env=env, timeout=120))
    if not plan.get("ok") or plan["plan"]["settings"]["kv"] != "kvarn6/kvarn4":
        raise SystemExit(f"Unexpected portable launch plan: {plan}")
    print("Verified 17 KVarN pairs and the portable 6/4 launch plan")


def main(target):
    if target != package_terminal.host_target():
        raise SystemExit("Use a native runner for each package")
    pin = package_terminal.PYTHON_PINS[target]
    version = package_terminal._source_version()
    fmt = pin["archive"]
    name = f"{version}-{target}"
    engine = f"{name}-cuda-cuda13"
    source = Path("engines") / f"strata-q4-lite-{engine}.tar.gz"
    out = Path("dist")
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kv-") as tmp:
        work = Path(tmp)
        tool("package_terminal.py", "--out", work, "--target", target, "--commit", os.environ["GITHUB_SHA"])
        archive = work / f"strata-terminal-{name}.{fmt}"
        tool("smoke_terminal.py", archive)
        terminal = smoke_terminal.extract(archive, work / "t")
        tool("feed_tool.py", "pack-control", terminal, "--out", work, "--version", version,
             "--platform", target, "--format", fmt, "--url-prefix=")
        control = out / f"strata-control-{name}.{fmt}"
        shutil.move(work / control.name, control)

        # Start from the actual distributable so the probes exercise its repacked files.
        root = work / "p"
        shutil.unpack_archive(control, root)
        package = root / "components" / "shapes" / "q4_lite" / "engine" / engine
        shutil.unpack_archive(source, package, filter="data")
        if fmt == "zip":
            # The engine tar uses Unix epoch timestamps. ZIP starts in 1980.
            for path in package.rglob("*"):
                if path.is_file() and path.stat().st_mtime == 0:
                    os.utime(path, (315619200, 315619200))  # 1980-01-02 UTC, safe across time zones
        add_launcher(root)
        portable = package_terminal.write_archive(root, f"strata-kvarn-{name}", out, fmt)
        checked = smoke_terminal.extract(portable, work / "check")
        check_portable(checked, pin["python"], work / "sandbox")


if __name__ == "__main__":
    main(sys.argv[1])
