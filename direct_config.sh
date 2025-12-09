#!/bin/bash

# ????????????????????????
echo "=== ????WireGuard ==="

# ??cat?????????????????
echo "[Interface]" > /etc/wireguard/wg0.conf
echo "Address = 10.0.0.1/24" >> /etc/wireguard/wg0.conf
echo "ListenPort = 51820" >> /etc/wireguard/wg0.conf
echo "PrivateKey = $(cat /etc/wireguard/server_private.key)" >> /etc/wireguard/wg0.conf
echo "" >> /etc/wireguard/wg0.conf
echo "[Peer]" >> /etc/wireguard/wg0.conf
echo "PublicKey = $(cat /etc/wireguard/clients/client_public.key)" >> /etc/wireguard/wg0.conf
echo "AllowedIPs = 10.0.0.2/32" >> /etc/wireguard/wg0.conf

# ????
chmod 600 /etc/wireguard/wg0.conf

# ??IP??
echo "net.ipv4.ip_forward=1" > /etc/sysctl.d/99-wireguard.conf
sysctl -p /etc/sysctl.d/99-wireguard.conf

# ????
echo "=== ??????????? ==="
cat /etc/wireguard/wg0.conf
