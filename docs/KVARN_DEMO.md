# Strata KVarN demo

Download the archive for **Windows x64** or **Linux x86_64**, extract it to a new
folder, and open a terminal in the extracted folder. It contains the Strata
Terminal, Python, and the CUDA engine. Use an NVIDIA GPU with compute
capability 7.5 or newer from the RTX 20, 30, 40 or 50 series and a current NVIDIA
driver. On Linux, use Ubuntu 24.04 or a compatible distribution.
This is a text-only preview for Qwen4-35B-A3B GGUF.

## Start the demo

On the first launch the example downloads about 36 GB of model files. Leave
enough free disk space and use a GPU that can hold the full conversation cache.
The server prints a local address. Open it in your browser to chat.

**Windows PowerShell**

```powershell
$env:STRATA_COMPONENTS_DIR = Join-Path $PWD 'demo-components'
$env:STRATA_UPDATE_FEED = $env:STRATA_COMPONENTS_DIR
.\bin\strata.cmd launch --family qwen4-35b-a3b --model GSQ-RCO-IQ2_S --context 32k --kv kvarn4 --kv-tail 128 --parallel 1 --mtp off --loop off --vision off --yes --no-tui
```

**Linux**

```sh
export STRATA_COMPONENTS_DIR="$PWD/demo-components"
export STRATA_UPDATE_FEED="$STRATA_COMPONENTS_DIR"
./bin/strata launch --family qwen4-35b-a3b --model GSQ-RCO-IQ2_S --context 32k --kv kvarn4 --kv-tail 128 --parallel 1 --mtp off --loop off --vision off --yes --no-tui
```

If you already have a compatible GGUF, use `--model-path PATH` in place of
`--model GSQ-RCO-IQ2_S`. To try different widths for keys and values, replace
`--kv kvarn4` with `--k kvarn6 --v kvarn4`. The demo includes every ordered
combination of 2 through 8 bits. Stop the server with
`.\bin\strata.cmd launch --stop` on Windows or `./bin/strata launch --stop` on Linux.

CI checks that the bundled engine loads and advertises all 49 pairs and that
the Terminal accepts the example settings. Model inference requires an NVIDIA
GPU.
