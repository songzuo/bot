#!/bin/bash

echo "=== ????WireGuard ==="

# ?????????????
cat > /etc/wireguard/wg0.conf << 'WGCONF'
[Interface]
Address = 10.0.0.1/24
ListenPort = 51820
PrivateKey = $(cat /etc/wireguard/server_private.key)

[Peer]
PublicKey = $(cat /etc/wireguard/clients/client_public.key)
AllowedIPs = 10.0.0.2/32
WGCONF

# ????
chmod 600 /etc/wireguard/wg0.conf

# ??IP??
echo "net.ipv4.ip_forward=1" > /etc/sysctl.d/99-wireguard.conf
sysctl -p /etc/sysctl.d/99-wireguard.conf

# ????
echo "=== WireGuard?????? ==="
cat /etc/wireguard/wg0.conf
echo "=== ???? ==="
