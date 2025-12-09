#!/bin/bash
# ??WireGuard??
WG_VERSION=$(ls -d /usr/src/wireguard-* | grep -o "[0-9].*")
echo "WireGuard??: $WG_VERSION"

# ??dkms?????
cd /usr/src/wireguard-$WG_VERSION
dkms build -m wireguard -v $WG_VERSION
dkms install -m wireguard -v $WG_VERSION

# ????
modprobe wireguard
lsmod | grep wireguard

echo "????"

