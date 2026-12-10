# Gno Daily Tavern Word

A daily 5-letter word puzzle that lives fully on-chain on [Gno.land](https://gno.land). Guess, get Wordle-style feedback, build a streak, climb the leaderboard. Built for the Gnome Tavern hackathon.

**Live (Onyx testnet, chain `onyx-1`):** `gno.land/r/g18dh79d88dl7cuw3lwsac46fd98rz4dlljruu33/wordle`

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
