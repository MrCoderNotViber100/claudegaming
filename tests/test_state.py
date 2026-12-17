from dragonspire.state import GameState


def test_conditions():
    st = GameState()
    st.gold = 12
    st.give("scale", 2)
    st.set_stage("dragon", 2)
    assert st.check("gold>=12") and not st.check("gold>=13")
    assert st.check("item:scale>=2") and not st.check("item:scale>=3")
    assert st.check("quest:dragon=2") and st.check("quest:dragon>=1")
    assert st.check("!quest:dragon>=3")
    assert st.check(["gold>=1", "item:scale>=1"])
    assert not st.check("flag:nope") and st.check("!flag:nope")


def test_actions():
    st = GameState()
    st.do("gold:+30")
    st.do("give:potion:2")
    st.do("take:potion")
    st.do("set:door_open")
    st.do("quest:pages:stage=1")
    assert st.gold == 30
    assert st.count("potion") == 1
    assert st.flag("door_open")
    assert st.quest_stage("pages") == 1


def test_hooks_receive_custom_actions():
    st = GameState()
    seen = []
    st.hooks["open_gate"] = lambda arg: seen.append(("gate", arg))
    st.do("open_gate")
    st.do("open_gate:north")
    assert seen == [("gate", None), ("gate", "north")]


def test_round_trip_dict():
    st = GameState()
    st.gold = 7
    st.give("ale", 3)
    st.set_flag("met_wren")
    st.set_stage("dragon", 4)
    st2 = GameState.from_dict(st.to_dict())
    assert st2.gold == 7 and st2.count("ale") == 3
    assert st2.flag("met_wren") and st2.quest_stage("dragon") == 4
