#!/usr/bin/env bash
# Build the text-only CUDA engine for the portable KVarN demo.
set -euo pipefail

target=${1:?pass windows-x86_64 or linux-x86_64}
case "$target" in
    windows-x86_64) exe=strata.exe; driver=580.88; py=python; rpath=() ;;
    linux-x86_64) exe=strata; driver=580.65; py=python3
        rpath=(-DCMAKE_BUILD_WITH_INSTALL_RPATH=ON '-DCMAKE_INSTALL_RPATH=$ORIGIN') ;;
    *) echo "Unsupported KVarN demo build target: $target" >&2; exit 1 ;;
esac

cmake -S engine --preset cuda-compile -B build-demo \
    -DSTRATA_GEOMETRY=q4_lite -DSTRATA_KVARN_ALL_PAIRS=ON -DSTRATA_BUILD_HY4_FLASH=OFF \
    '-DCMAKE_CUDA_ARCHITECTURES=75-real;86-real;89-real;120-real;120-virtual' "${rpath[@]}"
cmake --build build-demo --target strata --parallel 2

mkdir -p demo-stage
cp "build-demo/$exe" demo-stage/
if [[ "$target" == linux-* ]]; then
    python3 tools/packaging/collect_libs.py --binary "build-demo/$exe" \
        --search "${CUDA_HOME:-/usr/local/cuda}/lib64" --out demo-stage --also 'libcublasLt.so*'
fi

version=$(sed -n 's/^[[:space:]]*project([^)]*VERSION[[:space:]]*\([0-9][0-9.]*\).*/\1/p' engine/CMakeLists.txt)
"$py" tools/packaging/package_engine.py --src demo-stage --backend cuda --variant cuda13 \
    --shape q4_lite --platform "$target" --version "$version" --out demo-engine \
    --arch sm_75 --arch sm_86 --arch sm_89 --arch sm_120 --arch compute_120 \
    --min-driver "nvidia=$driver" --include SYSTEM-LIBS.txt --include 'licenses/*' \
    --build-id "${GITHUB_SHA:-$(git rev-parse HEAD)}"
