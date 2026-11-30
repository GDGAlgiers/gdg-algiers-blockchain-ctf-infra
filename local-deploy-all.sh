#!/bin/bash

# Deploy All Challenges Script
# This script starts all blockchain CTF challenges using Docker Compose

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

export ORIGIN="${ORIGIN:-http://127.0.0.1}"
export SESSION_COOKIE_SECURE="${SESSION_COOKIE_SECURE:-false}"

CHALLENGES=(
    "challenge-cairo"
    "challenge-eth"
    "challenge-solana"
)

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

echo "=========================================="
echo "  Shellmates CTF Blockchain - Deploy All"
echo "=========================================="
echo ""

for challenge in "${CHALLENGES[@]}"; do
    ensure_flag_is_configured "$challenge"
    echo "🚀 Starting $challenge..."
    cd "$SCRIPT_DIR/$challenge"
    docker-compose up -d --build --force-recreate
    echo "✅ $challenge started!"
    echo ""
done

# Ports are hardcoded in this version for simplicity
# In a more dynamic version, we could read these from the docker-compose files or use environment variables.

echo "=========================================="
echo "  All challenges are now running!"
echo "=========================================="
echo ""
echo "Challenge URLs:"
echo "  - challenge-cairo:        http://127.0.0.1:48334/"
echo "  - challenge-eth:          http://127.0.0.1:48335/"
echo "  - challenge-solana:       http://127.0.0.1:48336/"
echo ""