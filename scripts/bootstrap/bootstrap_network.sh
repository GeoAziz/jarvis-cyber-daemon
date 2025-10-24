#!/bin/bash
set -e

echo "🌐 Bootstrapping Network for Super Jarvis..."

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
    echo "❌ Please run as root (sudo)"
    exit 1
fi

# Install WireGuard
echo "📦 Installing WireGuard..."
apt-get update
apt-get install -y wireguard

# Generate WireGuard keys
echo "🔑 Generating WireGuard keys..."
WIREGUARD_DIR="/etc/wireguard"
mkdir -p $WIREGUARD_DIR
cd $WIREGUARD_DIR
umask 077

# Generate keys for orchestrator (if they don't exist)
if [ ! -f "${WIREGUARD_DIR}/orchestrator_private.key" ]; then
    wg genkey | tee "${WIREGUARD_DIR}/orchestrator_private.key" | wg pubkey > "${WIREGUARD_DIR}/orchestrator_public.key"
fi

# Create WireGuard configuration
PRIVATE_KEY=$(cat "${WIREGUARD_DIR}/orchestrator_private.key")
cat > "${WIREGUARD_DIR}/wg0.conf" << EOF
[Interface]
Address = 10.42.0.1/24
PrivateKey = ${PRIVATE_KEY}
ListenPort = 51820

# Data Node
[Peer]
PublicKey = # To be filled by data-node
AllowedIPs = 10.42.0.2/32

# Threat Node
[Peer]
PublicKey = # To be filled by threat-node
AllowedIPs = 10.42.0.3/32

# OSINT Node
[Peer]
PublicKey = # To be filled by osint-node
AllowedIPs = 10.42.0.4/32

# Trainer Node
[Peer]
PublicKey = # To be filled by trainer-node
AllowedIPs = 10.42.0.5/32
EOF

# Set correct permissions
chmod 600 "${WIREGUARD_DIR}/wg0.conf"

# Enable IP forwarding
echo "📡 Enabling IP forwarding..."
echo "net.ipv4.ip_forward=1" > /etc/sysctl.d/99-wireguard.conf
sysctl -p /etc/sysctl.d/99-wireguard.conf

# Start WireGuard
echo "🔒 Starting WireGuard..."
systemctl enable wg-quick@wg0
systemctl start wg-quick@wg0

# Optional: Install Tailscale if requested
if [ "$INSTALL_TAILSCALE" = "true" ]; then
    echo "🦎 Installing Tailscale..."
    curl -fsSL https://tailscale.com/install.sh | sh
    echo "✨ Run 'sudo tailscale up' to connect to Tailscale network"
fi

# Print status and next steps
echo "✅ Network bootstrap complete!"
echo "📋 Next steps:"
echo "1. Share orchestrator's public key with other nodes:"
echo "   $(cat ${WIREGUARD_DIR}/orchestrator_public.key)"
echo "2. Add peer public keys to ${WIREGUARD_DIR}/wg0.conf"
echo "3. Run 'wg show' to verify connections"