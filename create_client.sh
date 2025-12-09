#!/bin/bash

# ?????????
echo "[Interface]" > /tmp/client.conf
echo "PrivateKey = $(cat /etc/wireguard/clients/client_private.key)" >> /tmp/client.conf
echo "Address = 10.0.0.2/32" >> /tmp/client.conf
echo "DNS = 8.8.8.8" >> /tmp/client.conf
echo "" >> /tmp/client.conf
echo "[Peer]" >> /tmp/client.conf
echo "PublicKey = $(cat /etc/wireguard/server_public.key)" >> /tmp/client.conf
echo "Endpoint = 165.99.43.61:51820" >> /tmp/client.conf
echo "AllowedIPs = 10.0.0.0/24" >> /tmp/client.conf
echo "PersistentKeepalive = 25" >> /tmp/client.conf

echo "??????????"
cat /tmp/client.conf
