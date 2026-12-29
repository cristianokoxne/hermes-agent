#!/usr/bin/env sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$ROOT"

if [ ! -f .env ]; then
  echo "Create .env from .env.example and set DOMAIN plus both authentication secrets." >&2
  exit 2
fi

if [ ! -d .runtime/camofox-browser/.git ]; then
  mkdir -p .runtime
  git -c core.autocrlf=false clone --depth 1 https://github.com/jo-inc/camofox-browser.git .runtime/camofox-browser
fi
git -C .runtime/camofox-browser fetch --depth 1 origin e5a36f5cd0332fde6597de474329a308a53a0716
git -C .runtime/camofox-browser checkout --detach --force e5a36f5cd0332fde6597de474329a308a53a0716

mkdir -p data/hermes
if [ ! -f data/hermes/config.yaml ]; then
  cp seed-config.yaml data/hermes/config.yaml
fi
if [ ! -f data/hermes/.env ]; then
  echo "Missing data/hermes/.env. Copy your Hermes API credentials there before launching." >&2
  exit 2
fi

docker compose up -d --build
echo "Agent Deck started at https://$(sed -n 's/^DOMAIN=//p' .env | head -n1)"
