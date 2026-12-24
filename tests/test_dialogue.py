from dragonspire.dialogue import DialogueRunner
from dragonspire.state import GameState

TREE = {
    "entry": [("flag:met", "hub"), (None, "intro")],
    "nodes": {
        "intro": {"text": "Well met, stranger.", "do": ["set:met"],
                  "options": [{"text": "Hello!", "next": "hub"}]},
        "hub": {"text": "What do you need?",
                "options": [
                    {"text": "Buy ale (5 gold)", "if": "gold>=5", "do": ["gold:-5", "give:ale"],
                     "next": "hub"},
                    {"text": "Tell me about the dragon.", "next": "dragon"},
                    {"text": "Farewell.", "next": None},
                ]},
        "dragon": {"text": "Vyrmathax burns our fields!", "do": ["quest:dragon:stage=1"]},
    },
}


def choose_text(d, text):
    for i, o in enumerate(d.options()):
        if o["text"] == text:
            d.choose(i)
            return
    raise AssertionError(f"option {text!r} not offered")


def test_entry_depends_on_flags():
    st = GameState()
    assert DialogueRunner(TREE, st).node_id == "intro"
    assert st.flag("met")                     # node enter action fired
    assert DialogueRunner(TREE, st).node_id == "hub"


def test_options_filtered_by_condition():
    st = GameState()
    st.set_flag("met")
    st.gold = 3
    texts = [o["text"] for o in DialogueRunner(TREE, st).options()]
    assert "Buy ale (5 gold)" not in texts
    st.gold = 10
    texts = [o["text"] for o in DialogueRunner(TREE, st).options()]
    assert "Buy ale (5 gold)" in texts


def test_choose_runs_actions_and_advances():
    st = GameState()
    st.set_flag("met")
    st.gold = 10
    d = DialogueRunner(TREE, st)
    d.choose(0)
    assert st.gold == 5
    assert st.count("ale") == 1
    assert d.node_id == "hub" and not d.done


def test_node_without_options_gets_leave_option_and_quest_stage_set():
    st = GameState()
    st.set_flag("met")
    d = DialogueRunner(TREE, st)
    choose_text(d, "Tell me about the dragon.")
    assert d.node_id == "dragon"
    assert st.quest_stage("dragon") == 1
    opts = d.options()
    assert len(opts) == 1
    d.choose(0)
    assert d.done


def test_choose_none_next_ends_dialogue():
    st = GameState()
    st.set_flag("met")
    d = DialogueRunner(TREE, st)
    d.choose(len(d.options()) - 1)
    assert d.done


def test_story_data_is_consistent():
    from dragonspire import story
    assert story.validate(GameState) == []


def test_every_dialogue_can_be_walked_without_errors():
    from dragonspire import story
    for tid, tree in story.DIALOGUES.items():
        for nid in tree["nodes"]:
            st = GameState()
            st.gold = 500
            st.give("dragon_scale", 3)
            d = DialogueRunner(tree, st, start=nid)
            steps = 0
            while not d.done and steps < 20:
                assert isinstance(d.text, str)
                d.choose(0)
                steps += 1


def test_main_quest_progression_through_dialogue():
    from dragonspire import story
    st = GameState()
    opened = []
    st.hooks["open_gate"] = lambda arg: opened.append(True)
    d = DialogueRunner(story.DIALOGUES["aldric"], st)
    choose_text(d, "How can I help?")
    choose_text(d, "I'll see Master Wren.")
    assert st.quest_stage("main") == 2
    st.set_stage("main", 3)
    d = DialogueRunner(story.DIALOGUES["aldric"], st)
    choose_text(d, "Where do I find dragon scales?")
    choose_text(d, "I'll find them.")
    assert st.quest_stage("main") == 4
    st.give("dragon_scale", 3)
    st.set_stage("main", 5)
    d = DialogueRunner(story.DIALOGUES["bram"], st)
    d.choose(0)
    assert st.count("dragonbane") == 1 and st.count("dragon_scale") == 0
    assert st.quest_stage("main") == 6
    d = DialogueRunner(story.DIALOGUES["aldric"], st)
    choose_text(d, "Open the gate.")
    assert opened and st.quest_stage("main") == 7


def test_what_a_node_does_does_not_change_what_it_says():
    tree = {"entry": "a", "nodes": {"a": {"text": [("flag:heard", "You again."), (None, "Who are you?")], "do": ["set:heard"],
                                          "options": [{"text": "Go on.", "next": "a"}]}}}
    st = GameState()
    d = DialogueRunner(tree, st)
    assert d.text == "Who are you?"
    d.choose(0)
    assert d.text == "You again."
