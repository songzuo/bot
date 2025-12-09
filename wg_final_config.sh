#!/bin/bash

echo "=== ????WireGuard ==="

# ??????
SERVER_PRIV=
CLIENT_PUB=

# ??????????
cat > /tmp/wg_config.txt << WGEOF
[Interface]
Address = 10.0.0.1/24
ListenPort = 51820
PrivateKey = 

[Peer]
PublicKey = 
AllowedIPs = 10.0.0.2/32
WGEOF

# ???????
cp /tmp/wg_config.txt /etc/wireguard/wg0.conf
chmod 600 /etc/wireguard/wg0.conf

# ??IP??
echo "net.ipv4.ip_forward=1" > /etc/sysctl.d/99-wireguard.conf
sysctl -p /etc/sysctl.d/99-wireguard.conf

# ????
echo "=== ??????????? ==="
cat /etc/wireguard/wg0.conf
