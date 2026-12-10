# Architecture: how Sealed Tavern is put together

Three parts, one source of truth. The realm on chain owns all game state; the keeper only seals and reveals; the
web page only reads and asks the wallet to sign.

```
        GitHub Actions (daily, free tier)                a browser
        keeper/keeper.py                                 docs/index.html
        HMAC secret -> word+salt                         reads the realm over public RPC
                |                                        signs Guess() with Adena, or
                | CommitBatch / Reveal                   hands you the gnokey command
                v                                                |
        +---------------------------------------------------------+
        |  .../tavern  on Onyx testnet (chain onyx-1)             |
        |  commits[day]  entries[day:player]  answers[day]        |
        |  players[addr]  duels[]  seasonPts[]                    |
        +---------------------------------------------------------+
```

## State model

| key | type | written by | meaning |
| --- | --- | --- | --- |
| `commits[day]` | string | `Commit`/`CommitBatch`, keeper only | `sha256(word:salt)`, hex, for that day |
| `answers[day]` | string | `Reveal`, anyone | the word, only after the day is over |
| `entries[day:player]` | `*Entry` | `Guess` | that player's guesses for that day, and the scored patterns after reveal |
| `byDay[day]` | []address | `Guess` | who played, so `Reveal` can settle every entry in one pass |
| `players[addr]` | `*Player` | `settleSolve`, duels | wins, streak, best streak, last win day, solve histogram by attempt count |
| `duels[]` | []*Duel | duel calls | two commits, two secrets, both rolls, winner |
| `seasonPts["season:addr"]` | int | `settleSolve`, `finishDuel` | season ladder |

Everything is plain Gno maps and slices; there is no admin object and no pause switch.

## The daily word: commit, guess, reveal

1. **Commit (keeper, any day before it starts).** `CommitBatch(startDay, "hash1,hash2,...")` writes `commits[day]`
   for consecutive days. The keeper derives the word from `HMAC(master, day)` and the salt from `HMAC(master, "salt:"+day)`,
   so a whole week of answers comes from one secret and one transaction. The realm rejects a hash that is not 64 hex
   chars, a day already committed, and a day that is already over.
2. **Guess (player, during the day).** `Guess(word)` lowercases, requires five letters a-z, requires a commit for
   today, and appends to that player's entry. Six attempts maximum. The realm stores the guess but **cannot score it
   yet**, because it does not have the answer. So no response reveals anything before the reveal.
3. **Reveal (anyone, after the day ends).** `Reveal(day, word, salt)` recomputes `sha256(word:salt)` and compares it
   with `commits[day]`. A mismatch panics. On a match it stores the word and scores every entry for that day:
   `Score(guess, word)` returns the Wordle-style `G/Y/.` pattern, a solve settles streak and season points, and a
   player who solved in `k` guesses earns `7-k` points.

**Invariants.** (a) The answer is not in state before the reveal, so no transaction ordering, front-running or
read of the realm can expose it. (b) Only the hash decides a reveal, so the reveal needs no privileged caller: the
keeper is convenient, not trusted. (c) A player's guesses are fixed before the word is known, so a score cannot be
manufactured afterwards. (d) One entry per player per day, six attempts, no re-entry.

## Dice Duels: commit-reveal between two players

1. A opens with `OpenDuel(sha256(secretA))`, which returns the duel id.
2. B joins with `JoinDuel(id, sha256(secretB))`, which stamps the day B joined.
3. Both reveal their secrets. Rolls come from `sha256(secretA:secretB:id)`, split into two dice (1-6 each), so the
   outcome depends on both secrets and the id and on nothing else.
4. If one side goes quiet, `ClaimTimeout(id)` resolves the duel in the other side's favour after the timeout day.

**Why it is fair.** Before both reveals, each side has committed to a value it cannot change; the roll is a function
of both values, so neither can steer it alone. Choosing your secret after seeing the other's is impossible because
the other secret only appears against a commit. A draw is possible and scored as a draw.

## Seasons

`SeasonOf(day) = day / 7`. Season points: a solve is `7 - attempts` (6 down to 1), a duel win is 3, a draw is 1.
`standings(season)` sorts by points then address, and the previous season stays readable on `:season`.

## Trust boundaries

| actor | can do | cannot do |
| --- | --- | --- |
| keeper key (`g18dh7..uu33`) | commit future hashes | change a committed hash, reveal early, score a player |
| any player | guess, open/join/reveal a duel, claim a timeout | see the word early, guess twice for a day, score themselves |
| anyone at all | call `Reveal` for a finished day | reveal a day that is still open |
| the web page | read the realm, ask the wallet to sign | hold keys, write state by itself |

The one trusted actor is the keeper: it knows each word when it seals it, and a leaked key would let someone seal a
word they know. The reveal check still stops a fake answer from ever scoring, so the damage is limited to word choice.

## Tests map

`cd tavern && gno test .` runs seven groups in `tavern/tavern_test.gno`:

| test | invariant it protects |
| --- | --- |
| `TestPointsAndSeason` | points 6..1, season boundaries |
| `TestHashes` | `sha256(word:salt)` matches the keeper's derivation, wrong salt fails |
| `TestRollsDeterministicAndFair` | same inputs give the same rolls; 600 rolls stay in 1-6 and hit every face |
| `TestDuelResolution` | winner, draw and timeout paths |
| `TestSeasonStandingsOrder` | ladder order and tie-break |
| `TestSettleSolveStreak` | streak continues only on consecutive days, best streak kept |
| `TestRenderPages` | home, `:season`, `:stats`, `:duels`, profile render without panic |

`keeper/test_keeper.py` covers the keeper's word and salt derivation and its state file, so a re-run never
double-commits a day.

## Known limits

- Onyx **testnet** only. No mainnet deployment and no token.
- One keeper key, described above.
- The page can place a guess only with the Adena extension; without it the page offers gnoweb and the `gnokey`
  command instead (see `VERIFY.md`).
- The word list lives in the keeper, not in the realm, so future answers cannot be read from the chain; a keeper
  operator could know them, which is exactly what the commit is for.
