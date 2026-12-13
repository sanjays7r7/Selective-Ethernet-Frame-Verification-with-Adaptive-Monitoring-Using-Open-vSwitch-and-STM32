import subprocess
import time
import re
import sys
from pathlib import Path

folder = Path(__file__).resolve().parent

def switch_count():
    output = subprocess.check_output(
        ["ovs-ofctl", "dump-flows", "br0"],
        text=True
    )

    port = subprocess.check_output(
        ["ovs-vsctl", "get", "Interface", "veth1", "ofport"], text=True
    ).strip()
    matches = []
    for line in output.splitlines():
        if ("priority=100," in line
            and "nw_src=10.0.0.1," in line
            and "nw_dst=10.0.0.2," in line
            and "tp_dst=5000 " in line
            and "udp," in line
            and re.search(rf"in_port=(veth1|{port}),", line)):
            matches.append(line)

    if len(matches) != 1:
        raise RuntimeError("Expected one selected UDP flow")

    return int(re.search(r"n_packets=(\d+)", matches[0]).group(1))


print("=" * 45)
print("SELECTIVE ETHERNET FRAME VERIFICATION")
print("=" * 45)

before = switch_count()
print("Initial switch count:", before)

receiver = subprocess.Popen(
    ["ip", "netns", "exec", "ns2",
     sys.executable, "-u", str(folder / "receiver.py")],
    stdout=subprocess.PIPE,
    text=True
)

try:
    ready = receiver.stdout.readline().strip()
    if "Ready" not in ready:
        raise RuntimeError("Receiver failed to start")

    print("ECU 2 ready")
    print("Starting ECU 1")

    sender = subprocess.run(
        ["ip", "netns", "exec", "ns1",
         sys.executable, str(folder / "sender.py")],
        capture_output=True,
        text=True,
        check=True,
        timeout=15
    )

    output, _ = receiver.communicate(timeout=65)

    if receiver.returncode != 0:
        raise RuntimeError("Receiver failed")

finally:
    if receiver.poll() is None:
        receiver.terminate()
        receiver.wait()

time.sleep(2)

after = switch_count()

if after < before:
    raise RuntimeError("Switch counter reset")

tx = [int(x) for x in re.findall(
    r"^TX (\d+)$", sender.stdout, re.M
)]

rx = [int(x) for x in re.findall(
    r"^RX (\d+)$", output, re.M
)]

matched = after - before

missing = sorted(set(tx) - set(rx))
duplicates = len(rx) - len(set(rx))

if not tx:
    raise RuntimeError("No transmission records")

loss = 100 * len(missing) / len(tx)

passed = (
    tx == list(range(1, 11))
    and tx == rx
    and len(tx) == matched
)

print("=" * 45)
print("EXPERIMENTAL RESULTS")
print("=" * 45)

print("ECU 1 transmitted :", len(tx))
print("OVS matched       :", matched)
print("ECU 2 received    :", len(rx))
print("Missing sequences :", missing)
print("Duplicate packets :", duplicates)
print("Missing rate      :", round(loss, 2), "%")
print("Final switch count:", after)

print("=" * 45)

if passed:
    print("VERIFICATION STATUS : PASS")
else:
    print("VERIFICATION STATUS : CHECK")

print("=" * 45)
sys.exit(0 if passed else 1)
