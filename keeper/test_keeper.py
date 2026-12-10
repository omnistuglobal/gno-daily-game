"""Offline tests for the keeper's scheduling logic (no chain calls). Run: python3 keeper/test_keeper.py"""
import os, sys, tempfile, json
sys.path.insert(0, os.path.dirname(__file__))
os.environ["KEEPER_MASTER"] = "ab" * 32
import keeper

def test_plan_first_run():
    start, days = keeper.plan_commit(7, t=100, st={"committed_through": 0})
    assert start == 100 and days == list(range(100, 107))

def test_plan_next_day_is_noop():
    start, days = keeper.plan_commit(7, t=101, st={"committed_through": 107})  # 101..107 all sealed
    assert days == []

def test_plan_one_day_gap():
    start, days = keeper.plan_commit(7, t=101, st={"committed_through": 106})
    assert days == [107]

def test_plan_tops_up_when_low():
    start, days = keeper.plan_commit(7, t=101, st={"committed_through": 103})
    assert days == [104, 105, 106, 107]

def test_word_salt_is_deterministic_and_in_wordlist():
    w, s = keeper.word_salt(20797)
    assert (w, s) == keeper.word_salt(20797)
    assert w in keeper.WORDS and len(s) == 16
    assert len(keeper.commit_hash(20797)) == 64
    assert keeper.word_salt(20798) != (w, s)

def test_state_roundtrip():
    p = keeper.STATE
    keeper.STATE = os.path.join(tempfile.mkdtemp(), "state.json")
    keeper.save_state({"committed_through": 5})
    assert keeper.load_state()["committed_through"] == 5
    assert keeper.load_state.__call__ is not None
    keeper.STATE = p

if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("ok", n)
