# GDG Algiers Blockchain CTF Infrastructure

Docker infrastructure for the GDG Algiers CTF blockchain CTF. The repository
contains Ethereum challenges and a shared launcher UI based on the
Paradigm CTF infrastructure. The launcher UI follows the GDG Algiers CTF visual
identity (near-black base, signal-red accents, angular display typography);
see `gdg_algiers_ctf_visual_identity.md`.

## Repository layout

- `challenge-eth/`, `ForgottenWallet/`, and `LuckyCoin/` - Ethereum challenge
  images, Compose configurations, contracts, and deployment code.
- `challenge-base/` - shared base image.
- `images/challenge/` - shared blockchain launcher and frontend.
- `images/build.sh` - builds the base image and the Ethereum launcher image.

## Prerequisites

- Docker and Docker Compose
- `pnpm` for rebuilding the frontend
- A Docker registry login if publishing images

## Build the images

Build the frontend first, then build the shared base and Ethereum images:

```sh
(cd images/challenge/src/ui && pnpm install --frozen-lockfile && pnpm build)
(cd images && ./build.sh)
```

The build produces:

- `gcr.io/paradigmxyz/ctf/base:latest`
- `dimasmaualana/eth:latest`

`challenge-eth/Dockerfile` uses the Ethereum image, copies the challenge
deployment files and Solidity contract, installs its Python dependencies, and
compiles the contract.

## Run the Ethereum challenge locally

Create the challenge environment file:

```sh
cp challenge-eth/.env.example challenge-eth/.env
```

For a local HTTP deployment, edit `challenge-eth/.env` and set:

```env
PUBLIC_PORT=48335
FLAG=replace-with-a-random-secret-flag
ORIGIN=http://127.0.0.1:48335
SESSION_COOKIE_SECURE=false
CHALLENGE_NAME=Ethereum Challenge
```

Start the launcher:

```sh
cd challenge-eth
docker-compose up --build
```

Open [http://127.0.0.1:48335/](http://127.0.0.1:48335/).

Stop it with:

```sh
docker-compose down
```

Keep real flags out of Git. The `.env` file is ignored and
`.env.example` contains only a placeholder.

## Access from the same Wi-Fi

Copy each challenge's `.env.example` to `.env` and configure its flag. The
examples use different ports: Ethereum `48335`,
LuckyCoin `48336`, and ForgottenWallet `48337`.

Run all three with:

```sh
./local-deploy-all.sh
```

The script detects the host's LAN IP, configures each challenge's `ORIGIN` for
that address, starts the launchers, and prints their URLs. Set `LAN_IP` if
automatic detection selects the wrong network interface. Open those URLs from
another device on the same Wi-Fi; allow the ports through the host firewall if
needed. This exposes the challenges to the local network only if your
router/firewall does not forward these ports to the Internet. Do not use this
HTTP setup on an untrusted network.

## Public deployment

For a public deployment, terminate TLS with a reverse proxy and forward the
public HTTPS origin to the launcher. Set `BIND_ADDRESS=127.0.0.1` in each
challenge's `.env` so the launcher is not directly reachable on other
interfaces:

```env
PUBLIC_PORT=48335
FLAG=replace-with-the-real-ethereum-flag
ORIGIN=https://eth.ctf.example.com
SESSION_COOKIE_SECURE=true
CHALLENGE_NAME=Ethereum Challenge
```

Do not expose launcher ports directly to the Internet. See [DEPLOY.md](./DEPLOY.md)
for the reverse-proxy and firewall guidance.

`deploy-all.sh` uses loopback binding for HTTPS reverse-proxy deployments;
`local-deploy-all.sh` binds to all interfaces for same-Wi-Fi access.

## Web interface

![Web Interface](image.png)

The footer credits [Lyes Boudjabout](https://github.com/0xkryvon).

## Recommended exploit tools

- [Foundry](https://github.com/foundry-rs/foundry) - Ethereum development
  toolkit.
- [web3.py](https://web3py.readthedocs.io/) - Python Ethereum client used by
  the challenge deployment.

## Docker images

- [dimasmaualana/eth](https://hub.docker.com/r/dimasmaualana/eth)
- [dimasmaualana/cairo](https://hub.docker.com/r/dimasmaualana/cairo)
- [dimasmaualana/solana](https://hub.docker.com/r/dimasmaualana/solana)
