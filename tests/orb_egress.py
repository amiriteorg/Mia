"""Sample Mac sockets during the native recorded probe. Emit counts, never peers or payloads."""
import subprocess
import sys
import time
from pathlib import Path


def main():
    pid = subprocess.check_output(["lsof", "-nP", "-t", "-iTCP:8899", "-sTCP:LISTEN"], text=True).strip()
    if not pid.isdigit():
        raise RuntimeError("Expected one local gateway")
    command = ["nettop", "-n", "-x", "-L", "1", "-p", pid, "-p", "fish-sidecar", "-p", "MiaOrb",
               "-J", "bytes_in,bytes_out"]
    samples = loopback = other = native = 0
    probe = subprocess.Popen([sys.executable, Path(__file__).with_name("probe_orb.py")])
    try:
        while probe.poll() is None:
            rows = subprocess.check_output(command, text=True).splitlines()
            samples += 1
            native += any(row.startswith("MiaOrb.") for row in rows)
            for row in rows:
                if not row.startswith(("tcp", "udp")):
                    continue
                peers = row.split(",", 1)[0].split()[-1].split("<->")
                if peers == ["127.0.0.1:8899", "*:*"]:
                    continue
                if len(peers) == 2 and all(peer.startswith("127.0.0.1:") for peer in peers):
                    loopback += 1
                else:
                    other += 1
            time.sleep(0.20)
    finally:
        probe.wait()
    print(f"samples={samples} native_samples={native} loopback_rows={loopback} other_rows={other}")
    if probe.returncode or not native or not loopback or other:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
