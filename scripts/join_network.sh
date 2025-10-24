#!/bin/bash
set -e

# Node types and their IPs
declare -A NODE_IPS=(
    ["data-node"]="10.42.0.2"
    ["threat-node"]="10.42.0.3"
    ["osint-node"]="10.42.0.4"
    ["trainer-node"]="10.42.0.5"
)

# Orchestrator details
ORCHESTRATOR_IP="10.42.0.1"
ORCHESTRATOR_PORT="51820"
ORCHESTRATOR_PUBKEY="i6gN8FS/h23SCuLcbFhhu3YWoR4b0qr6olKPMNySdWw="

echo "🔒 Super Jarvis Node VPN Setup"
echo "------------------------------"

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
    echo "❌ Please run as root (sudo)"
    exit 1
fi

# Get node type
echo "📝 Available node types:"
for node in "${!NODE_IPS[@]}"; do
    echo "  - $node (${NODE_IPS[$node]})"
done

read -p "Enter your node type: " NODE_TYPE

if [[ -z "${NODE_IPS[$NODE_TYPE]}" ]]; then
    echo "❌ Invalid node type"
    exit 1
fi

NODE_IP="${NODE_IPS[$NODE_TYPE]}"

# Install WireGuard
echo "📦 Installing WireGuard..."
apt-get update
apt-get install -y wireguard

# Generate keys
echo "🔑 Generating WireGuard keys..."
umask 077
wg genkey | tee /etc/wireguard/private.key | wg pubkey > /etc/wireguard/public.key

# Create config
echo "⚙️ Creating WireGuard configuration..."
cat > /etc/wireguard/wg0.conf << EOF
[Interface]
PrivateKey = $(cat /etc/wireguard/private.key)
Address = ${NODE_IP}/24

[Peer]
PublicKey = ${ORCHESTRATOR_PUBKEY}
Endpoint = ${ORCHESTRATOR_IP}:${ORCHESTRATOR_PORT}
AllowedIPs = 10.42.0.0/24
PersistentKeepalive = 25
EOF

chmod 600 /etc/wireguard/wg0.conf

# Enable and start WireGuard
echo "🚀 Starting WireGuard..."
systemctl enable wg-quick@wg0
systemctl start wg-quick@wg0

echo "✅ Setup complete!"
echo "📋 Your node's public key (send to orchestrator):"
cat /etc/wireguard/public.key
echo
echo "To verify connection:"
echo "ping ${ORCHESTRATOR_IP}"