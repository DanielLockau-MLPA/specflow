# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Example railguard providers for an ELF binary and a program-counter (PC) trace.

specs/railguard.json of the project:
  {"inventory": ["python3", "tools/elf_provider.py", "inventory", "build/app.elf"],
   "trace":     ["python3", "tools/elf_provider.py", "trace", "build/app.elf", "build/pc_trace.txt"]}

`inventory` lists the function symbols of the ELF (nm). `trace` maps each program counter (hex or decimal, one per
line, as dumped by the test rig) to the function symbol whose address range contains it. The trace is reported as
incomplete: sampled or partial traces and inlined code can hide functions that ran. Use CROSS=arm-none-eabi- for a
cross toolchain. Keys are the symbol names.
"""
import bisect
import json
import os
import subprocess
import sys

FUNCTION_TYPES = "tTwW"


def symbols():
    out = subprocess.run([os.environ.get("CROSS", "") + "nm", "-S", "-n", "--defined-only", sys.argv[2]],
                         capture_output=True, text=True, check=True).stdout
    found = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[2] in FUNCTION_TYPES:
            found.append((int(parts[0], 16), int(parts[1], 16), parts[3]))
    return found


def main():
    found = symbols()
    if sys.argv[1] == "inventory":
        functions = {name for _, _, name in found}
        complete = True
    else:
        starts = [a for a, _, _ in found]
        functions = set()
        with open(sys.argv[3], encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    pc = int(line.split()[0], 0)
                    i = bisect.bisect_right(starts, pc) - 1
                    if i >= 0 and pc < found[i][0] + max(found[i][1], 1):
                        functions.add(found[i][2])
        complete = False
    print(json.dumps({"schema": 1, "functions": sorted(functions), "complete": complete}))


if __name__ == "__main__":
    main()
