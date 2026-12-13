# Running the Ethernet lab

Use a disposable Ubuntu 24.04 VM with a clean network configuration and a snapshot. The scripts require root and assume exclusive use of bridge `br0`, namespaces `ns1`, `ns2`, `mon`, ports `veth1` through `veth3` and the subnet `10.0.0.0/24`. They change forwarding and deliberately introduce packet loss. Stop if these names or addresses are already in use.

## 1. Configure the switch

From the repository root, install the Ubuntu packages and create the virtual network. Python 3.12 provides the namespace API used by the controller.

```bash
sudo apt update
sudo apt install python3 openvswitch-switch iproute2 iputils-ping tcpdump
sudo bash network/setup_network.sh
sudo ovs-ofctl dump-flows br0
sudo ovs-vsctl get Bridge br0 mirrors
```

Check that ping succeeds, the priority 100 UDP rule directs traffic to veth2 and the mirror list is empty. Port numbers may appear in place of names. Use `sudo ovs-ofctl show br0` to map them. The normal switching path handles ARP and ping.

## 2. Verify ten packets

```bash
sudo python3 src/verify.py
```

The receiver starts first. The sender transmits sequence numbers 1 through 10. A pass requires the ordered receive list and the OpenFlow counter delta to agree with the sent list. Stop this test before starting the continuous controller because both bind UDP port 5000.

## 3. Start continuous traffic

In terminal A, run the following and leave it active. Wait for several complete windows with TX and RX both at 500 and copying off.

```bash
sudo python3 src/adaptive_flow.py
```

If timing warnings recur, check VM scheduling and CPU load. The controller discards incomplete windows. A sequence is valid only for the current run, window and sender. Loss is calculated as 100 × (sent − unique received) / sent.

## 4. Exercise the rule and run the sweep

In terminal B, start in the same repository directory. With the controller running in terminal A, run the expiry test. It uses cookie `0x9010`, a 15-second hard timeout and a ten-packet capture limit. Expect 0 → 10 → 0.

```bash
sudo python3 src/test_openflow.py
```

Next, stop terminal A with Ctrl+C. The manager test explicitly changes cookie `0x9011`, which the controller normally owns. Use an independent traffic source for this check. In terminal A, start a receiver and sender together using the earlier controller with a clean link. This controller watches the OVS mirror list and leaves the OpenFlow test rule alone.

```bash
sudo python3 src/adaptive_controller.py
```

In terminal B, run the manager test and check for PASS.

```bash
sudo python3 src/flow_manager.py test
```

Stop the earlier controller with Ctrl+C. Restart `sudo python3 src/adaptive_flow.py` in terminal A. Wait for stable complete windows, then run the sweep in terminal B.

```bash
sudo python3 src/reliability.py
```

The sweep requires the adaptive controller. It adds a temporary netem queue on veth2 for each loss level and samples the selected stream on veth3-ns. It checks that baseline traffic continues, copying activates and the monitor falls quiet after recovery. See `results/phase9/cycles-*.csv` for new measurements. Compare these with the [recorded run](../results/phase9.csv). VM scheduling and the fault's position within a window affect timings.

## 5. Finish or recover

Allow the sweep to finish before stopping terminal A with Ctrl+C. Inspect the state.

```bash
sudo python3 src/flow_manager.py status
sudo tc qdisc show dev veth2
sudo ovs-ofctl dump-flows br0
```

The expected final state is copying OFF with no netem queue. If interrupted, remove only the lab queue when the listing shows `netem 913:` using `sudo tc qdisc del dev veth2 root handle 913:`. With the controller stopped, use `sudo python3 src/flow_manager.py off` if its copy rule remains. Restore the VM snapshot to remove the lab topology.

## Implementation notes

The Python and shell files were reconstructed from the development conversation. The final setup uses explicit forwarding, the manager uses an exact cookie mask for deletion, and the baseline checker resolves the ingress port dynamically. The earlier port-mirroring implementation (`adaptive_controller.py`, `ovs_manager.py`) and its timing diagnostic are retained for comparison. Run only one controller at a time. Port mirroring can include unrelated traffic on the selected ingress port.

The STM32 stage remains a hardware integration task. It requires an Ethernet-capable board, a physical monitor connection and validation against the same sequence stream. No firmware or physical-board measurements are included.
