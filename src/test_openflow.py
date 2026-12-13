import subprocess
import time
import re

def run(cmd):
    return subprocess.check_output(
        cmd.split(), text=True
    ).strip()

def capture():
    cmd = [
        "ip", "netns", "exec", "mon",
        "timeout", "-s", "INT", "5",
        "tcpdump", "-ni", "veth3-ns",
        "-c", "10",
        "udp", "and",
        "src", "host", "10.0.0.1", "and",
        "dst", "host", "10.0.0.2", "and",
        "dst", "port", "5000"
    ]

    result = subprocess.run(
        cmd, capture_output=True, text=True
    )

    match = re.search(
        r"(\d+) packets? captured",
        result.stderr
    )

    if result.returncode not in (0, 124) or not match:
        raise RuntimeError(result.stderr)

    return int(match.group(1))

def copy_rule_present():
    flows = run("ovs-ofctl dump-flows br0")
    return any(
        "cookie=0x9010," in line
        for line in flows.splitlines()
    )

def main():
    print("=" * 48)
    print("SELECTIVE OPENFLOW VERIFICATION")
    print("=" * 48)

    if run("ovs-vsctl get Bridge br0 mirrors") != "[]":
        raise RuntimeError("OVS mirror already active")

    if copy_rule_present():
        raise RuntimeError("Test rule already active")

    print("1. Testing normal forwarding")

    before = capture()
    print("Packets before copying:", before)

    if before != 0:
        print("FAIL: Unexpected baseline traffic")
        return

    rule = (
        "cookie=0x9010,priority=200,"
        "hard_timeout=15,"
        "in_port=veth1,udp,"
        "nw_src=10.0.0.1,"
        "nw_dst=10.0.0.2,"
        "tp_dst=5000,"
        "actions=output:veth2,output:veth3"
    )

    print("2. Enabling selective copying")

    subprocess.run(
        ["ovs-ofctl", "add-flow", "br0", rule],
        check=True
    )

    time.sleep(1)

    active = copy_rule_present()
    print("Copy rule active:", active)

    during = capture()
    print("Packets during copying:", during)

    print("3. Waiting for automatic expiration")
    time.sleep(17)

    expired = not copy_rule_present()
    print("Copy rule expired:", expired)

    after = capture()
    print("Packets after expiration:", after)

    print("=" * 48)
    print("EXPERIMENTAL RESULTS")
    print("=" * 48)

    print("Before :", before)
    print("During :", during)
    print("After  :", after)

    if (before == 0 and during == 10
            and after == 0 and active and expired):
        print("OPENFLOW VERIFICATION: PASS")
    else:
        print("OPENFLOW VERIFICATION: CHECK")

    print("=" * 48)

if __name__ == "__main__":
    main()
