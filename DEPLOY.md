# ProofTrail — deploy + submit checklist (Gnome Tavern)

Deadline: **18 Dec 2026 08:00 WIB** (01:00 UTC). Target submit: 17 Dec.
Prize reality: upfront $10,000 across 16 projects (1st $2,000, 2nd $1,000,
14× Builder Award $500), paid in GNOT; retention up to $30,000 conditional.
Winners must complete KYC before payout (deadline ~22 Dec) — owner's hands.

## Done (13 Dec 2026 night)
- [x] Toolchain: gno + gnokey v1.8.1 prebuilt binaries, sha256 verified
      against release CHECKSUMS.txt, installed in `~/.local/bin/`
      (copies + checksums in `~/workspace/tools/gno-bin/`).
- [x] gnolang/gno v1.8.1 shallow clone at `~/workspace/tools/gno-src/`
      (stdlib sources; `GNOROOT` for `gno test`).
- [x] Realm `prooftrail/` — 15/15 tests pass, `gno lint` clean (15 Dec 2026 audit).

## Owner steps (cannot be done by agent)
1. **Faucet hCaptcha**: create deployer key, claim testnet GNOT.
   ```bash
   gnokey add prooftrail        # save mnemonic privately, never share
   gnokey list                  # note the g1... address
   ```
   Then https://faucet.gno.land → paste address → network **Onyx** → claim.
2. **DoraHacks account + register** for Gnome Tavern, submit BUIDL before
   18 Dec 08:00 WIB with repo link, testnet realm link, demo video.
3. **KYC only if winner** (~21–22 Dec).

## Deploy (after faucet funds arrive)
Realm path must live under the deployer address. Update `gnomod.toml`
module to `gno.land/r/<deployer-address>/prooftrail`, then simulate first
(fee must be in `ugnot`; storage deposit 100 ugnot/byte):

```bash
cd ~/workspace/gnome-tavern/prooftrail
gnokey maketx addpkg -pkgpath "gno.land/r/<addr>/prooftrail" -pkgdir . \
  -gas-wanted <from-simulate> -gas-fee <N>ugnot -max-deposit <cap>ugnot \
  -chainid onyx-1 -remote https://rpc.latest.testnets.gno.land:443 \
  -simulate only prooftrail
# re-run without -simulate only once numbers look right; a public realm
# cannot be redeployed at the same path.
```

Note (verified 15 Dec 2026): from this VM, `gnokey` direct to
`https://rpc.latest.testnets.gno.land:443` fails TLS (Go client ignores
the egress proxy env; direct POST also fails, GET works). `deploy.sh`
therefore runs `rpc_bridge.py`, which translates gnokey POST JSON-RPC to
official Tendermint GET endpoints via the proxy — `gnokey query` through
it verified live (onyx-1). Deploy from this VM after faucet; a machine
with direct internet is only a fallback. Never share the mnemonic.
One-shot: `./deploy.sh <g1-deployer-address> prooftrail` (simulate first,
type DEPLOY to broadcast). Full package: `SUBMISSION.md`.

## Demo script (≤3 min, after deploy)
1. Open realm on gnoweb (empty leaderboard).
2. `Register("exotik")`, `HashNote("shipped ProofTrail v1","salt-rahasia-123")` (salt >= 8 chars),
   `Commit(hash)` — show note hidden.
3. Wrong-salt reveal fails; correct reveal succeeds; streak = 1.
4. Second account endorses; leaderboard updates.
