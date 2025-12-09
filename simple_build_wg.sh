#!/bin/bash

# ?????????
yum install -y gcc make git

# ??WireGuard???
cd /root
mkdir -p wireguard-build
cd wireguard-build
git clone https://git.zx2c4.com/wireguard-linux-compat
git clone https://git.zx2c4.com/wireguard-tools

# ??????
cd wireguard-linux-compat
make -j$(nproc)

# ??????
make install

# ???????
cd ../wireguard-tools/src
make -j$(nproc)
make install

# ????
modprobe wireguard
lsmod | grep wireguard

echo "WireGuard???????"

