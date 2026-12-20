#!/usr/bin/env python3
"""Temporarily point senrenbanka.cfu startup= to a .tjs script, launch via Steam, and wait for output."""
import subprocess
import sys
import time
from pathlib import Path

CFU = Path(r"C:\Users\yexo\AppData\Roaming\YuzuSoft\SenrenBanka\senrenbanka.cfu")

def set_startup(target_tjs: str, forcelog: bool = False):
    lines = CFU.read_text(encoding="utf-8").splitlines()
    out = [l for l in lines if not l.startswith("startup=") and not l.startswith("forcelog=")]
    enc = "".join(f"\\x{ord(c):x}" for c in target_tjs.replace("\\", "/"))
    out.append(f'startup="{enc}"')
    if forcelog:
        out.append('forcelog="\\x79\\x65\\x73"')
    CFU.write_text("\r\n".join(out) + "\r\n", encoding="utf-8")
    print(f"CFU startup -> {target_tjs}")

def is_running() -> bool:
    r = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "if (Get-Process -Name 'SenrenBanka' -ErrorAction SilentlyContinue) { 'YES' } else { 'NO' }"],
        capture_output=True, text=True
    )
    return "YES" in r.stdout

def main():
    if len(sys.argv) < 3:
        print("Usage: run_cfu_script.py <target.tjs> <expected_log> [timeout_sec]")
        sys.exit(1)
    target = sys.argv[1]
    expected = Path(sys.argv[2])
    timeout = int(sys.argv[3]) if len(sys.argv) > 3 else 45

    if is_running():
        print("ERROR: SenrenBanka is already running. Close it first.", file=sys.stderr)
        sys.exit(2)

    if expected.exists():
        expected.unlink()

    set_startup(target, forcelog=False)
    subprocess.run(["powershell", "-NoProfile", "-Command", 'Start-Process "steam://rungameid/1144400"'])

    t0 = time.time()
    while time.time() - t0 < timeout:
        if expected.exists() and expected.stat().st_size > 0:
            time.sleep(1.5)
            print(f"SUCCESS: {expected} generated in {time.time()-t0:.1f}s ({expected.stat().st_size} bytes)")
            break
        time.sleep(0.5)
    else:
        print(f"TIMEOUT after {timeout}s waiting for {expected}", file=sys.stderr)
        sys.exit(3)

    # Wait briefly for clean exit if the script calls closeByScript
    t1 = time.time()
    while is_running() and time.time() - t1 < 8:
        time.sleep(0.5)
    if is_running():
        print("NOTE: SenrenBanka still running.")
    else:
        print("SenrenBanka exited cleanly.")

if __name__ == "__main__":
    main()
