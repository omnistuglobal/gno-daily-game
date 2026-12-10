#!/usr/bin/env python3
"""Keeper automation for the Gno Tavern realm. No daily human step.

  keeper.py commit N   seal the next N days not yet committed (one CommitBatch tx)
  keeper.py reveal     reveal every finished, committed, unrevealed day (permissionless Reveal)
  keeper.py status     show committed/revealed days from the chain

The secret is KEEPER_MASTER (hex). Per day: word = words[HMAC(master,"w:day") % n],
salt = HMAC(master,"s:day")[:16]. Only sha256(word:salt) goes on chain until the reveal.
Env: KEEPER_MASTER, GNOKEY_KEY (key name), GNOKEY_HOME, GNOKEY_PASS_FILE, REALM, RPC, CHAIN.
"""
import hashlib, hmac, os, re, subprocess, sys, time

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


def cmd_commit(n):
    start = today()
    hashes = ",".join(commit_hash(start + i) for i in range(n))
    tx("CommitBatch", [start, hashes])


def cmd_reveal(lookback=14):
    t = today()
    for day in range(t - lookback, t):
        w, s = word_salt(day)
        tx("Reveal", [day, w, s])  # fails harmlessly if not committed or already revealed


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else "status"
    if c == "commit":
        cmd_commit(int(sys.argv[2]) if len(sys.argv) > 2 else 7)
    elif c == "reveal":
        cmd_reveal()
    else:
        print(render())
