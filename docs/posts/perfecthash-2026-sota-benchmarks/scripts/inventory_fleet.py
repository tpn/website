#!/usr/bin/env python3
"""Collect comprehensive hardware, software, toolchain, repo, and quiescence inventory across the 7-host fleet."""

import concurrent.futures
import json
import subprocess
from pathlib import Path

OUT_PATH = Path(__file__).resolve().parent / "fleet_inventory.json"

LINUX_PROBE = r'''
set -e
echo "=== HOSTNAME ==="
hostname
echo "=== UNAME ==="
uname -a
echo "=== OS_RELEASE ==="
cat /etc/os-release 2>/dev/null || true
echo "=== UPTIME_LOAD ==="
uptime
echo "=== LSCPU ==="
lscpu 2>/dev/null || true
echo "=== CACHE_SYSFS ==="
for idx in /sys/devices/system/cpu/cpu0/cache/index*; do
  if [ -d "$idx" ]; then
    echo "$(basename $idx): level=$(cat $idx/level 2>/dev/null) type=$(cat $idx/type 2>/dev/null) size=$(cat $idx/size 2>/dev/null) shared=$(cat $idx/shared_cpu_list 2>/dev/null)"
  fi
done
echo "=== MEMINFO ==="
grep -E "MemTotal|MemFree|MemAvailable" /proc/meminfo 2>/dev/null || true
echo "=== NVIDIA_SMI ==="
nvidia-smi --query-gpu=index,name,driver_version,memory.total,memory.used,utilization.gpu,compute_cap,pstate,power.draw --format=csv 2>/dev/null || echo "NO_NVIDIA_GPU"
echo "=== NVCC ==="
export PATH="/usr/local/cuda/bin:$HOME/.cargo/bin:$PATH"
which nvcc 2>/dev/null && nvcc --version 2>/dev/null || echo "NO_NVCC"
ls -d /usr/local/cuda* 2>/dev/null || true
echo "=== COMPILERS_AND_TOOLS ==="
for cmd in cmake ninja gcc g++ clang clang++ rustc cargo python3; do
  printf "%s: " "$cmd"
  if command -v "$cmd" >/dev/null 2>&1; then
    "$cmd" --version | head -n 1
  else
    echo "MISSING"
  fi
done
echo "=== LLVM ==="
for lc in llvm-config llvm-config-21 llvm-config-20 llvm-config-19 llvm-config-18 llvm-config-17 llvm-config-16 llvm-config-15; do
  if command -v "$lc" >/dev/null 2>&1; then
    echo "$lc: $($lc --version) cmakedir=$($lc --cmakedir)"
  fi
done
ls -d /usr/lib/llvm-* 2>/dev/null || true
echo "=== REPOS_AND_DISK ==="
for d in "$HOME/src/perfecthash" "/src/perfecthash"; do
  if [ -d "$d/.git" ]; then
    echo "REPO $d: $(git -C "$d" rev-parse --short HEAD) status_lines=$(git -C "$d" status --porcelain | wc -l)"
  fi
done
df -h "$HOME" /tmp 2>/dev/null || true
echo "=== TOP_PROCS ==="
ps -eo pid,pcpu,pmem,comm --sort=-pcpu | head -n 8
'''

MAC_PROBE = r'''
set -e
echo "=== HOSTNAME ==="
hostname
echo "=== UNAME ==="
uname -a
echo "=== SW_VERS ==="
sw_vers
echo "=== UPTIME_LOAD ==="
uptime
echo "=== SYSCTL_CPU_CACHE_MEM ==="
sysctl -a | grep -E "^(machdep\.cpu|hw\.(ncpu|physicalcpu|logicalcpu|memsize|l1|l2|l3|cachesize|perflevel|optional\.(arm|neon|FEAT)))" || true
echo "=== GPU ==="
system_profiler SPDisplaysDataType 2>/dev/null | head -n 35 || true
echo "=== COMPILERS_AND_TOOLS ==="
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.cargo/bin:$PATH"
for cmd in cmake ninja clang clang++ gcc rustc cargo python3; do
  printf "%s: " "$cmd"
  if command -v "$cmd" >/dev/null 2>&1; then
    "$cmd" --version | head -n 1
  else
    echo "MISSING"
  fi
done
echo "=== LLVM ==="
for p in /opt/homebrew/opt/llvm/bin/llvm-config /opt/homebrew/opt/llvm@*/bin/llvm-config /usr/local/opt/llvm/bin/llvm-config; do
  if [ -x "$p" ]; then
    echo "$p: $($p --version) cmakedir=$($p --cmakedir)"
  fi
done
brew --prefix llvm 2>/dev/null || true
ls -d /opt/homebrew/Cellar/llvm* 2>/dev/null || true
echo "=== REPOS_AND_DISK ==="
for d in "$HOME/src/perfecthash"; do
  if [ -d "$d/.git" ]; then
    echo "REPO $d: $(git -C "$d" rev-parse --short HEAD) status_lines=$(git -C "$d" status --porcelain | wc -l)"
  fi
done
df -h "$HOME" /tmp 2>/dev/null || true
echo "=== TOP_PROCS ==="
ps -Ao pid,pcpu,pmem,comm -r | head -n 8
'''

WINDOWS_PS_PROBE = r'''
$ErrorActionPreference = 'Continue'
Write-Output "=== HOSTNAME ==="
hostname
Write-Output "=== OS ==="
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, OSArchitecture, TotalVisibleMemorySize, FreePhysicalMemory | Format-List
Write-Output "=== CPU ==="
Get-CimInstance Win32_Processor | Select-Object Name, Description, Architecture, NumberOfCores, NumberOfLogicalProcessors, MaxClockSpeed, L2CacheSize, L3CacheSize | Format-List
Write-Output "=== CACHE ==="
Get-CimInstance Win32_CacheMemory | Select-Object Purpose, Level, InstalledSize, MaxCacheSize, CacheType | Format-Table -AutoSize
Write-Output "=== CPU_LOAD ==="
Get-CimInstance Win32_Processor | Select-Object LoadPercentage
Get-Process | Sort-Object CPU -Descending | Select-Object -First 8 Id, ProcessName, CPU, WorkingSet64 | Format-Table -AutoSize
Write-Output "=== NVIDIA_SMI ==="
if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
    nvidia-smi --query-gpu=index,name,driver_version,memory.total,memory.used,utilization.gpu,compute_cap,pstate,power.draw --format=csv
} elseif (Test-Path "C:\Windows\System32\nvidia-smi.exe") {
    & "C:\Windows\System32\nvidia-smi.exe" --query-gpu=index,name,driver_version,memory.total,memory.used,utilization.gpu,compute_cap,pstate,power.draw --format=csv
} else {
    Write-Output "NO_NVIDIA_GPU"
}
Write-Output "=== CUDA ==="
if (Test-Path "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA") {
    Get-ChildItem "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA" | Select-Object Name, FullName
}
if (Get-Command nvcc -ErrorAction SilentlyContinue) {
    nvcc --version
}
Write-Output "=== VSWHERE_MSVC ==="
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (Test-Path $vswhere) {
    & $vswhere -all -products * -property installationPath
    & $vswhere -all -products * -property installationVersion
}
Write-Output "=== TOOLS_AND_LLVM ==="
foreach ($cmd in @("cmake", "ninja", "git", "python", "clang", "rustc", "cargo", "llvm-config")) {
    $c = Get-Command $cmd -ErrorAction SilentlyContinue
    if ($c) {
        Write-Output "$cmd => $($c.Source)"
    } else {
        Write-Output "$cmd => MISSING"
    }
}
foreach ($p in @("C:\Program Files\LLVM", "C:\LLVM", "D:\LLVM", "$env:USERPROFILE\scoop\apps\llvm\current", "C:\Program Files\CMake\bin", "C:\Apps")) {
    if (Test-Path $p) {
        Write-Output "FOUND_PATH: $p"
        Get-ChildItem $p -ErrorAction SilentlyContinue | Select-Object -First 15 Name
    }
}
Get-ChildItem "C:\" -ErrorAction SilentlyContinue | Select-Object Name
Write-Output "=== REPOS_AND_DRIVES ==="
Get-PSDrive -PSProvider FileSystem | Select-Object Name, @{N='UsedGB';E={[math]::Round($_.Used/1GB,1)}}, @{N='FreeGB';E={[math]::Round($_.Free/1GB,1)}} | Format-Table -AutoSize
foreach ($r in @("$env:USERPROFILE\src\perfecthash", "C:\src\perfecthash", "D:\src\perfecthash", "S:\src\perfecthash", "$env:USERPROFILE\Home\src\perfecthash")) {
    if (Test-Path "$r\.git") {
        $sha = git -C $r rev-parse --short HEAD
        $st = (git -C $r status --porcelain | Measure-Object).Count
        Write-Output "REPO $r : sha=$sha dirty=$st"
    }
}
'''

HOSTS = {
    "nv1": {"kind": "local_linux"},
    "dgx": {"kind": "ssh_linux", "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "dgx"]},
    "bolt-wsl2": {
        "kind": "ssh_linux",
        "ssh": [
            "ssh", "-x", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
            "-o", "StrictHostKeyChecking=accept-new", "-i", str(Path.home() / ".ssh/id_rsa"),
            "trent@bolt-wsl2.trent.me",
        ],
    },
    "air": {"kind": "ssh_mac", "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "air"]},
    "nv4": {"kind": "ssh_win", "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "nv4"]},
    "n1x": {"kind": "ssh_win", "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "n1x"]},
    "bolt": {
        "kind": "ssh_win",
        "ssh": [
            "ssh", "-x", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
            "-o", "StrictHostKeyChecking=accept-new", "-i", str(Path.home() / ".ssh/id_rsa"),
            "Trent@bolt.trent.me",
        ],
    },
    "spark": {"kind": "ssh_linux", "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "spark"]},
    "fuse": {"kind": "ssh_linux", "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "fuse"]},
    "leopard": {"kind": "ssh_linux", "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "leopard"]},
}


def probe_host(name: str, cfg: dict) -> tuple[str, dict]:
    kind = cfg["kind"]
    try:
        if kind == "local_linux":
            proc = subprocess.run(["bash", "-c", LINUX_PROBE], text=True, capture_output=True, timeout=60)
        elif kind == "ssh_linux":
            proc = subprocess.run([*cfg["ssh"], "bash -s"], input=LINUX_PROBE, text=True, capture_output=True, timeout=60)
        elif kind == "ssh_mac":
            proc = subprocess.run([*cfg["ssh"], "bash -s"], input=MAC_PROBE, text=True, capture_output=True, timeout=60)
        elif kind == "ssh_win":
            # Encode PowerShell script as UTF-16LE Base64 for clean execution regardless of default shell (cmd or pwsh/powershell)
            import base64
            encoded = base64.b64encode(WINDOWS_PS_PROBE.encode("utf-16le")).decode("ascii")
            proc = subprocess.run(
                [*cfg["ssh"], f"powershell -NoProfile -NonInteractive -EncodedCommand {encoded}"],
                text=True,
                capture_output=True,
                timeout=90,
            )
        else:
            raise ValueError(kind)
        return name, {
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    except Exception as exc:
        return name, {"returncode": -1, "stdout": "", "stderr": repr(exc)}


def main():
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=7) as pool:
        futs = [pool.submit(probe_host, name, cfg) for name, cfg in HOSTS.items()]
        for fut in concurrent.futures.as_completed(futs):
            name, res = fut.result()
            results[name] = res
            print(f"=== {name} (rc={res['returncode']}, stdout={len(res['stdout'])}B) ===")
    OUT_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Saved {OUT_PATH}")
    for name in ["nv1", "nv4", "air", "n1x", "bolt", "bolt-wsl2", "dgx"]:
        print(f"\n==================== {name} ====================")
        print(results[name]["stdout"])
        if results[name]["stderr"].strip():
            print(f"--- STDERR ({name}) ---")
            print(results[name]["stderr"][:1000])


if __name__ == "__main__":
    main()
