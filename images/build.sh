#!/bin/bash

set -e

(cd challenge-base && docker build --network=host . -t gcr.io/paradigmxyz/ctf/base:latest)
# echo "building cairo"
# (cd challenge && docker build --network=host . -f Dockerfile.cairo -t dimasmaualana/cairo:latest)
echo "building eth"
(cd challenge && docker build --network=host . -f Dockerfile.eth -t dimasmaualana/eth:latest)
# echo "building solana"
# (cd challenge && docker build --network=host . -f Dockerfile.solana -t dimasmaualana/solana:latest)
