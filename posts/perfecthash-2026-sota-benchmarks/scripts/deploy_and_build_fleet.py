#!/usr/bin/env python3
"""Deploy clean stage bundle and build eabf487 Release, 1ed2404 Release, ph_campaign_bench, and deterministic .keys across all remote fleet hosts in parallel."""

import base64
import concurrent.futures
import subprocess
import sys
import time
from pathlib import Path

SCRATCH = Path(__file__).resolve().parent
STAGE = SCRATCH / "stage"
BUNDLE = SCRATCH / "ph_stage_bundle.tar.gz"
SSH_KEY = str(Path.home() / ".ssh/id_rsa")


def build_stage_bundle() -> None:
    print("Packing ph_stage_bundle.tar.gz...", flush=True)
    subprocess.run(
        [
            "tar",
            "-czf",
            str(BUNDLE),
            "-C",
            str(STAGE),
            "perfecthash-eabf487.tar.gz",
            "perfecthash-1ed2404.tar.gz",
            "googletest-v1.15.2.tar.gz",
            "googlebenchmark-v1.9.1.tar.gz",
            "campaign_bench",
            "gen_campaign_keys.py",
        ],
        check=True,
    )
    print(f"Packed {BUNDLE} ({BUNDLE.stat().st_size / 1e6:.2f} MB)", flush=True)


UNIX_BUILD_TEMPLATE = r'''
set -euo pipefail
WORK="/tmp/ph_campaign"
mkdir -p "$WORK"
cd "$WORK"

tar -xzf ph_stage_bundle.tar.gz
rm -rf deps src_main src_base
mkdir -p deps/gtest deps/gbench src_main src_base
tar -xzf googletest-v1.15.2.tar.gz --strip-components=1 -C deps/gtest
tar -xzf googlebenchmark-v1.9.1.tar.gz --strip-components=1 -C deps/gbench
tar -xzf perfecthash-eabf487.tar.gz -C src_main
tar -xzf perfecthash-1ed2404.tar.gz -C src_base

__EXTRA_ENV__

echo "=== Generating deterministic keys ==="
python3 "$WORK/gen_campaign_keys.py" "$WORK/src_main/keys" "$WORK/keys_cache"

echo "=== Building main (eabf487) Release ==="
rm -rf "$WORK/build_main_rel" "$WORK/install_main_rel"
cmake -S "$WORK/src_main" -B "$WORK/build_main_rel" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX="$WORK/install_main_rel" \
  -DPERFECTHASH_ENABLE_NATIVE_ARCH=OFF \
  -DPERFECTHASH_ENABLE_TESTS=ON \
  -DPERFECTHASH_ENABLE_GBENCH=ON \
  __CMAKE_EXTRA_MAIN__ \
  -DFETCHCONTENT_SOURCE_DIR_GOOGLETEST="$WORK/deps/gtest" \
  -DFETCHCONTENT_SOURCE_DIR_GOOGLEBENCHMARK="$WORK/deps/gbench"
cmake --build "$WORK/build_main_rel" --parallel
cmake --install "$WORK/build_main_rel"

echo "=== Building ph_campaign_bench Release ==="
rm -rf "$WORK/build_cbench_rel"
cmake -S "$WORK/campaign_bench" -B "$WORK/build_cbench_rel" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_PREFIX_PATH="$WORK/install_main_rel" \
  -DPERFECTHASH_LIB_DIR="$WORK/install_main_rel/lib"
cmake --build "$WORK/build_cbench_rel" --parallel
"$WORK/build_cbench_rel/ph_campaign_bench" --keys-root="$WORK/keys_cache" --suite=pgo-train

echo "=== Building baseline (1ed2404) Release ==="
rm -rf "$WORK/build_base_rel"
cmake -S "$WORK/src_base" -B "$WORK/build_base_rel" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DPERFECTHASH_ENABLE_NATIVE_ARCH=OFF \
  -DPERFECTHASH_ENABLE_TESTS=ON \
  __CMAKE_EXTRA_BASE__ \
  -DFETCHCONTENT_SOURCE_DIR_GOOGLETEST="$WORK/deps/gtest"
cmake --build "$WORK/build_base_rel" --parallel

echo "=== BUILD_OK ==="
'''

WINDOWS_BUILD_TEMPLATE = r'''
$ErrorActionPreference = 'Stop'
$Work = '__WORKDIR__'
New-Item -ItemType Directory -Force -Path $Work | Out-Null
Set-Location $Work

& tar.exe -xzf "$Work\ph_stage_bundle.tar.gz"
foreach ($d in @("deps", "src_main", "src_base")) {
    if (Test-Path "$Work\$d") { Remove-Item -Recurse -Force "$Work\$d" }
}
New-Item -ItemType Directory -Force -Path "$Work\deps\gtest", "$Work\deps\gbench", "$Work\src_main", "$Work\src_base" | Out-Null
& tar.exe -xzf "$Work\googletest-v1.15.2.tar.gz" --strip-components=1 -C "$Work\deps\gtest"
& tar.exe -xzf "$Work\googlebenchmark-v1.9.1.tar.gz" --strip-components=1 -C "$Work\deps\gbench"
& tar.exe -xzf "$Work\perfecthash-eabf487.tar.gz" -C "$Work\src_main"
& tar.exe -xzf "$Work\perfecthash-1ed2404.tar.gz" -C "$Work\src_base"

& "__VS_LAUNCH__" -Arch __VS_ARCH__ -HostArch __VS_ARCH__ -SkipAutomaticLocation
__EXTRA_PS_SETUP__

Write-Output "=== Generating deterministic keys ==="
$null | & "__PYTHON_EXE__" "$Work\gen_campaign_keys.py" "$Work\src_main\keys" "$Work\keys_cache"
if ($LASTEXITCODE -ne 0) { throw "gen_campaign_keys failed" }

Write-Output "=== Building main (eabf487) Release ==="
foreach ($d in @("build_main_rel", "install_main_rel")) {
    if (Test-Path "$Work\$d") { Remove-Item -Recurse -Force "$Work\$d" }
}
$WorkFwd = $Work -replace '\\', '/'
$null | & cmake.exe -S "$WorkFwd/src_main" -B "$WorkFwd/build_main_rel" -G Ninja `
  -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_C_COMPILER=cl `
  -DCMAKE_CXX_COMPILER=cl `
  "-DCMAKE_INSTALL_PREFIX=$WorkFwd/install_main_rel" `
  -DPERFECTHASH_ENABLE_NATIVE_ARCH=OFF `
  -DPERFECTHASH_ENABLE_TESTS=ON `
  -DPERFECTHASH_ENABLE_GBENCH=ON `
  __WIN_CMAKE_EXTRA__ `
  "-DFETCHCONTENT_SOURCE_DIR_GOOGLETEST=$WorkFwd/deps/gtest" `
  "-DFETCHCONTENT_SOURCE_DIR_GOOGLEBENCHMARK=$WorkFwd/deps/gbench"
if ($LASTEXITCODE -ne 0) { throw "cmake configure main failed" }

$null | & cmake.exe --build "$WorkFwd/build_main_rel" --parallel
if ($LASTEXITCODE -ne 0) { throw "cmake build main failed" }

$null | & cmake.exe --install "$WorkFwd/build_main_rel"
if ($LASTEXITCODE -ne 0) { throw "cmake install main failed" }

Write-Output "=== Building ph_campaign_bench Release ==="
if (Test-Path "$Work\build_cbench_rel") { Remove-Item -Recurse -Force "$Work\build_cbench_rel" }
$null | & cmake.exe -S "$WorkFwd/campaign_bench" -B "$WorkFwd/build_cbench_rel" -G Ninja `
  -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_C_COMPILER=cl `
  -DCMAKE_CXX_COMPILER=cl `
  "-DCMAKE_PREFIX_PATH=$WorkFwd/install_main_rel" `
  "-DPERFECTHASH_LIB_DIR=$WorkFwd/install_main_rel/bin"
if ($LASTEXITCODE -ne 0) { throw "cmake configure cbench failed" }

$null | & cmake.exe --build "$WorkFwd/build_cbench_rel" --parallel
if ($LASTEXITCODE -ne 0) { throw "cmake build cbench failed" }

$env:PATH = "$Work\install_main_rel\bin;$Work\build_main_rel\bin;$env:PATH"
$null | & "$Work\build_cbench_rel\ph_campaign_bench.exe" "--keys-root=$Work\keys_cache" "--suite=pgo-train"
if ($LASTEXITCODE -ne 0) { throw "ph_campaign_bench smoke failed" }

Write-Output "=== Building baseline (1ed2404) Release ==="
if (Test-Path "$Work\build_base_rel") { Remove-Item -Recurse -Force "$Work\build_base_rel" }
$null | & cmake.exe -S "$WorkFwd/src_base" -B "$WorkFwd/build_base_rel" -G Ninja `
  -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_C_COMPILER=cl `
  -DCMAKE_CXX_COMPILER=cl `
  -DPERFECTHASH_ENABLE_NATIVE_ARCH=OFF `
  -DPERFECTHASH_ENABLE_TESTS=ON `
  __WIN_CMAKE_EXTRA__ `
  "-DFETCHCONTENT_SOURCE_DIR_GOOGLETEST=$WorkFwd/deps/gtest"
if ($LASTEXITCODE -ne 0) { throw "cmake configure base failed" }

$null | & cmake.exe --build "$WorkFwd/build_base_rel" --parallel
if ($LASTEXITCODE -ne 0) { throw "cmake build base failed" }

Write-Output "=== BUILD_OK ==="
'''

NV4_LLVM_SHIM_SETUP = r'''
$env:PATH = "C:\Program Files\LLVM\bin;C:\Users\trentn\.cargo\bin;C:\Program Files\CMake\bin;$env:PATH"
$ShimDir = "$Work\llvm-shim"
New-Item -ItemType Directory -Force -Path "$ShimDir\include\llvm\Config" | Out-Null
Set-Content -Path "$ShimDir\include\llvm\Config\llvm-config.h" -Value "#pragma once`n#define LLVM_VERSION_MAJOR 21`n#define LLVM_VERSION_MINOR 1`n#define LLVM_VERSION_PATCH 8`n" -Encoding UTF8
$LlvmConfigCmake = @"
set(LLVM_FOUND TRUE)
set(LLVM_PACKAGE_VERSION "21.1.8")
set(LLVM_VERSION_MAJOR 21)
set(LLVM_INCLUDE_DIRS "C:/Program Files/LLVM/include;C:/ph_campaign/llvm-shim/include")
set(LLVM_DEFINITIONS "")
if(NOT TARGET LLVM-C)
    add_library(LLVM-C SHARED IMPORTED)
    set_target_properties(LLVM-C PROPERTIES
        IMPORTED_IMPLIB "C:/Program Files/LLVM/lib/LLVM-C.lib"
        IMPORTED_LOCATION "C:/Program Files/LLVM/bin/LLVM-C.dll"
    )
endif()
"@
Set-Content -Path "$ShimDir\LLVMConfig.cmake" -Value $LlvmConfigCmake -Encoding UTF8
'''

REMOTE_HOSTS = {
    "dgx": {
        "os": "unix",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "dgx"],
        "scp_dest": "dgx:/tmp/ph_campaign/ph_stage_bundle.tar.gz",
        "scp_opts": [],
        "extra_env": 'export PATH="/usr/local/cuda/bin:$PATH"',
        "cmake_extra": '-DPERFECTHASH_USE_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=70 -DLLVM_DIR=/usr/lib/llvm-19/lib/cmake/llvm -DPERFECTHASH_STATIC_LLVM=OFF',
    },
    "bolt-wsl2": {
        "os": "unix",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-i", SSH_KEY, "trent@bolt-wsl2.trent.me"],
        "scp_dest": "trent@bolt-wsl2.trent.me:/tmp/ph_campaign/ph_stage_bundle.tar.gz",
        "scp_opts": ["-o", "IdentitiesOnly=yes", "-i", SSH_KEY],
        "extra_env": 'export PATH="/usr/local/cuda/bin:$HOME/.cargo/bin:$PATH"\nexport LD_LIBRARY_PATH="/usr/lib/wsl/lib:${LD_LIBRARY_PATH:-}"',
        "cmake_extra": '-DPERFECTHASH_USE_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES="103;120" -DLLVM_DIR=/usr/lib/llvm-18/lib/cmake/llvm -DPERFECTHASH_STATIC_LLVM=OFF',
    },
    "air": {
        "os": "unix",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "air"],
        "scp_dest": "air:/tmp/ph_campaign/ph_stage_bundle.tar.gz",
        "scp_opts": [],
        "extra_env": 'export PATH="/Users/trent/opt/miniconda3/bin:/Users/trent/mambaforge/envs/dev-macos_os-macos_arch-arm64_py-313_cuda-none_compiler-llvm/bin:/opt/homebrew/bin:$PATH"\nexport DYLD_LIBRARY_PATH="/Users/trent/mambaforge/envs/dev-macos_os-macos_arch-arm64_py-313_cuda-none_compiler-llvm/lib:${DYLD_LIBRARY_PATH:-}"',
        "cmake_extra": '-DPERFECTHASH_USE_CUDA=OFF -DLLVM_DIR=/Users/trent/mambaforge/envs/dev-macos_os-macos_arch-arm64_py-313_cuda-none_compiler-llvm/lib/cmake/llvm -DPERFECTHASH_STATIC_LLVM=OFF',
    },
    "nv4": {
        "os": "win",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "nv4"],
        "scp_dest": "nv4:C:/ph_campaign/ph_stage_bundle.tar.gz",
        "scp_opts": [],
        "workdir": r"C:\ph_campaign",
        "vs_launch": r"C:\Program Files\Microsoft Visual Studio\2022\Enterprise\Common7\Tools\Launch-VsDevShell.ps1",
        "vs_arch": "amd64",
        "python_exe": r"C:\Python314\python.exe",
        "extra_ps": NV4_LLVM_SHIM_SETUP,
        "win_cmake_extra": '`-DPERFECTHASH_USE_CUDA=ON `-DCMAKE_CUDA_ARCHITECTURES=120 `-DCMAKE_CUDA_FLAGS="-allow-unsupported-compiler" "-DLLVM_DIR=C:/ph_campaign/llvm-shim" `-DPERFECTHASH_STATIC_LLVM=OFF',
    },
    "bolt": {
        "os": "win",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-i", SSH_KEY, "Trent@bolt.trent.me"],
        "scp_dest": "Trent@bolt.trent.me:D:/ph_campaign/ph_stage_bundle.tar.gz",
        "scp_opts": ["-o", "IdentitiesOnly=yes", "-i", SSH_KEY],
        "workdir": r"D:\ph_campaign",
        "vs_launch": r"C:\Program Files\Microsoft Visual Studio\18\Professional\Common7\Tools\Launch-VsDevShell.ps1",
        "vs_arch": "arm64",
        "python_exe": "python",
        "extra_ps": r'$env:PATH = "D:\src\clang+llvm-23.1.6-aarch64-pc-windows-msvc\bin;C:\Users\Trent\.cargo\bin;C:\Program Files\CMake\bin;$env:PATH"',
        "win_cmake_extra": '`-DPERFECTHASH_USE_CUDA=ON "-DCMAKE_CUDA_ARCHITECTURES=103;120" `-DCMAKE_CUDA_FLAGS="-allow-unsupported-compiler" "-DLLVM_DIR=D:/src/clang+llvm-23.1.6-aarch64-pc-windows-msvc/lib/cmake/llvm" `-DPERFECTHASH_STATIC_LLVM=OFF',
    },
    "n1x": {
        "os": "win",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "n1x"],
        "scp_dest": "n1x:D:/ph_campaign/ph_stage_bundle.tar.gz",
        "scp_opts": [],
        "workdir": r"D:\ph_campaign",
        "vs_launch": r"C:\Program Files\Microsoft Visual Studio\18\Professional\Common7\Tools\Launch-VsDevShell.ps1",
        "vs_arch": "arm64",
        "python_exe": r"D:\src\cccl-tile-build-inputs-20261110\managed-python\cpython-3.13.18-windows-aarch64-none\python.exe",
        "extra_ps": r'$env:PATH = "D:\src\clang+llvm-23.1.6-aarch64-pc-windows-msvc\bin;D:\src\perfecthash-pr89-rust\cargo\bin;D:\src\cccl-tile-build-inputs-20261110\managed-python\cpython-3.13.18-windows-aarch64-none;$env:PATH"',
        "win_cmake_extra": '`-DPERFECTHASH_USE_CUDA=ON `-DCMAKE_CUDA_ARCHITECTURES=121 `-DCMAKE_CUDA_FLAGS="-allow-unsupported-compiler" "-DLLVM_DIR=D:/src/clang+llvm-23.1.6-aarch64-pc-windows-msvc/lib/cmake/llvm" `-DPERFECTHASH_STATIC_LLVM=OFF "-DPython3_EXECUTABLE=D:/src/cccl-tile-build-inputs-20261110/managed-python/cpython-3.13.18-windows-aarch64-none/python.exe" "-DCARGO_EXECUTABLE=D:/src/perfecthash-pr89-rust/cargo/bin/cargo.exe"',
    },
    "spark": {
        "os": "unix",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "spark"],
        "scp_dest": "spark:/tmp/ph_campaign/ph_stage_bundle.tar.gz",
        "scp_opts": [],
        "extra_env": 'export PATH="/usr/local/cuda/bin:/usr/bin:/bin:/home/trent/miniforge3/envs/ph314/bin:$HOME/.cargo/bin:$PATH"',
        "cmake_extra": '-DPERFECTHASH_USE_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=121 -DLLVM_DIR=/usr/lib/llvm-18/lib/cmake/llvm -DPERFECTHASH_STATIC_LLVM=OFF -DPython3_EXECUTABLE=/usr/bin/python3',
    },
    "fuse": {
        "os": "unix",
        "ssh": ["ssh", "-x", "-o", "BatchMode=yes", "fuse"],
        "scp_dest": "fuse:/tmp/ph_campaign/ph_stage_bundle.tar.gz",
        "scp_opts": [],
        "extra_env": 'export PATH="/usr/local/cuda/bin:$HOME/.cargo/bin:$PATH"',
        "cmake_extra": '-DPERFECTHASH_USE_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=121 -DLLVM_DIR=/tmp/ph_campaign/llvm18_shim -DPERFECTHASH_STATIC_LLVM=OFF',
    },
}


def deploy_and_build_one(name: str, cfg: dict) -> tuple[str, int, float, str]:
    t0 = time.time()
    log_file = SCRATCH / f"build_{name}.log"
    try:
        if cfg["os"] == "unix":
            subprocess.run([*cfg["ssh"], "mkdir -p /tmp/ph_campaign"], check=True, timeout=30)
            subprocess.run(["scp", "-q", *cfg["scp_opts"], str(BUNDLE), cfg["scp_dest"]], check=True, timeout=180)
            script = (
                UNIX_BUILD_TEMPLATE
                .replace("__EXTRA_ENV__", cfg["extra_env"])
                .replace("__CMAKE_EXTRA_MAIN__", cfg["cmake_extra"])
                .replace("__CMAKE_EXTRA_BASE__", cfg["cmake_extra"])
            )
            p = subprocess.run([*cfg["ssh"], "bash -s"], input=script, text=True, capture_output=True, timeout=1200)
        else:
            mk = f'New-Item -ItemType Directory -Force -Path "{cfg["workdir"]}" | Out-Null'
            enc_mk = base64.b64encode(mk.encode("utf-16le")).decode("ascii")
            subprocess.run([*cfg["ssh"], f"powershell -NoProfile -NonInteractive -EncodedCommand {enc_mk}"], check=True, timeout=30)
            subprocess.run(["scp", "-q", *cfg["scp_opts"], str(BUNDLE), cfg["scp_dest"]], check=True, timeout=180)

            ps_script = (
                WINDOWS_BUILD_TEMPLATE
                .replace("__WORKDIR__", cfg["workdir"])
                .replace("__VS_LAUNCH__", cfg["vs_launch"])
                .replace("__VS_ARCH__", cfg["vs_arch"])
                .replace("__PYTHON_EXE__", cfg["python_exe"])
                .replace("__EXTRA_PS_SETUP__", cfg["extra_ps"])
                .replace("__WIN_CMAKE_EXTRA__", cfg["win_cmake_extra"])
            )
            local_ps1 = SCRATCH / f"_remote_build_{name}.ps1"
            local_ps1.write_text(ps_script, encoding="utf-8")
            remote_ps1 = cfg["scp_dest"].replace("ph_stage_bundle.tar.gz", "remote_build.ps1")
            subprocess.run(["scp", "-q", *cfg["scp_opts"], str(local_ps1), remote_ps1], check=True, timeout=60)
            run_cmd = f'& "{cfg["workdir"]}\\remote_build.ps1"'
            enc_run = base64.b64encode(run_cmd.encode("utf-16le")).decode("ascii")
            p = subprocess.run(
                [*cfg["ssh"], f"powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand {enc_run}"],
                text=True,
                capture_output=True,
                timeout=1500,
            )

        combined = p.stdout + "\n--- STDERR ---\n" + p.stderr
        log_file.write_text(combined, encoding="utf-8")
        elapsed = time.time() - t0
        tail = "\n".join(combined.strip().splitlines()[-12:])
        return name, p.returncode, elapsed, tail
    except Exception as exc:
        elapsed = time.time() - t0
        log_file.write_text(repr(exc), encoding="utf-8")
        return name, -1, elapsed, repr(exc)


def main() -> None:
    targets = sys.argv[1:] if len(sys.argv) > 1 else list(REMOTE_HOSTS.keys())
    build_stage_bundle()
    # Also ensure local nv1 keys_cache is generated!
    if Path("/tmp/ph_campaign/src_main/keys").exists():
        subprocess.run(
            ["python3", str(STAGE / "gen_campaign_keys.py"), "/tmp/ph_campaign/src_main/keys", "/tmp/ph_campaign/keys_cache"],
            check=True,
        )

    failures = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(targets)) as pool:
        futs = [pool.submit(deploy_and_build_one, t, REMOTE_HOSTS[t]) for t in targets]
        for fut in concurrent.futures.as_completed(futs):
            name, rc, secs, tail = fut.result()
            status = "OK" if rc == 0 else f"FAILED(rc={rc})"
            print(f"\n=== [{name}] {status} in {secs:.1f}s ===", flush=True)
            print(tail, flush=True)
            if rc != 0:
                failures += 1
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
