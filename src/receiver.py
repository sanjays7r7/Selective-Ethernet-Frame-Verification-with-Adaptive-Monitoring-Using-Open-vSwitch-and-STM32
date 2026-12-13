import socket

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.bind(("10.0.0.2", 5000))
s.settimeout(60)

seen = []

print("ECU 2 Ready")

while True:
    try:
        data, peer = s.recvfrom(1024)
    except TimeoutError:
        break

    if peer[0] == "10.0.0.1" and data.isdigit():
        seen.append(int(data))
        print("RX", seen[-1])
        s.settimeout(2)

s.close()

print("Received", seen)
print("PASS" if seen == list(range(1, 11)) else "CHECK")
