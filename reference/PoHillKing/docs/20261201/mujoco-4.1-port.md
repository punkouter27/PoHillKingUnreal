# MuJoCo 4.1.0 on every side (2026-12-01, owner decision)

Training moved to `mujoco==4.1.0` / `mujoco-warp==4.1.0` in `bc4beb41`; the owner chose to follow with Unity rather than
revert ("force 4.1 upgrade"). AGENTS.md: change MuJoCo only on all four sides at once and re-gate every brain.

## Policy impact

- No brain changed. On the CPU, 4.1 plays the shipped brains like 3.15: Grandpa's mirror duel 12.0 % decided on 3.15
  vs 12.5 % on 4.1, Kim's game-rule duel 8.5 % vs 4.5 % (1.6 SE). Standing on the dome is identical to the last digit;
  under motion forces differ by about 1 % within 0.2 s (rounds diverge, the statistics do not shift).
- The committed `grandpa/duel_stats_python.json` (97 %) and `kim/duel_stats_python.json` (11 %) match neither version
  (stale); every CPU reference is to be rewritten on 4.1 with the current brains, then every Unity gate re-run.
- Unity on 4.1, Grandpa's duel gate: 21 % decided, median 9.8 s (Python 4.1: 12.5 %, 14.4 s), the Unity-decides-more
  offset seen before.

## Unity plugin (`Packages/org.mujoco`)

Upstream `unity/` at tag 4.1.0, with the local patches carried over: the diff of the vendored package against upstream
3.15.0 (`diff -ru` after normalising line endings to LF), applied to 4.1.0 with `patch -p1`; `MjBindings.cs` is regenerated
instead (the `Lib` constant: `"__Internal"` on WebGL players, else `"mujoco"`; every `DllImport("mujoco"` -> `DllImport(Lib`).
Existing `.meta` files are kept (asset GUIDs unchanged). `mujoco.dll` is the official 4.1.0 build from the `mujoco` wheel
(`Training/.venv/Lib/site-packages/mujoco/mujoco.dll`); all 351 bound functions are exported.

## WebGL

`Assets/Plugins/WebGL/MuJoCo/README.md` (4.x needs `-DMUJOCO_ENABLE_AVX=OFF -DMUJOCO_ENABLE_AVX_INTRINSICS=OFF`).

## Android (`Assets/Plugins/MuJoCo/Android/arm64-v8a/libmujoco.so`)

NDK r27c (as the 3.15 library: API 28, libc / libm / libdl only, C++ linked statically), CMake + Ninja on Windows:

    N=android-ndk-r27c
    git clone --depth 1 --branch 4.1.0 https://github.com/google-deepmind/mujoco.git src
    cmake -S src -B build -G Ninja -DCMAKE_TOOLCHAIN_FILE=$N/build/cmake/android.toolchain.cmake \
      -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-28 -DANDROID_STL=c++_static -DCMAKE_BUILD_TYPE=Release \
      -DBUILD_SHARED_LIBS=ON -DMUJOCO_ENABLE_AVX=OFF -DMUJOCO_ENABLE_AVX_INTRINSICS=OFF -DMUJOCO_BUILD_EXAMPLES=OFF \
      -DMUJOCO_BUILD_SIMULATE=OFF -DMUJOCO_BUILD_TESTS=OFF -DMUJOCO_BUILD_STUDIO=OFF -DMUJOCO_TEST_PYTHON_UTIL=OFF \
      -DCMAKE_INSTALL_PREFIX=$PWD/install -DCMAKE_INSTALL_LIBDIR=$PWD/install/lib   # absolute: 4.1's pkg-config step fails on a Windows host otherwise
    cmake --build build --target mujoco
    $N/toolchains/llvm/prebuilt/windows-x86_64/bin/llvm-strip --strip-unneeded -o libmujoco.so install/lib/libmujoco.so

Result: 6.1 MB, AArch64, all 351 bound functions exported. Not yet run on a device: this Unity install has no Android
module (and no Unity Hub), so an Android player build needs that module first.

## Still to do

- Rewrite the CPU references on 4.1 (`duel_stats.py`, `getup_stats.py`, `eval.py` four-ways) and re-run every Unity
  gate; retrain only a brain whose gate fails.
- An Android build on a device (needs Unity's Android module).

WebGL player build on 4.1: succeeded, 0 errors, 109 MB, 14.1 min (`Builds/WebGL`, not deployed). wasm-ld warns of a
signature mismatch for the variadic `mju_error` / `mju_info` (bound without varargs in C#; never called by the game).
