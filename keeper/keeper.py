#!/usr/bin/env python3
"""Keeper automation for the Sealed Tavern realm. No daily human step.

  keeper.py commit N   seal the next N days not yet committed (one CommitBatch tx)
  keeper.py reveal     reveal every finished, committed, unrevealed day (permissionless Reveal)
  keeper.py status     show committed/revealed days from the chain

The secret is KEEPER_MASTER (hex). Per day: word = words[HMAC(master,"w:day") % n],
salt = HMAC(master,"s:day")[:16]. Only sha256(word:salt) goes on chain until the reveal.
Env: KEEPER_MASTER, GNOKEY_KEY (key name), GNOKEY_HOME, GNOKEY_PASS_FILE, REALM, RPC, CHAIN.
"""
import hashlib, hmac, json, os, re, subprocess, sys, time

REALM = os.environ.get("REALM", "gno.land/r/g18dh79d88dl7cuw3lwsac46fd98rz4dlljruu33/tavern")
RPC = os.environ.get("RPC", "https://rpc.onyx.testnets.gno.land:443")
CHAIN = os.environ.get("CHAIN", "onyx-1")
KEY = os.environ.get("GNOKEY_KEY", "omnistu-test")
HOME = os.environ.get("GNOKEY_HOME", os.path.expanduser("~/gnokeys/home"))
PASSF = os.environ.get("GNOKEY_PASS_FILE", os.path.expanduser("~/gnokeys/pass"))
WORDS = open(os.path.join(os.path.dirname(__file__), "words.txt")).read().split()


def master():
    return bytes.fromhex(os.environ["KEEPER_MASTER"])


def word_salt(day):
    w = WORDS[int.from_bytes(hmac.new(master(), f"w:{day}".encode(), "sha256").digest()[:8], "big") % len(WORDS)]
    s = hmac.new(master(), f"s:{day}".encode(), "sha256").hexdigest()[:16]
    return w, s


def commit_hash(day):
    w, s = word_salt(day)
    return hashlib.sha256(f"{w}:{s}".encode()).hexdigest()


def today():
    return int(time.time()) // 86400


def tx(func, args):
    cmd = ["gnokey", "maketx", "call", "-pkgpath", REALM, "-func", func]
    for a in args:
        cmd += ["-args", str(a)]
    cmd += ["-gas-fee", "1000000ugnot", "-gas-wanted", "20000000", "-broadcast", "-chainid", CHAIN,
            "-remote", RPC, "-home", HOME, "-insecure-password-stdin", KEY]
    r = subprocess.run(cmd, input=open(PASSF).read(), capture_output=True, text=True)
    out = r.stdout + r.stderr
    ok = "OK!" in out
    print(func, args[:1], "OK" if ok else "FAIL: " + out.strip().splitlines()[-1][:200])
    return ok


def render(path=""):
    r = subprocess.run(["gnokey", "query", "vm/qrender", "-data", f"{REALM}:{path}", "-remote", RPC], capture_output=True, text=True)
    return r.stdout


def committed_days():
    return {int(m) for m in re.findall(r"day (\d+):", render())}  # revealed answers on home page


STATE = os.path.join(os.path.dirname(__file__), "state.json")


def load_state():
    try:
        return json.load(open(STATE))
    except Exception:
        return {"committed_from": 0, "committed_through": 0}


def save_state(st):
    json.dump(st, open(STATE, "w"), indent=1, sort_keys=True)


def plan_commit(n, t=None, st=None):
    """Days that still need sealing: from max(today, committed_through+1) to today+n-1. Returns (start, days)."""
    t = today() if t is None else t
    st = load_state() if st is None else st
    start = max(t, int(st.get("committed_through", 0)) + 1)
    end = t + n - 1
    return start, list(range(start, end + 1))


def cmd_commit(n):
    st = load_state()
    start, days = plan_commit(n, st=st)
    if not days:
        print("commit: nothing to do, sealed through", st.get("committed_through"))
        return
    hashes = ",".join(commit_hash(d) for d in days)
    if tx("CommitBatch", [start, hashes]):
        if not st.get("committed_from"):
            st["committed_from"] = days[0]
        st["committed_through"] = days[-1]
        save_state(st)


def cmd_reveal(lookback=14):
    """Reveal finished days that were actually sealed. Only days at or after committed_from can be revealed."""
    t = today()
    first = int(load_state().get("committed_from") or 0)
    start = max(t - lookback, first or t - 3, 0)
    if start >= t:
        print("reveal: nothing sealed yet, skipping")
        return
    for day in range(start, t):
        w, s = word_salt(day)
        tx("Reveal", [day, w, s])  # fails harmlessly if not committed or already revealed


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else "status"
    if c == "commit":
        cmd_commit(int(sys.argv[2]) if len(sys.argv) > 2 else 7)
    elif c == "reveal":
        cmd_reveal()
    elif c == "plan":
        print(plan_commit(int(sys.argv[2]) if len(sys.argv) > 2 else 7))
    else:
        print(render())
