import os
import socket
import time
import select
import uuid

from anomaly_detector import AnomalyDetector
from flow_manager import enable_mirror
from flow_manager import disable_mirror
from flow_manager import mirror_status

COUNT = 500
INTERVAL = 2.0
SEND_DURATION = 1.5
PORT = 5000
RUN = uuid.uuid4().hex[:8]

def create_socket(namespace, address, port):
    original = os.open("/proc/self/ns/net", os.O_RDONLY)
    target = os.open("/var/run/netns/" + namespace,
                     os.O_RDONLY)

    try:
        os.setns(target, 0)
        sock = socket.socket(socket.AF_INET,
                             socket.SOCK_DGRAM)
        sock.bind((address, port))
        return sock
    finally:
        os.setns(original, 0)
        os.close(original)
        os.close(target)


def experiment(sender, receiver, window):

    start = time.monotonic()
    deadline = start + INTERVAL
    sent = 0
    seen = set()
    duplicates = 0
    reordered = 0
    highest = 0

    while time.monotonic() < deadline:

        now = time.monotonic()

        if sent < COUNT:
            due = start + sent * SEND_DURATION / COUNT

            if now >= due:
                seq = sent + 1
                message = f"{RUN},{window},{seq}"
                sender.sendto(message.encode(),
                              ("10.0.0.2", PORT))
                sent += 1

        if sent < COUNT:
            next_time = start + sent * SEND_DURATION / COUNT
        else:
            next_time = deadline

        wait = max(0, min(next_time, deadline)
                   - time.monotonic())

        ready, _, _ = select.select(
            [receiver], [], [], wait
        )

        if ready:
            data, peer = receiver.recvfrom(2048)

            if peer[0] != "10.0.0.1":
                continue

            try:
                run, win, number = data.decode().split(",")
                number = int(number)
                win = int(win)
            except (ValueError, UnicodeError):
                continue

            if run != RUN or win != window:
                continue

            if not 1 <= number <= sent:
                continue

            if number in seen:
                duplicates += 1
            else:
                if number < highest:
                    reordered += 1

                highest = max(highest, number)
                seen.add(number)

    return sent, len(seen), duplicates, reordered


def main():

    if not hasattr(os, "setns"):
        raise RuntimeError("Python 3.12 or newer required")

    if mirror_status():
        print("Disable the project mirror before starting")
        return

    detector = AnomalyDetector()

    sender = create_socket("ns1", "10.0.0.1", 0)
    receiver = create_socket("ns2", "10.0.0.2", PORT)

    print("=" * 72)
    print("ADAPTIVE ETHERNET MONITORING SYSTEM")
    print("ECU 1: 10.0.0.1")
    print("ECU 2: 10.0.0.2")
    print("UDP PORT: 5000")
    print("Press CTRL+C to stop")
    print("=" * 72)

    print("WIN   TX    RX   LOSS%    DUP  OOO  MIRROR  STATUS")

    window = 0

    try:
        while True:

            window += 1

            tx, rx, dup, ooo = experiment(
                sender, receiver, window
            )

            if tx != COUNT:
                print(f"TIMING WARNING | Window {window} | TX={tx}/{COUNT} RX={rx}")
                detector.bad_windows = 0
                detector.good_windows = 0
                continue

            loss = 100 * (tx - rx) / tx

            status = detector.update(
                loss, time.monotonic()
            )

            if status == "ENABLE MIRROR":
                enable_mirror()
                detector.start_time = time.monotonic()

            elif status == "DISABLE MIRROR":
                disable_mirror()

            active = mirror_status()

            if active != detector.mirroring:
                raise RuntimeError("Mirror state mismatch")

            mirror = "ON" if active else "OFF"

            print(
                f"{window:3}  {tx:4}  {rx:4}  "
                f"{loss:6.2f}  {dup:4} {ooo:4}  "
                f"{mirror:5}   {status}",
                flush=True
            )

    except KeyboardInterrupt:
        print("\nStopping monitoring")

    finally:
        sender.close()
        receiver.close()

        if mirror_status():
            disable_mirror()

        print("Controller stopped")


if __name__ == "__main__":
    main()
