# Keeper

The realm seals each day's word ahead of time and reveals it after the day ends. Both halves run without a human:

    KEEPER_MASTER=$(cat ~/secrets/keeper_master) python3 keeper.py commit 7   # seal the next week
    KEEPER_MASTER=$(cat ~/secrets/keeper_master) python3 keeper.py reveal      # reveal finished days

`commit` is keeper-signed and idempotent through `state.json`: it seals only the days that are not sealed yet, so running it
daily never double-commits. `reveal` needs no special rights; the realm checks `sha256(word:salt)` against the stored hash, so
anyone can run it. Words and salts come from HMAC(KEEPER_MASTER, day), so no per-day secret files exist.

Daily automation: `.github/workflows/keeper.yml` (free GitHub Actions cron, 00:20 UTC). It needs the repository secrets
`KEEPER_MASTER`, `GNOKEY_RECOVER` and `GNOKEY_PASS`, and commits `keeper/state.json` back so the next run knows what is sealed.
Any always-on box works the same way with a cron entry:

    20 0 * * * cd /path/gno-daily-game/keeper && KEEPER_MASTER=$(cat ~/secrets/keeper_master) python3 keeper.py commit 7 && KEEPER_MASTER=$(cat ~/secrets/keeper_master) python3 keeper.py reveal

Offline tests for the scheduling logic: `python3 keeper/test_keeper.py`.
