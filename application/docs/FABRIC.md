# Fabric custody lab · 2.4

## Windows demo

Use Docker Desktop with Linux x86-64 containers, Python 3 and internet access. Stop any previous demo using port 8000. Extract the entire project into a fresh directory and run `.\START-FABRIC.ps1` in PowerShell. Keep .env private. The launcher uses a dedicated fc24lab Compose project. To stop and preserve both databases use

```
docker compose -p fc24lab -f docker-compose.yml -f docker-compose.fabric.yml down
```

1. Open http://127.0.0.1:8000 and sign in as officer@forensicchain.invalid with FC2_DEMO_SEED_PASSWORD from .env.
2. Register new synthetic evidence in CASE-DEMO-001 with the lab expert and judicial reviewer as members. Allow the worker to confirm registration. Imported SYN22 and SYN26 histories lack prior ledger entries and are excluded from this exercise.
3. Request custody transfer to expert@forensicchain.invalid. Accept in a separate browser session as that expert. The officer retains custody until confirmation. Refresh after the worker runs.
4. Sign in as judicial@forensicchain.invalid with the same demo password. Open Fabric explorer, search the transaction ID and select Verify evidence history. This is a case-scoped explorer of application events. Verification checks the local hash chain, receipts and latest head against three peers. It does not audit unrelated blocks or establish physical authenticity.
5. If a receipt stays pending, inspect the worker and fabric-gateway logs with the same Compose prefix and the logs command. Preserve both volumes. Restore connectivity and reconcile any conflicts before proceeding. Never mark a transfer committed by hand.

## Trust boundaries

Fabric 2.5.12 runs three TLS peers and a single Raft orderer on one host. Fabric CA 1.5.15 enrolls service clients at setup. PoliceMSP and LabMSP submit custody checkpoints. JudiciaryMSP provides query access. The application authenticates individuals and maps roles to shared organization certificates. All three organizations approve fc2_anchors on fc2channel. Two organizations must endorse. The application requires matching reads from all three, so a missing peer can delay confirmation. A bounded read retry after successful commit tolerates short replication delays. A failed read cannot authorize a transfer.

Only opaque IDs, sequence, event digests, transfer binding, stage and transaction metadata go on chain. Originals stay off chain. This isolated lab shares one administrative boundary, stores signing keys in its private volume and uses private HTTP and loopback chaincode connections. Keep it isolated with synthetic data. Independent operators, per-user signing, protected keys, redundant ordering and encrypted service links remain deployment work. The separate Supabase launcher does not connect to this local network.

## Reproduce the native test

Use Linux x86-64 with Node 24, Go 1.26.7, curl, Python 3.12 and an activated virtual environment. Run from the extracted directory as a non-root user.

```bash
pip install -r requirements-test.txt PyYAML
bash blockchain/native/install.sh "$HOME/fc24-tools"
export PATH="$HOME/fc24-tools/bin:$PATH"
bash blockchain/test-network.sh
```

The script creates temporary private state, exercises a transfer, checks replay and conflicting digest handling, measures registration commits and reopens the ledger to compare the accepted ID. Keep the printed network directory private. To add browser checks install Playwright and Chromium and export FC24_PREVIEW to an absolute PNG path.

The measured environment blocked interface enumeration. For those runs only, we applied blockchain/native/loopback.patch to the v2.5.12 Fabric source using patch -p1, built ./cmd/peer with go build -mod=vendor -buildvcs=false and exported FC24_PEER_BIN pointing to that executable. The change skips discovery for explicitly configured loopback addresses with automatic detection disabled. Default installation uses stock binaries. The Windows Docker launcher was not executed here.
