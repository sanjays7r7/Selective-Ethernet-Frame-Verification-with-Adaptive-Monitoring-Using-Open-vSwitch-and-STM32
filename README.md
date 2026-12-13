# Selective Ethernet Frame Verification with Adaptive Monitoring Using Open vSwitch and STM32

[AEVF Lab simulator](https://aevf-ethernet-verification-lab.tenacioushorn64.chatgpt.site/) · [Axon digital twin](https://express-mercury-dbqssbf.tmp.now/) · [Run the lab](docs/lab.md) · [Experiment screenshots](docs/evidence/README.md)

How can an automotive Ethernet test bench collect diagnostic traffic only when delivery degrades? This lab sends numbered UDP datagrams between two simulated electronic control units (ECUs). Open vSwitch normally forwards the selected stream to ECU 2 alone. When loss persists, the controller adds a copy to the monitor and removes it after recovery.

**Five recorded fault cycles passed.** At each configured loss rate from 5% to 40%, the monitor saw the selected traffic during the fault and zero copies in both surrounding samples.

> **Implementation status** — Phase 9 runs in a Linux VM with virtual ECUs. STM32 integration is planned. Both web demos simulate the system independently. The measurements below come from the VM.

## Packet path

```mermaid
flowchart LR
    A["ECU 1 · ns1<br/>10.0.0.1"] -->|"veth1 · UDP 5000"| B["Open vSwitch<br/>br0"]
    B -->|"veth2 · delivery"| C["ECU 2 · ns2<br/>10.0.0.2"]
    B -.->|"veth3 · fault copies"| D["Monitor · mon<br/>tcpdump"]
    C -.->|"Unique sequences"| E["Python controller"]
    E -->|"Install or remove rule"| B
```

The [controller](src/adaptive_flow.py) attempts 500 transmissions per two-second window. It counts each valid sequence once and reports duplicates and reordering separately. A short transmission window raises a timing warning and resets the streak counters.

| Condition | Controller action |
| --- | --- |
| Normal operation | Priority 100 forwards the selected stream to ECU 2. |
| Loss strictly above 1% for two consecutive complete windows | Install priority 200 with both ECU 2 and monitor outputs. |
| Loss strictly below 0.2% for three consecutive complete windows, with copying active for at least five seconds | Remove the priority 200 rule. |

At 500 packets, six missing sequences exceed the activation threshold. Recovery requires zero missing sequences per qualifying window. The [detector](src/anomaly_detector.py) uses these separate thresholds to avoid repeatedly switching modes near a single boundary.

## Recorded results

In the baseline run, ECU 1 sent **10**, the switch counter advanced from **20 to 30**, and ECU 2 received **10** in order. The separate OpenFlow expiry test captured **0 → 10 → 0** matching packets with a ten-packet capture limit.

| Injected loss | Before | Activation (s) | During | Recovery (s) | After | Result |
| ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| 5% | 0 | 3.90 | 948 | 7.75 | 0 | PASS |
| 10% | 0 | 3.91 | 968 | 8.85 | 0 | PASS |
| 20% | 0 | 5.00 | 980 | 11.47 | 0 | PASS |
| 30% | 0 | 4.59 | 1,174 | 6.79 | 0 | PASS |
| 40% | 0 | 5.04 | 778 | 7.29 | 0 | PASS |

[Download the CSV](results/phase9.csv) · [Review the test procedure](src/reliability.py)

Across the five recorded cycles, median activation took **4.59 seconds** and median recovery took **7.75 seconds**. The [offline results test](tests/test_lab.py) recalculates both medians from the CSV.

Before, during and after are five-second monitor packet counts. Activation and recovery measure time from fault application and removal to the observed rule change. Each row represents one trial. The configured loss affects the ECU 2 output, so monitor counts cannot be used to infer receiver loss.

![OpenFlow verification showing zero copies before, ten during and zero after rule expiry](docs/evidence/openflow.jpg)

## Try the detector

Python 3.12 or newer is sufficient for these offline checks. Run from the repository root.

```bash
python3 src/anomaly_detector.py
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

For real packet forwarding, follow the [isolated Ubuntu lab guide](docs/lab.md). It covers switch setup, the baseline check, fault injection and cleanup.

## Project team

[@sanjays7r7](https://github.com/sanjays7r7) · [@sk-srini14](https://github.com/sk-srini14) · [@vijayaragavan-k](https://github.com/vijayaragavan-k)
