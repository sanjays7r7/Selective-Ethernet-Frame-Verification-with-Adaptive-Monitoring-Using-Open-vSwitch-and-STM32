#!/bin/bash
set -euo pipefail

echo "========================================"
echo "ETHERNET VERIFICATION NETWORK SETUP"
echo "========================================"

if [ "$EUID" -ne 0 ]; then
    echo "Run this script using sudo"
    exit 1
fi

echo "[1] Checking Open vSwitch"

systemctl start openvswitch-switch
ovs-vsctl --may-exist add-br br0
ip link set br0 up

echo "[2] Creating virtual ECUs"

for ns in ns1 ns2 mon
do
    if ! ip netns list | awk '{print $1}' | grep -qx "$ns"
    then
        ip netns add "$ns"
    fi
    ip -n "$ns" link set lo up
done

echo "[3] Connecting Ethernet interfaces"

setup_ecu() {
    local ns=$1
    local port=$2
    local address=$3
    local peer="${port}-ns"

    if ! ip link show "$port" >/dev/null 2>&1
    then
        ip link add "$port" type veth peer name "$peer" netns "$ns"
    fi

    ip -n "$ns" link show "$peer" >/dev/null

    ip link set "$port" up
    ip -n "$ns" link set "$peer" up

    ip -n "$ns" addr replace "$address/24" dev "$peer"

    ovs-vsctl --may-exist add-port br0 "$port"

    echo "$ns connected with IP $address"
}

setup_ecu ns1 veth1 10.0.0.1
setup_ecu ns2 veth2 10.0.0.2
setup_ecu mon veth3 10.0.0.3

echo "[4] Checking switch ports"

for port in veth1 veth2 veth3
do
    for attempt in {1..15}
    do
        number=$(ovs-vsctl get Interface "$port" ofport)
        if [[ "$number" =~ ^[1-9][0-9]*$ ]]
        then
            break
        fi
        sleep 1
    done

    if ! [[ "$number" =~ ^[1-9][0-9]*$ ]]
    then
        echo "ERROR: $port is not ready"
        exit 1
    fi

    echo "$port OpenFlow port: $number"
done

echo "[5] Restoring selected UDP flow"

p1=$(ovs-vsctl get Interface veth1 ofport)

ovs-ofctl add-flow br0 "priority=100,in_port=$p1,udp,nw_src=10.0.0.1,nw_dst=10.0.0.2,tp_dst=5000,actions=output:veth2"

echo "[6] Checking connectivity"

if ip netns exec ns1 ping -c 4 -W 2 10.0.0.2
then
    echo "ECU COMMUNICATION SUCCESSFUL"
else
    echo "ECU COMMUNICATION FAILED"
    exit 1
fi

echo "[7] Checking mirror configuration"

ovs-vsctl get Bridge br0 mirrors

echo "========================================"
echo "NETWORK SETUP COMPLETED"
echo "========================================"
