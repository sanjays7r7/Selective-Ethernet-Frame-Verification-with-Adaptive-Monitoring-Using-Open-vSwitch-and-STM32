import subprocess
import sys


BRIDGE = "br0"
SOURCE = "veth1"
MONITOR = "veth3"
NAME = "ecu1_mirror"


def ovs(*args):
    return subprocess.check_output(
        ["ovs-vsctl", *args],
        text=True
    ).strip()


def mirror_ids():
    result = ovs("get", "Bridge", BRIDGE, "mirrors")
    return set(result.strip("[]").replace(",", " ").split())


def project_ids():
    result = ovs(
        "--bare",
        "--columns=_uuid",
        "find", "Mirror",
        "name=" + NAME
    )
    return set(result.split())


def mirror_status():
    return bool(mirror_ids() & project_ids())


def enable_mirror():

    if mirror_status():
        print("Mirroring already enabled")
        return

    if mirror_ids():
        raise RuntimeError("Another mirror is configured")

    for port in [SOURCE, MONITOR]:
        if ovs("port-to-br", port) != BRIDGE:
            raise RuntimeError("Incorrect port configuration")

    ovs(
        "--", "--id=@src", "get", "Port", SOURCE,
        "--", "--id=@dst", "get", "Port", MONITOR,
        "--", "--id=@m", "create", "Mirror",
        "name=" + NAME,
        "select_src_port=@src",
        "output_port=@dst",
        "--", "add", "Bridge", BRIDGE,
        "mirrors", "@m"
    )

    if not mirror_status():
        raise RuntimeError("Mirror activation failed")

    print("MIRRORING ENABLED")


def disable_mirror():

    targets = mirror_ids() & project_ids()

    if not targets:
        print("Mirroring already disabled")
        return

    for uuid in targets:
        ovs(
            "remove", "Bridge",
            BRIDGE, "mirrors", uuid
        )

    if mirror_status():
        raise RuntimeError("Mirror removal failed")

    print("MIRRORING DISABLED")


def show_status():

    print("=" * 45)
    print("OPEN VSWITCH MIRROR STATUS")
    print("=" * 45)

    print("Bridge       :", BRIDGE)
    print("Source port  :", SOURCE)
    print("Monitor port :", MONITOR)

    if mirror_status():
        print("Mirror state : ON")
    else:
        print("Mirror state : OFF")

    print("=" * 45)


if __name__ == "__main__":

    if len(sys.argv) != 2:
        print("Usage: ovs_manager.py on/off/status")
        sys.exit(1)

    command = sys.argv[1].lower()

    if command == "on":
        enable_mirror()

    elif command == "off":
        disable_mirror()

    elif command == "status":
        show_status()

    else:
        print("Invalid command")
        sys.exit(1)
