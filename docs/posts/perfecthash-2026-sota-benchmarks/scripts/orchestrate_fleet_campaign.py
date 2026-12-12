#!/usr/bin/env python3
"""Master orchestrator for the 7-host PerfectHash benchmark campaign.

Runs independent physical machines (nv1, nv4, air, n1x, dgx, plus [bolt -> bolt-wsl2 sequentially])
and pulls all JSON artifacts back to scratch/results/<host>/.
"""

import base64
import concurrent.futures
import json
import subprocess
import sys
import time
from pathlib import Path

SCRATCH = Path(__file__).resolve().parent
WORKER_PY = SCRATCH / "host_benchmark_worker.py"
RESULTS_ROOT = SCRATCH / "results"
SSH_KEY = str(Path.home() / ".ssh/id_rsa")


HOST_CONFIGS = {
    "nv1": {
        "kind": "local",
        "work": "/tmp/ph_campaign",
        "out": "/tmp/ph_campaign/results",
        "arch": "x86_64",
        "hw_threads": 64,
        "env_prefix": 'export PATH="/usr/local/cuda/bin:$HOME/.cargo/bin:$PATH"',
        "cuda_devices": [{"index": 0, "name": "NVIDIA GeForce RTX 5080"}],
    },
    "dgx": {
        "kind": "unix_ssh",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "dgx"],
        "scp_opts": [],
        "scp_host": "dgx",
        "work": "/tmp/ph_campaign",
        "out": "/tmp/ph_campaign/results",
        "arch": "x86_64",
        "hw_threads": 40,
        "env_prefix": 'export PATH="/usr/local/cuda/bin:$PATH"\nexport CUDA_VISIBLE_DEVICES=1',
        "cuda_devices": [{"index": 0, "name": "Tesla V100-DGXS-32GB"}],
    },
    "air": {
        "kind": "unix_ssh",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "air"],
        "scp_opts": [],
        "scp_host": "air",
        "work": "/tmp/ph_campaign",
        "out": "/tmp/ph_campaign/results",
        "arch": "arm64",
        "hw_threads": 8,
        "env_prefix": (
            'export PATH="/Users/trent/opt/miniconda3/bin:'
            '/Users/trent/mambaforge/envs/dev-macos_os-macos_arch-arm64_py-313_cuda-none_compiler-llvm/bin:'
            '/opt/homebrew/bin:$PATH"\n'
            'export DYLD_LIBRARY_PATH="/Users/trent/mambaforge/envs/dev-macos_os-macos_arch-arm64_py-313_cuda-none_compiler-llvm/lib:${DYLD_LIBRARY_PATH:-}"'
        ),
        "cuda_devices": [],
    },
    "bolt-wsl2": {
        "kind": "unix_ssh",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-i", SSH_KEY, "trent@bolt-wsl2.trent.me"],
        "scp_opts": ["-o", "IdentitiesOnly=yes", "-i", SSH_KEY],
        "scp_host": "trent@bolt-wsl2.trent.me",
        "work": "/tmp/ph_campaign",
        "out": "/tmp/ph_campaign/results",
        "arch": "arm64",
        "hw_threads": 72,
        "env_prefix": 'export PATH="/usr/local/cuda/bin:$HOME/.cargo/bin:$PATH"\nexport LD_LIBRARY_PATH="/usr/lib/wsl/lib:${LD_LIBRARY_PATH:-}"',
        "cuda_devices": [
            {"index": 0, "name": "NVIDIA RTX PRO 6000 Blackwell Workstation Edition"},
            {"index": 1, "name": "NVIDIA GB300"},
        ],
    },
    "nv4": {
        "kind": "win_ssh",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "nv4"],
        "scp_opts": [],
        "scp_host": "nv4",
        "work": r"C:\ph_campaign",
        "work_scp": "C:/ph_campaign",
        "out": r"C:\ph_campaign\results",
        "vs_launch": r"C:\Program Files\Microsoft Visual Studio\2022\Enterprise\Common7\Tools\Launch-VsDevShell.ps1",
        "vs_arch": "amd64",
        "python_exe": r"C:\Python314\python.exe",
        "extra_path": r"C:\Program Files\LLVM\bin;C:\Users\trentn\.cargo\bin;C:\Program Files\CMake\bin;C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v13.5\bin",
        "arch": "x86_64",
        "hw_threads": 64,
        "cuda_devices": [{"index": 0, "name": "NVIDIA GeForce RTX 5070"}],
    },
    "bolt": {
        "kind": "win_ssh",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-i", SSH_KEY, "Trent@bolt.trent.me"],
        "scp_opts": ["-o", "IdentitiesOnly=yes", "-i", SSH_KEY],
        "scp_host": "Trent@bolt.trent.me",
        "work": r"D:\ph_campaign",
        "work_scp": "D:/ph_campaign",
        "out": r"D:\ph_campaign\results",
        "vs_launch": r"C:\Program Files\Microsoft Visual Studio\18\Professional\Common7\Tools\Launch-VsDevShell.ps1",
        "vs_arch": "arm64",
        "python_exe": "python",
        "extra_path": r"D:\src\clang+llvm-23.1.6-aarch64-pc-windows-msvc\bin;C:\Users\Trent\.cargo\bin;C:\Program Files\CMake\bin;C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v13.5\bin",
        "arch": "arm64",
        "hw_threads": 72,
        "cuda_devices": [
            {"index": 0, "name": "NVIDIA RTX PRO 6000 Blackwell Workstation Edition"},
            {"index": 1, "name": "NVIDIA GB300"},
        ],
    },
    "n1x": {
        "kind": "win_ssh",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "n1x"],
        "scp_opts": [],
        "scp_host": "n1x",
        "work": r"D:\ph_campaign",
        "work_scp": "D:/ph_campaign",
        "out": r"D:\ph_campaign\results",
        "vs_launch": r"C:\Program Files\Microsoft Visual Studio\18\Professional\Common7\Tools\Launch-VsDevShell.ps1",
        "vs_arch": "arm64",
        "python_exe": r"D:\src\cccl-tile-build-inputs-20261110\managed-python\cpython-3.13.18-windows-aarch64-none\python.exe",
        "extra_path": r"D:\src\clang+llvm-23.1.6-aarch64-pc-windows-msvc\bin;D:\src\perfecthash-pr89-rust\cargo\bin;C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v13.5\bin",
        "arch": "arm64",
        "hw_threads": 20,
        "cuda_devices": [{"index": 0, "name": "NVIDIA RTX Spark N1X"}],
    },
    "spark": {
        "kind": "unix_ssh",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "spark"],
        "scp_opts": [],
        "scp_host": "spark",
        "work": "/tmp/ph_campaign",
        "out": "/tmp/ph_campaign/results",
        "arch": "arm64",
        "hw_threads": 20,
        "env_prefix": 'export PATH="/usr/local/cuda/bin:$HOME/.cargo/bin:$PATH"',
        "cuda_devices": [{"index": 0, "name": "NVIDIA GB10"}],
    },
    "fuse": {
        "kind": "unix_ssh",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "fuse"],
        "scp_opts": [],
        "scp_host": "fuse",
        "work": "/tmp/ph_campaign",
        "out": "/tmp/ph_campaign/results",
        "arch": "arm64",
        "hw_threads": 20,
        "env_prefix": 'export PATH="/usr/local/cuda/bin:$HOME/.cargo/bin:$PATH"',
        "cuda_devices": [{"index": 0, "name": "NVIDIA GB10"}],
    },
}


def run_host(name: str, only: str = "all") -> tuple[str, int, float]:
    cfg = HOST_CONFIGS[name]
    host_res_dir = RESULTS_ROOT / name
    host_res_dir.mkdir(parents=True, exist_ok=True)
    log_path = host_res_dir / f"worker_{only}.log"
    t0 = time.time()
    cuda_json_str = json.dumps(cfg["cuda_devices"])
    print(f"[START] {name} (only={only})...", flush=True)

    if cfg["kind"] == "local":
        cmd_str = f'''
set -euo pipefail
{cfg["env_prefix"]}
cp "{WORKER_PY}" "{cfg["work"]}/host_benchmark_worker.py"
python3 -u "{cfg["work"]}/host_benchmark_worker.py" \
  --work="{cfg["work"]}" \
  --out="{cfg["out"]}" \
  --arch="{cfg["arch"]}" \
  --hw-threads={cfg["hw_threads"]} \
  --cuda-devices-json='{cuda_json_str}' \
  --only="{only}"
cp -r "{cfg["out"]}/"*.json "{host_res_dir}/"
'''
        with log_path.open("w", encoding="utf-8") as lf:
            p = subprocess.run(["bash", "-c", cmd_str], stdout=lf, stderr=subprocess.STDOUT, text=True, timeout=3600)
        return name, p.returncode, time.time() - t0

    elif cfg["kind"] == "unix_ssh":
        subprocess.run(
            ["scp", "-q", *cfg["scp_opts"], str(WORKER_PY), f'{cfg["scp_host"]}:{cfg["work"]}/host_benchmark_worker.py'],
            check=True,
            timeout=60,
        )
        remote_sh = f'''
set -euo pipefail
{cfg["env_prefix"]}
python3 -u "{cfg["work"]}/host_benchmark_worker.py" \
  --work="{cfg["work"]}" \
  --out="{cfg["out"]}" \
  --arch="{cfg["arch"]}" \
  --hw-threads={cfg["hw_threads"]} \
  --cuda-devices-json='{cuda_json_str}' \
  --only="{only}"
'''
        with log_path.open("w", encoding="utf-8") as lf:
            p = subprocess.run([*cfg["ssh"], "bash -s"], input=remote_sh, stdout=lf, stderr=subprocess.STDOUT, text=True, timeout=3600)
        subprocess.run(
            ["scp", "-q", *cfg["scp_opts"], f'{cfg["scp_host"]}:{cfg["out"]}/*.json', str(host_res_dir) + "/"],
            check=False,
            timeout=120,
        )
        return name, p.returncode, time.time() - t0

    elif cfg["kind"] == "win_ssh":
        subprocess.run(
            ["scp", "-q", *cfg["scp_opts"], str(WORKER_PY), f'{cfg["scp_host"]}:{cfg["work_scp"]}/host_benchmark_worker.py'],
            check=True,
            timeout=60,
        )
        cuda_b64 = base64.b64encode(cuda_json_str.encode("utf-8")).decode("ascii")
        ps_runner = f'''
$ErrorActionPreference = 'Stop'
& "{cfg["vs_launch"]}" -Arch {cfg["vs_arch"]} -HostArch {cfg["vs_arch"]} -SkipAutomaticLocation
$env:PATH = "{cfg["extra_path"]};$env:PATH"
$null | & "{cfg["python_exe"]}" -u "{cfg["work"]}\\host_benchmark_worker.py" `
  "--work={cfg["work"]}" `
  "--out={cfg["out"]}" `
  "--arch={cfg["arch"]}" `
  "--hw-threads={cfg["hw_threads"]}" `
  "--cuda-devices-b64={cuda_b64}" `
  "--only={only}"
$wrc = $LASTEXITCODE
& tar.exe -czf "{cfg["work"]}\\results_bundle.tar.gz" -C "{cfg["out"]}" .
if ($wrc -ne 0) {{ throw "worker exited with $wrc" }}
'''
        ps_local = SCRATCH / f"_run_bench_{name}.ps1"
        ps_local.write_text(ps_runner, encoding="utf-8")
        subprocess.run(
            ["scp", "-q", *cfg["scp_opts"], str(ps_local), f'{cfg["scp_host"]}:{cfg["work_scp"]}/run_bench.ps1'],
            check=True,
            timeout=60,
        )
        inv = f'& "{cfg["work"]}\\run_bench.ps1"'
        enc = base64.b64encode(inv.encode("utf-16le")).decode("ascii")
        with log_path.open("w", encoding="utf-8") as lf:
            p = subprocess.run(
                [*cfg["ssh"], f"powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand {enc}"],
                stdout=lf,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=3600,
            )
        tar_dst = host_res_dir / "results_bundle.tar.gz"
        if subprocess.run(
            ["scp", "-q", *cfg["scp_opts"], f'{cfg["scp_host"]}:{cfg["work_scp"]}/results_bundle.tar.gz', str(tar_dst)],
            check=False,
            timeout=120,
        ).returncode == 0:
            subprocess.run(["tar", "-xzf", str(tar_dst), "-C", str(host_res_dir)], check=False)
            tar_dst.unlink(missing_ok=True)
        return name, p.returncode, time.time() - t0

    raise ValueError(name)


def run_bolt_pair_sequential(only: str, targets: set) -> list[tuple[str, int, float]]:
    out = []
    # Strictly sequential so Windows 11 host (bolt) and WSL2 guest (bolt-wsl2) NEVER contend on the physical 72-core Grace chip or Blackwell GPUs!
    for h in ["bolt", "bolt-wsl2"]:
        if h in targets:
            res = run_host(h, only)
            print(f"[DONE] {res[0]} rc={res[1]} in {res[2]:.1f}s", flush=True)
            out.append(res)
    return out


def main():
    only = "all"
    hosts = list(HOST_CONFIGS.keys())
    for arg in sys.argv[1:]:
        if arg.startswith("--only="):
            only = arg.split("=", 1)[1]
        elif arg.startswith("--hosts="):
            hosts = [x.strip() for x in arg.split("=", 1)[1].split(",") if x.strip()]

    target_set = set(hosts)
    independent = [h for h in ["nv1", "nv4", "air", "n1x", "dgx", "spark", "fuse"] if h in target_set]
    has_bolt = any(h in target_set for h in ("bolt", "bolt-wsl2"))

    all_results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(run_host, h, only) for h in independent]
        if has_bolt:
            futs.append(pool.submit(run_bolt_pair_sequential, only, target_set))
        for fut in concurrent.futures.as_completed(futs):
            val = fut.result()
            if isinstance(val, list):
                all_results.extend(val)
            else:
                print(f"[DONE] {val[0]} rc={val[1]} in {val[2]:.1f}s", flush=True)
                all_results.append(val)

    print("\n================ CAMPAIGN SUMMARY ================")
    failed = 0
    for h, rc, secs in sorted(all_results):
        print(f"  {h:12s}: {'OK' if rc == 0 else f'FAIL(rc={rc})'} ({secs:.1f}s)")
        if rc != 0:
            failed += 1
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
