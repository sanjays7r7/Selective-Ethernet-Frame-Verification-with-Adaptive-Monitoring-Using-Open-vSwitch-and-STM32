import socket
import time

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.bind(("10.0.0.1", 0))

print("ECU 1 Transmitter Started")

for n in range(1, 11):
    s.sendto(str(n).encode(), ("10.0.0.2", 5000))
    print("TX", n)
    time.sleep(0.2)

print("Transmission Completed")

s.close()
