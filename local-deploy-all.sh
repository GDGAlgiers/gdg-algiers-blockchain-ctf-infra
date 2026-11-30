#!/bin/bash

# Deploy all challenges for access on the local network.

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

CHALLENGES=(
    "ForgottenWallet"
    "LuckyCoin"
)

get_lan_ip() {
    local ip
    ip=$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i = 1; i <= NF; i++) if ($i == "src") {print $(i + 1); exit}}')
    if [ -z "$ip" ]; then
        ip=$(hostname -I 2>/dev/null | awk '{print $1}')
    fi
    if [ -z "$ip" ]; then
        ip="127.0.0.1"
    fi
    echo "$ip"
}

ensure_flag_is_configured() {
    local challenge="$1"
    local env_file="$SCRIPT_DIR/$challenge/.env"

    if [ -n "${FLAG:-}" ]; then
        return 0
    fi

    if [ -f "$env_file" ] && grep -Eq '^[[:space:]]*FLAG=[^[:space:]#].*' "$env_file"; then
        return 0
    fi

    echo "FLAG is not exported and $challenge/.env is missing a non-empty FLAG value." >&2
    echo "Set FLAG in your shell or create $challenge/.env from .env.example." >&2
    exit 1
}

LAN_IP="${LAN_IP:-$(get_lan_ip)}"

echo "=========================================="
echo "  GDG Algiers CTF - LAN Deployment"
echo "=========================================="
echo "LAN address: $LAN_IP"
echo ""

for challenge in "${CHALLENGES[@]}"; do
    ensure_flag_is_configured "$challenge"
    env_file="$SCRIPT_DIR/$challenge/.env"
    port=$(sed -n 's/^[[:space:]]*PUBLIC_PORT=//p' "$env_file" | head -n 1)
    if ! [[ "$port" =~ ^[0-9]+$ ]]; then
        echo "$env_file must define PUBLIC_PORT as a number." >&2
        exit 1
    fi

    echo "🚀 Starting $challenge..."
    cd "$SCRIPT_DIR/$challenge"
    PUBLIC_PORT="$port" \
        ORIGIN="http://$LAN_IP:$port" \
        SESSION_COOKIE_SECURE=false \
        BIND_ADDRESS=0.0.0.0 \
        docker-compose up -d --build --force-recreate
    echo "✅ $challenge started!"
    echo "   http://$LAN_IP:$port/"
    echo ""
done

echo "=========================================="
echo "  All challenges are now running!"
echo "=========================================="