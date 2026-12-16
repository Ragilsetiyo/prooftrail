#!/usr/bin/env bash
# ProofTrail one-shot deploy to Gno.land testnet (Onyx).
#
# Prerequisites (owner's hands, done BEFORE running this):
#   1. gnokey add prooftrail        # create deployer key, save mnemonic privately
#   2. https://faucet.gno.land      # claim testnet GNOT to that address, network Onyx
# Then:
#   ./deploy.sh <g1-deployer-address> [key-name]
#
# What it does:
#   - rewrites prooftrail/gnomod.toml module to gno.land/r/<addr>/prooftrail
#   - starts rpc_bridge.py (this VM cannot reach Onyx RPC directly from
#     gnokey; see rpc_bridge.py header) and uses it as -remote
#   - runs addpkg with -simulate only first and shows the estimate
#   - asks you to type DEPLOY before broadcasting (a realm path can never
#     be redeployed, so this is deliberately not fully automatic)
#   - verifies the realm answers a query afterwards
#
# Fees/deposit are in ugnot. Storage deposit is 100 ugnot/byte; the realm
# source is ~11.8 KB, so ~1,184,000 ugnot. MAX_DEPOSIT caps it at
# 2,000,000 ugnot. Override with env: GAS_WANTED, GAS_FEE, MAX_DEPOSIT.
set -euo pipefail
cd "$(dirname "$0")"

ADDR="${1:?usage: ./deploy.sh <g1-deployer-address> [key-name]}"
KEY="${2:-prooftrail}"
CHAINID="onyx-1"
PORT="${BRIDGE_PORT:-26657}"
REMOTE="http://127.0.0.1:${PORT}"
GNOKEY="${GNOKEY:-$HOME/.local/bin/gnokey}"
command -v "$GNOKEY" >/dev/null || GNOKEY="$(command -v gnokey)"
PKGPATH="gno.land/r/${ADDR}/prooftrail"
MAX_DEPOSIT="${MAX_DEPOSIT:-2000000ugnot}"
GAS_WANTED="${GAS_WANTED:-0}"          # 0 = let gnokey estimate from simulation
GAS_FEE="${GAS_FEE:-1000000ugnot}"     # upper bound; simulation refines it

case "$ADDR" in
  g1*) ;;
  *) echo "address must be a g1... deployer address" >&2; exit 1 ;;
esac

# Point the module at the deployer-owned path (required by addpkg).
sed -i.bak "s|^module = .*|module = \"${PKGPATH}\"|" prooftrail/gnomod.toml
rm -f prooftrail/gnomod.toml.bak
echo "module: $(grep '^module' prooftrail/gnomod.toml)"

# Start the RPC bridge if nothing is listening on the port yet.
BRIDGE_PID=""
if ! curl -s -m 3 "http://127.0.0.1:${PORT}/abci_info" >/dev/null 2>&1; then
  python3 rpc_bridge.py "$PORT" >/tmp/prooftrail-bridge.log 2>&1 &
  BRIDGE_PID=$!
  trap '[ -n "$BRIDGE_PID" ] && kill "$BRIDGE_PID" 2>/dev/null || true' EXIT
  sleep 2
fi
echo "chain check:"
curl -s -m 10 "http://127.0.0.1:${PORT}/status" \
  | python3 -c "import json,sys; d=json.load(sys.stdin)['result']; print(' ', d['node_info']['network'], 'height', d['sync_info']['latest_block_height'])"
echo "deployer account (must show a GNOT balance from the faucet):"
"$GNOKEY" query -remote "$REMOTE" "auth/accounts/${ADDR}" </dev/null || true

COMMON=(-pkgpath "$PKGPATH" -pkgdir ./prooftrail
        -gas-wanted "$GAS_WANTED" -gas-fee "$GAS_FEE"
        -max-deposit "$MAX_DEPOSIT"
        -chainid "$CHAINID" -remote "$REMOTE")

echo
echo "== SIMULATE ONLY (no broadcast) =="
"$GNOKEY" maketx addpkg "${COMMON[@]}" -simulate only "$KEY"

echo
echo "Simulation above must look sane (gas + deposit within faucet balance)."
printf 'Type DEPLOY to broadcast %s for real: ' "$PKGPATH"
read -r CONFIRM
[ "$CONFIRM" = "DEPLOY" ] || { echo "aborted, nothing broadcast"; exit 0; }

echo "== BROADCAST =="
"$GNOKEY" maketx addpkg "${COMMON[@]}" -simulate test "$KEY"

echo
echo "== VERIFY =="
"$GNOKEY" query -remote "$REMOTE" "vm/qrender" -data "${PKGPATH}" </dev/null || \
  echo "(qrender check inconclusive; open the realm on gnoweb to confirm)"
echo "Realm: ${PKGPATH}"
echo "Next: record a <=3 min demo (SUBMISSION.md), then submit the BUIDL."
