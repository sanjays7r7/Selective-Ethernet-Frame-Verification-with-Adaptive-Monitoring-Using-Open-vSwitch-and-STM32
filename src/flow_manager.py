import subprocess
import time
import sys

BRIDGE = "br0"
COOKIE = "0x9011"

MATCH = (
    "priority=200,in_port=veth1,udp,"
    "nw_src=10.0.0.1,"
    "nw_dst=10.0.0.2,"
    "tp_dst=5000"
)

def run(*args):
    return subprocess.check_output(
        args, text=True
    ).strip()

def mirror_status():
    flows = run(
        "ovs-ofctl", "dump-flows", BRIDGE
    )
    return any(
        "cookie=0x9011," in line
        for line in flows.splitlines()
    )

def enable_mirror():
    mirrors = run(
        "ovs-vsctl", "get",
        "Bridge", BRIDGE, "mirrors"
    )

    if mirrors != "[]":
        raise RuntimeError(
            "Existing OVS mirror detected"
        )

    if mirror_status():
        print("Selective copying already ON")
        return

    flows = run(
        "ovs-ofctl", "dump-flows", BRIDGE
    )

    if "priority=200," in flows:
        raise RuntimeError(
            "Existing priority 200 rule detected"
        )

    rule = (
        f"cookie={COOKIE}," + MATCH +
        ",actions=output:veth2,output:veth3"
    )

    run(
        "ovs-ofctl", "add-flow",
        BRIDGE, rule
    )

    if not mirror_status():
        raise RuntimeError(
            "Copy rule installation failed"
        )

    print("SELECTIVE COPYING ENABLED")

def disable_mirror():
    selector = (
        f"cookie={COOKIE}/0xffffffffffffffff,"
        + MATCH
    )

    run(
        "ovs-ofctl", "--strict",
        "del-flows", BRIDGE, selector
    )

    if mirror_status():
        raise RuntimeError(
            "Copy rule removal failed"
        )

    print("SELECTIVE COPYING DISABLED")

def test():
    from test_openflow import capture

    print("=" * 45)
    print("OPENFLOW MANAGER TEST")
    print("=" * 45)

    if mirror_status():
        raise RuntimeError(
            "Copying already enabled"
        )

    print("Checking baseline")
    before = capture()
    print("Before:", before)

    if before != 0:
        print("Unexpected baseline traffic")
        return

    try:
        enable_mirror()
        time.sleep(2)

        during = capture()
        print("During:", during)

    finally:
        disable_mirror()

    time.sleep(2)

    after = capture()
    print("After:", after)

    print("=" * 45)

    if before == 0 and during == 10 and after == 0:
        print("FLOW MANAGER TEST: PASS")
    else:
        print("FLOW MANAGER TEST: CHECK")

    print("=" * 45)

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Use: on | off | status | test")
        sys.exit(1)

    command = sys.argv[1]

    if command == "on":
        enable_mirror()
    elif command == "off":
        disable_mirror()
    elif command == "status":
        print("COPYING:", "ON" if mirror_status() else "OFF")
    elif command == "test":
        test()
    else:
        print("Invalid command")
        sys.exit(1)
