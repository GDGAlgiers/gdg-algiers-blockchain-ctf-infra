# GDG Algiers Blockchain CTF Infrastructure

Docker infrastructure for the GDG Algiers CTF blockchain CTF. The repository
currently contains an Ethereum challenge and a shared launcher UI based on the
Paradigm CTF infrastructure. The launcher UI follows the GDG Algiers CTF visual
identity (near-black base, signal-red accents, angular display typography);
see `gdg_algiers_ctf_visual_identity.md`.

## Repository layout

- `challenge-eth/` - Ethereum challenge image, Compose configuration, contract,
  and deployment code.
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

Open [http://127.0.0.1:48335/](http://127.0.0.1:48335/). The Compose
configuration binds the launcher to loopback only.

Stop it with:

```sh
docker-compose down
```

Keep real flags out of Git. The `.env` file is ignored and
`.env.example` contains only a placeholder.

## Public deployment

For a public deployment, terminate TLS with a reverse proxy and forward the
public HTTPS origin to the local launcher:

```env
PUBLIC_PORT=48335
FLAG=replace-with-the-real-ethereum-flag
ORIGIN=https://eth.ctf.example.com
SESSION_COOKIE_SECURE=true
CHALLENGE_NAME=Ethereum Challenge
```

The launcher must remain bound to `127.0.0.1:48335`; do not expose port `48335`
directly to the Internet. See [DEPLOY.md](./DEPLOY.md) for the reverse-proxy
and firewall guidance.

The root `deploy-all.sh`, `local-deploy-all.sh`, and `stop-all.sh` scripts
currently enumerate Cairo and Solana challenge directories as well. Those
directories are not present in this checkout, so use the `challenge-eth`
Compose commands above for the runnable configuration.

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
