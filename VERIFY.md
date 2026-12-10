# Verify this entry in five minutes

Everything below works from a clean machine with `python3` and `curl`. No account, no key, no install.

## 1. Read the live realm (10 seconds)

```bash
python3 - <<'PY'
import base64, json, urllib.request
REALM = "gno.land/r/g18dh79d88dl7cuw3lwsac46fd98rz4dlljruu33/tavern"
def render(path=""):
    data = base64.b64encode(f"{REALM}:{path}".encode()).decode()
    body = json.dumps({"jsonrpc":"2.0","id":1,"method":"abci_query",
                       "params":{"path":"vm/qrender","data":data}}).encode()
    req = urllib.request.Request("https://rpc.onyx.testnets.gno.land", body, {"Content-Type":"application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=30))["result"]["response"]
    b64 = (r.get("ResponseBase") or {}).get("Data")
    return base64.b64decode(b64).decode()
print(render()[:400]); print("--- stats ---"); print(render("stats")[:400])
PY
```

Expect: `Today is day <n>, season <n>`, `Today's word is sealed: <64 hex>`, and a stats page with `guesses placed`
and the sealed-day count. The sealed hash is the whole idea: the word is not readable from the chain.

## 2. Look at it the way a player does

- Realm home: https://gnoweb.onyx.testnets.gno.land/r/g18dh79d88dl7cuw3lwsac46fd98rz4dlljruu33/tavern
- Append `:stats`, `:season`, `:duels`, or `:<address>` to that URL for the stats page, the season ladder, the duel
  list and a player profile, for example
  https://gnoweb.onyx.testnets.gno.land/r/g18dh79d88dl7cuw3lwsac46fd98rz4dlljruu33/tavern:stats
- Front end: https://omnistuglobal.github.io/gno-daily-game/

## 3. Check one real guess on chain

```bash
python3 - <<'PY'
import json, urllib.request
H = "IoUCl5oDgMM1wDp7quDH8BPYZ0GzqJPlNFIpVxInVgc="
body = json.dumps({"jsonrpc":"2.0","id":1,"method":"tx","params":{"hash":H}}).encode()
req = urllib.request.Request("https://rpc.onyx.testnets.gno.land", body, {"Content-Type":"application/json"})
r = json.load(urllib.request.urlopen(req, timeout=30))["result"]
print("height", r["height"], "|", r["tx_result"]["ResponseBase"]["Log"])
PY
```

Expect: `height 1748084 | msg:0,success:true`. That transaction is the `Guess` call the page hands you when no
wallet is installed; the realm's `guesses placed` counter moved from 1 to 2 when it landed.

## 4. Run the tests

```bash
go install github.com/gnolang/gno/gnovm/cmd/gno@latest
cd tavern && gno test .
python3 -m pytest keeper -q        # keeper word/salt derivation and state file
```

Expect: seven passing groups in the realm (points, hashes, dice fairness, duel resolution, standings, streaks,
render) and the keeper tests green.

## 5. Check that it runs itself

The keeper is a free GitHub Actions cron (`.github/workflows/keeper.yml`, `00:20 UTC` daily) with the secrets
`KEEPER_MASTER`, `GNOKEY_ARMOR`, `GNOKEY_PASS`.

- Proven run: https://github.com/omnistuglobal/gno-daily-game/actions/runs/48457495754 - sealed days 20811-20817
  on chain in one `CommitBatch` and pushed the updated `keeper/state.json` (`committed_through: 20817`).
- The state it keeps: `cat keeper/state.json`.

## 6. Rebuild the page

```bash
python3 web/build.py     # rewrites docs/index.html from the live realm, no dependencies
```

The page is one file with the realm's answers baked in and a live re-read on load.
