#!/usr/bin/env bash
# Build the editor target, then run the Hill.* automation tests headless. Prints the per-test results.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UE="${UE_ROOT:-/c/Program Files/Epic Games/UE_5.8}"
PROJ="$(cygpath -w "$ROOT/PoHillKingUnreal.uproject")"
"$UE/Engine/Build/BatchFiles/Build.bat" PoHillKingUnrealEditor Win64 Development "-Project=$PROJ" -WaitMutex -NoHotReload > "$ROOT/Saved/build_last.log" 2>&1
RC=$?
grep -E "error C|error LNK|Result:" "$ROOT/Saved/build_last.log" | head -20
[ $RC -eq 0 ] || { echo "BUILD FAILED ($RC)"; exit $RC; }
"$UE/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$PROJ" -nullrhi -unattended -nosplash -nop4 -stdout -FullStdOutLogOutput \
  -ExecCmds="Automation RunTests ${1:-Hill}; Quit" -testexit="Automation Test Queue Empty" > "$ROOT/Saved/tests_last.log" 2>&1
grep -E "Test Completed|Result=|Error:.*Hill|max \|obs|LogHill" "$ROOT/Saved/tests_last.log" | grep -v "^$" | head -40
