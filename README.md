# Sealed Tavern

A daily 5-letter word puzzle that lives fully on-chain on [Gno.land](https://gno.land). Guess, get Wordle-style feedback, build a streak, climb the leaderboard. Built for the Gnome Tavern hackathon.

**Live (Onyx testnet, chain `onyx-1`):** `gno.land/r/g18dh79d88dl7cuw3lwsac46fd98rz4dlljruu33/wordle`

The deployed realm's own on-chain heading still reads "Gno Tavern", the old working title: the heading is a string inside the realm code, so changing it means a realm redeploy, and the deployed realm is left as it is. Nothing here is affiliated with, run by, or endorsed by Gno.land; the name follows the hackathon rule against using the "Gno" prefix.

## How it works
- `wordle/score.gno`: pure scoring function (G green, Y yellow, . absent), handles repeated letters correctly.
- `wordle/wordle.gno`: the realm. Day index comes from block time. `Guess(word)` stores your attempts, `Render(path)` serves a gnoweb page (leaderboard, per-player board with emoji tiles).
- Rules: 6 attempts per day, one solve per day, streak continues when you win on consecutive days.
- All code is original. The Gno repo's examples were read for API patterns only (its licence is AGPL-style).

## Play from the CLI
```
gnokey maketx call -pkgpath gno.land/r/g18dh79d88dl7cuw3lwsac46fd98rz4dlljruu33/wordle \
  -func Guess -args crane -gas-fee 1000000ugnot -gas-wanted 5000000 -broadcast \
  -chainid onyx-1 -remote https://rpc.onyx.testnets.gno.land:443 <your-key>
```
Free testnet GNOT: https://faucet.gno.land

## Develop and test
```
go install github.com/gnolang/gno/gnovm/cmd/gno@latest
gno test -v ./wordle
```

## Known limits (honest)
- The word list is in the source, so the answer is readable on chain. A commit-reveal admin flow is the planned fix (issue tracker).
- Testnet only.

## Licence
Apache-2.0.

## Sealed mode (commit-reveal): `sealed2`
The answer is not in the source or in state while a day is open. The keeper commits `sha256(word:salt)` for a day, players guess, and after the day ends the keeper reveals word and salt. The realm verifies the hash, scores every guess and updates streaks. Nobody can change the answer after committing or read it early.

Live on Onyx testnet: `gno.land/r/g18dh79d88dl7cuw3lwsac46fd98rz4dlljruu33/sealed2` (day 20797 committed, one guess placed; reveal after 05:30 IST on Dec 11).
Source: `sealed/`. Tests: `cd sealed && gno test .`

## Sealed Tavern (`tavern/`): the full game
Live: `gno.land/r/g18dh79d88dl7cuw3lwsac46fd98rz4dlljruu33/tavern` (Onyx testnet).
- **Sealed daily word**: `CommitBatch` seals many days ahead; `Guess` stores guesses; **anyone** can `Reveal(day, word, salt)` after the day, the realm checks the hash. Scoring, streaks and stats update at reveal.
- **Dice Duels**: both players commit `sha256(secret)`, reveal, and the dice come from `sha256(secretA:secretB:id)`. No one can steer the roll. `ClaimTimeout` stops stalling.
- **Seasons**: 7-day seasons. Word solve 6..1 points by guesses, duel win 3, draw 1. Standings per season and a previous-season list.
- **Pages** via `Render`: home, `:season`, `:stats` (solve histogram, longest streak, totals), `:duels`, `:<address>` profile.
- **Keeper automation** (`keeper/keeper.py`): derives each day's word and salt from one secret (HMAC), commits a week or more ahead in one tx, and reveals finished days. No daily human step; it is a cron job.
- **Tests**: `cd tavern && gno test .` (points, seasons, hashes, dice fairness, duel resolution, standings, streaks, render pages).
- Verified live: 14 days committed, a guess placed, one full duel (rolls 5-1) resolved on chain.

## Verify it yourself
- `VERIFY.md` - five commands that check the live realm, one real guess transaction, the tests and the keeper run.
- `ARCHITECTURE.md` - state model, the commit/guess/reveal sequence, dice fairness, trust boundaries, and which test protects which invariant.

## Front end (`web/`)

`python3 web/build.py` queries the live realm over the public RPC and writes a single self-contained `docs/index.html`:
today's sealed hash and day, the season ladder, the stats page with a solve histogram, and the duels list. No dependencies,
no framework, no build step. The baked numbers are a snapshot stamped with its fetch time; the page also re-reads the realm
over the public RPC when it loads, so the day, season and sealed hash are current when the chain answers.

**You can play from the page.** With the [Adena](https://adena.app) wallet extension installed, the page connects to it and
sends `Guess(word)` to the realm as a `/vm.m_call` transaction, signed in the wallet. Without Adena, the page says so plainly
and gives two ways to play the same word: a deep link to the realm in gnoweb, and the exact `gnokey maketx call` command with
a copy button. The wallet path and the command path both end in the same on-chain `Guess` call; a guess placed with the
command is visible on the page on its next load. That is how the path was verified here: no Adena extension was available in
the test browser, so the proof is a real transaction
(`IoUCl5oDgMM1wDp7quDH8BPYZ0GzqJPlNFIpVxInVgc=`, height 1748084) rather than a click in the page.

GitHub Pages serves it from `main` and the `/docs` folder. It reads the Onyx testnet realm, not mainnet.
