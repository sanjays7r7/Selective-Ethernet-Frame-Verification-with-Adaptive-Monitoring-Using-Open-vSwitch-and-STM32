import csv, re, subprocess as sp, time
from pathlib import Path
from flow_manager import mirror_status

def cmd(s):
    return sp.check_output(
        s.split(), text=True, timeout=6
    ).strip()

def check(ok, why):
    if not ok:
        raise RuntimeError(why)

def wait_for(state, start):
    while time.monotonic() - start < 30:
        if mirror_status() == state:
            return round(
                time.monotonic() - start, 2
            )
        time.sleep(0.25)

    raise RuntimeError(
        "Timeout waiting for copying=" + str(state)
    )

def sample():
    args = (
        "ip netns exec mon timeout -s INT 5 "
        "tcpdump -ni veth3-ns -w /dev/null "
        "udp and src host 10.0.0.1 and "
        "dst host 10.0.0.2 and dst port 5000"
    )

    p = sp.run(
        args.split(),
        capture_output=True,
        text=True,
        timeout=10
    )

    m = re.search(
        r"(\d+) packets? captured", p.stderr
    )

    check(
        p.returncode == 124 and m and
        re.search(
            r"(?m)^0 packets dropped by kernel",
            p.stderr
        ),
        "Capture error: " + p.stderr
    )

    return int(m[1])

def counter():
    flows = cmd("ovs-ofctl dump-flows br0")

    line = next(
        x for x in flows.splitlines()
        if "priority=100," in x
        and "tp_dst=5000" in x
    )

    return int(
        re.search(r"n_packets=(\d+)", line)[1]
    )

def quiet():
    check(
        not mirror_status(),
        "Copying still ON"
    )

    n = counter()
    count = sample()

    check(
        counter() > n,
        "No baseline UDP traffic"
    )

    check(
        not mirror_status(),
        "Unexpected activation"
    )

    return count

def cycle(rate, row):
    check(
        "qdisc noqueue 0: root" in
        cmd("tc qdisc show dev veth2"),
        "Check veth2"
    )

    check(
        cmd("ovs-vsctl get Bridge br0 mirrors")
        == "[]",
        "OVS mirror active"
    )

    row["before"] = quiet()

    check(
        row["before"] == 0,
        "Unexpected baseline copies"
    )

    print("Applying loss", rate, "%", flush=True)

    cmd(
        f"tc qdisc add dev veth2 root "
        f"handle 913: netem loss {rate}%"
    )

    try:
        row["on_s"] = wait_for(
            True, time.monotonic()
        )

        row["during"] = sample()

        check(
            mirror_status(),
            "Copying stopped early"
        )

    finally:
        cmd(
            "tc qdisc del dev veth2 "
            "root handle 913:"
        )

        print("Fault removed", flush=True)

    row["off_s"] = wait_for(
        False, time.monotonic()
    )

    row["after"] = quiet()

    check(
        row["during"] > 0 and row["after"] == 0,
        "Check monitor traffic"
    )


def main():
    folder = Path("results/phase9")
    folder.mkdir(parents=True, exist_ok=True)

    path = folder / time.strftime(
        "cycles-%Y%m%d-%H%M%S.csv"
    )

    print("Saving to", path)

    with path.open("x", newline="") as f:

        w = csv.DictWriter(
            f,
            "loss_pct before on_s during off_s after result".split()
        )

        w.writeheader()

        for rate in (5, 10, 20, 30, 40):

            print("=" * 45)
            print("TESTING LOSS:", rate, "%")
            print("=" * 45)

            row = dict(
                loss_pct=rate,
                result="CHECK"
            )

            try:
                cycle(rate, row)
                row["result"] = "PASS"

            finally:
                w.writerow(row)
                f.flush()
                print(row, flush=True)

    print("5 cycles passed")


if __name__ == "__main__":
    main()
