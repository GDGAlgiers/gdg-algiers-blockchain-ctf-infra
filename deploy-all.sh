#!/bin/bash

# Deploy All Challenges Script
# This script starts all blockchain CTF challenges using Docker Compose

set -e

: "${FLAG:?FLAG must be set before deployment}"
: "${ORIGIN:?ORIGIN must be set to the HTTPS public origin before deployment}"
case "$ORIGIN" in
    https://*) ;;
    *) echo "ORIGIN must use HTTPS" >&2; exit 1 ;;
esac

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

CHALLENGES=(
    "challenge-eth"
    "ForgottenWallet"
    "LuckyCoin"
)

# Get external IP address
# Try multiple methods to get the external/public IP
get_external_ip() {
    # Try to get public IP from external service
    local ip=$(curl -s --connect-timeout 5 ifconfig.me 2>/dev/null || \
               curl -s --connect-timeout 5 icanhazip.com 2>/dev/null || \
               curl -s --connect-timeout 5 ipinfo.io/ip 2>/dev/null)
    
    # If no public IP, try to get the main interface IP
    if [ -z "$ip" ]; then
        ip=$(hostname -I 2>/dev/null | awk '{print $1}')
    fi
    
    # Fallback to localhost
    if [ -z "$ip" ]; then
        ip="127.0.0.1"
    fi
    
    echo "$ip"
}

EXTERNAL_IP=$(get_external_ip)

echo "==========================================="
echo "  GDG Algiers CTF Blockchain - Deploy All"
echo "==========================================="
echo ""
echo "🌐 Detected External IP: $EXTERNAL_IP"
echo ""

for challenge in "${CHALLENGES[@]}"; do
    echo "🚀 Starting $challenge..."
    cd "$SCRIPT_DIR/$challenge"
    BIND_ADDRESS=127.0.0.1 docker-compose up -d --build --force-recreate
    echo "✅ $challenge started!"
    echo ""
done

echo "=========================================="
echo "  All challenges are now running!"
echo "=========================================="
echo ""
echo "Challenge URLs (serve these through an HTTPS reverse proxy):"
echo "  - challenge-eth:          $ORIGIN:48335/"
echo "  - ForgottenWallet:        $ORIGIN:48337/"
echo "  - LuckyCoin:              $ORIGIN:48336/"
echo ""
echo "⚠️  Launcher ports bind to loopback only; configure an HTTPS reverse proxy before exposing them."
echo ""