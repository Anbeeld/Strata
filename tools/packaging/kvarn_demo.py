"""Build a portable KVarN preview from the matching Terminal and a local CUDA component."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import package_terminal


def output(argv: list[str | Path], env: dict[str, str]) -> str:
    return subprocess.check_output(argv, text=True, env=env, timeout=60).strip()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engines", type=Path, help="directory containing one packaged demo engine")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    target = package_terminal.host_target()
    pin = package_terminal.PYTHON_PINS[target]
    version = package_terminal._source_version()
    terminal_name = f"strata-terminal-{version}-{target}"
    engine, = (path for path in args.engines.iterdir() if path.is_dir())
    subprocess.run(
        [sys.executable, Path(__file__).with_name("package_engine.py"), "--verify", engine],
        check=True,
    )

    with tempfile.TemporaryDirectory(prefix="strata-kvarn-demo-") as scratch:
        work = Path(scratch)
        subprocess.run(
            [sys.executable, Path(package_terminal.__file__), "--out", work],
            check=True,
        )
        shutil.unpack_archive(work / f"{terminal_name}.{pin['archive']}", work)
        root = work / terminal_name
        components = root / "demo-components"
        package = components / "shapes" / "q4_lite" / "engine" / engine.name
        shutil.copytree(engine, package)
        env = {
            **os.environ,
            "STRATA_COMPONENTS_DIR": str(components),
            "STRATA_UPDATE_FEED": str(components),
            "PYTHONUTF8": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        if target == "windows-x86_64":
            exe = package / "strata.exe"
            # Use the bundled DLLs and system directories for the smoke test.
            env["PATH"] = str(Path(os.environ["SystemRoot"]) / "System32")
        else:
            exe = package / "strata"
            env.pop("LD_LIBRARY_PATH", None)
        if output([exe, "--geometry"], env) != "q4_lite":
            raise SystemExit("The demo engine did not report q4_lite geometry")
        caps = json.loads(output([exe, "--kv-capabilities"], env))
        widths = range(2, 9)
        if (caps.get("version") != 1
                or not {f"kvarn{n}" for n in widths} <= set(caps["formats"])
                or set(caps["pairs"]) != {f"{k}/{v}" for k in widths for v in widths}):
            raise SystemExit(f"The demo engine did not advertise all KVarN pairs: {caps}")

        # Exercise the bundled Terminal through the same argument parser as the quick start.
        for expected, slots, kv in (
            ("kvarn4", 1, ["--kv", "kvarn4"]),
            ("kvarn4/kvarn6", 1, ["--k", "kvarn4", "--v", "kvarn6"]),
            ("kvarn6/kvarn4", 2, ["--k", "kvarn6", "--v", "kvarn4", "--kv-resident", "16384"]),
        ):
            plan = json.loads(output([
                root / pin["python"], "-s", root / "strata.py", "launch", "--plan",
                "--family", "qwen4-35b-a3b", "--model", "GSQ-RCO-IQ2_S", "--context", "32k",
                "--kv-tail", "128", "--parallel", str(slots), "--mtp", "off", "--loop", "off",
                "--vision", "off", "--no-tui", "--output", "json", *kv,
            ], env))
            if not plan.get("ok") or plan["plan"]["settings"]["kv"] != expected:
                raise SystemExit(f"The bundled Terminal rejected the KVarN launch plan: {plan}")
            if slots == 2 and (plan["plan"]["settings"]["parallel"] != slots
                               or plan["plan"]["settings"]["kv_resident"] != 16384):
                raise SystemExit("The bundled Terminal did not plan two slots with a 16K resident window")

        shutil.copy2(package_terminal.REPO / "docs" / "KVARN_DEMO.md", root / "KVARN_DEMO.md")
        args.out.mkdir(parents=True, exist_ok=True)
        archive = package_terminal.write_archive(
            root, f"strata-kvarn-demo-{version}-{target}", args.out, pin["archive"],
        )
        print(f"Built and checked {archive}")


if __name__ == "__main__":
    main()
