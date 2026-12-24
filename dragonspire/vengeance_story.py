"""People and words of Dragon's Vengeance.  Tells the game who stands where; draws nothing.

A year after the first game.  Four winters ago the wardens of Eldmoor carried an egg out of
Vyrmathax' nest.  He was not hunting, he was looking for his child, and the hero killed him
for it.  Now his elder daughter has come to do to Eldmoor what Eldmoor did to her.
"""

from __future__ import annotations

from .story import CAST, N, O

NORTH, SOUTH, EAST, WEST = -1.57, 1.57, 0.0, 3.14
CAST_BY_ID = {c[0]: c for c in CAST}

# ------------------------------------------------------------------- the quest
SOUL_NAMES = {"greta": "Greta", "finn": "Finn", "monk": "Brother Anselm", "tomas": "Old Tomas", "nell": "Nell",
              "rosalind": "Rosalind"}
# what keeps each of them up there: what they shout before and after it is seen to, what they answer when one simply
# wants to take them along, and what E would do and why
RESCUES = {
    "greta": {"call": "Up here, on the tavern! I'm not walking through THAT!", "ready": "Is it out? Is it really out?",
              "no": "Through the fire? Put it out first!", "why": "Greta will not walk through fire", "how": "Put out what burns on her roof"},
    "finn": {"call": "My lute! It's on the next roof! I'm not leaving without it!", "ready": "Is that my lute? You beauty!",
             "no": "Leave me. Save the lute. No, wait - save both!", "why": "Finn will not come without his lute",
             "how": "It lies on the next roof, to the west"},
    "monk": {"call": "They can't hear us on the farms! Come and take the other rope!", "ready": "They heard! Now I'd like to live, please!",
             "why": "Ring the bell with Brother Anselm", "hurry": "Before she gets here"},
    "tomas": {"call": "Here! On the library! I'm eighty-one! I don't climb!", "ready": "Here! On the library! I'm eighty-one! I don't climb!",
              "why": "Take Old Tomas on your back", "how": "It takes both hands. No running", "ouch": "Old Tomas: \"I felt that in teeth I no longer have.\"",
              "story": ("Old Tomas: \"Look at her. She's circling.\"", "Old Tomas: \"They only circle when they are looking for something.\"",
                        "Old Tomas: \"I had a book about it. It was on the shelf above the fire.\"")},
    "nell": {"call": "The bakery's alight and I'm on top of it!", "ready": "It's moving! The roof is MOVING!", "hurry": "Now!",
             "fallen": "In here! Inside! I'm all right! I think I'm all right!"},
    "rosalind": {"call": "I can't climb, but I can jump! The hay cart! Push it under me!", "ready": "", "no": "Not down there! Bring me the cart!",
                 "why": "Rosalind will not climb. She will jump", "how": "Push the hay cart below her, on the street side",
                 "leap": "Mind yourself!"}}
SOUL_THANKS = {"greta": "Greta: \"Never mind the roof. Roofs I can buy.\"",
               "finn": "Finn: \"I'm putting you in every verse. Every single one.\"",
               "monk": "Brother Anselm: \"They heard. God forgive me, so did she.\"",
               "tomas": "Old Tomas: \"Put me by the door. I want to see what she does when she finds nothing.\"",
               "nell": "Nell: \"Has anybody seen the little ones? Has anybody seen Pip?\"",
               "rosalind": "Rosalind: \"I sewed Pip a kite for the feast. Red, so that everyone would see it.\""}

# --------------------------------------------------------------------- places
# id -> where they stand and what they do.  ``talk`` names a conversation in TALK.
FOLK_NIGHT = {
    "hilde": dict(at=(61.6, 83.0), job="point", face=NORTH, talk="hilde_night",
                  barks=("Buckets! Move!", "Off the glowing ground! That's where it lands!", "Get them down from there!")),
    "aldric": dict(at=(64.0, 57.4), job="gaze", face=NORTH, talk="aldric_night", barks=("What does she want?", "Not again...")),
    "maeve": dict(at=(42.5, 84.0), job="guard", face=EAST, talk="maeve_night", barks=("In here! Under the stone!", "This way!")),
    "bram": dict(at=(62.4, 72.6), gait="fetch", path=[(62.4, 73.0), (55.6, 72.4), (55.6, 70.2), (55.6, 72.4)],
                 barks=("My forge!", "More water!")),
    "guard_e": dict(at=(117.6, 75.2), gait="fetch", path=[(117.6, 75.4), (124.4, 84.4), (117.6, 75.4)],
                    barks=("Mind your heads!", "It's caught the inn!")),
    "guard_s": dict(at=(66.0, 73.0), gait="fetch", path=[(66.0, 73.2), (72.4, 76.4), (66.0, 73.2)], barks=("Pass it along!",)),
    "townsman": dict(at=(59.4, 75.0), gait="flee", path=[(59.4, 75.0), (52.6, 77.4), (59.4, 75.0)], barks=("Run!",)),
    "woman": dict(at=(80.6, 76.0), gait="flee", path=[(81.0, 76.0), (81.0, 60.0), (81.0, 76.0)],
                  barks=("The stars are falling!", "My house!")),
    "mirela": dict(at=(59.4, 66.4), job="cower", face=SOUTH, talk="mirela_night"),
    "tobin": dict(at=(119.0, 71.0), job="cower", face=WEST, barks=("Is it him? He's dead! You killed him!",)),
}
REFUGE = (43.0, 86.4)                       # in front of the chapel, where Maeve has opened the doors

FOLK_QUIET = {
    "aldric": dict(at=(64.0, 74.6), job="gaze", face=NORTH, talk="aldric"),
    "bram": dict(at=(56.2, 67.6), job="hammer", talk="bram"),
    "maeve": dict(at=(58.6, 77.6), job="pray", face=SOUTH, talk="maeve"),
    "greta": dict(at=(71.0, 77.4), job="stir", face=WEST, talk="greta"),
    "mirela": dict(at=(60.6, 66.7), job="idle", face=SOUTH, talk="mirela"),
    "tomas": dict(at=(61.2, 81.0), job="read", face=SOUTH, talk="tomas"),
    "granny": dict(at=(66.6, 78.0), job="sit", face=WEST, talk="granny"),
    "finn": dict(at=(68.0, 81.0), job="sit", face=WEST, talk="finn"),
    "wren": dict(at=(82.6, 57.4), job="idle", face=WEST, talk="wren"),
    "rosalind": dict(at=(70.4, 73.6), job="sit", face=SOUTH, talk="rosalind"),
    "nell": dict(at=(72.6, 79.4), job="knead", face=WEST, talk="nell"),
    "hilde": dict(at=(84.4, 45.4), job="guard", face=SOUTH, talk="hilde"),
    "monk": dict(at=(56.8, 79.6), job="pray", face=EAST, barks=("They all came down. All of them.",)),
    "guard_s": dict(at=(62.4, 90.0), job="sit", face=NORTH, barks=("Two hours of buckets. I can't feel my arms.",)),
    "guard_n": dict(at=(86.8, 46.0), job="guard", face=SOUTH, barks=("She went up the pass. With the boy.",)),
    "townsman": dict(at=(58.0, 83.6), job="sit", face=EAST, barks=("Kill it. Kill it and be done.",)),
    "woman": dict(at=(59.6, 84.2), job="sit", face=NORTH, barks=("We danced on him. On her father. We burned him in straw.",)),
    "tobin": dict(at=(66.0, 85.0), job="sit", face=NORTH, barks=("Pip's only small.",)),
    "washer": dict(at=(69.5, 57.5), gait="fetch", path=[(69.5, 57.5), (80.0, 57.5), (69.5, 57.5), (58.0, 57.5)],
                   barks=("The keep's still smoking.",)),
}

FOLK_AFTER = {
    "pip": dict(at=(68.0, 79.0), job="gaze", face=NORTH, talk="pip_after"),
    "aldric": dict(at=(64.0, 76.0), job="idle", face=SOUTH, talk="aldric_after"),
    "bram": dict(at=(56.2, 67.6), job="hammer", talk="bram_after"),
    "maeve": dict(at=(40.5, 83.4), job="pray", face=SOUTH, talk="maeve_after"),
    "greta": dict(at=(71.4, 77.4), job="stir", face=WEST, talk="greta_after"),
    "mirela": dict(at=(60.6, 66.7), job="idle", face=SOUTH, talk="mirela_after"),
    "tomas": dict(at=(61.2, 81.0), job="read", face=SOUTH, talk="tomas_after"),
    "granny": dict(at=(66.6, 78.0), job="sit", face=WEST, talk="granny_after"),
    "finn": dict(at=(68.0, 82.0), job="strum", face=WEST, talk="finn_after"),
    "wren": dict(at=(80.0, 66.0), job="idle", face=WEST, talk="wren_after"),
    "hilde": dict(at=(84.4, 45.4), job="guard", face=SOUTH, talk="hilde_after"),
    "monk": dict(at=(42.4, 84.4), job="pray", face=SOUTH), "nell": dict(at=(72.6, 79.4), job="knead", face=WEST),
    "rosalind": dict(at=(70.4, 73.6), job="sit", face=SOUTH),
    "guard_s": dict(at=(62.4, 90.6), job="guard", face=SOUTH), "guard_n": dict(at=(86.8, 46.0), job="guard", face=SOUTH),
    "townsman": dict(at=(57.6, 73.0), job="saw", face=EAST), "tobin": dict(at=(75.6, 77.6), job="hammer", face=NORTH),
    "carp1": dict(at=(53.8, 71.6), job="hammer", face=WEST), "carp2": dict(at=(63.0, 60.0), job="saw", face=NORTH),
    "washer": dict(at=(69.5, 57.5), gait="fetch", path=[(69.5, 57.5), (80.0, 57.5), (69.5, 57.5), (58.0, 57.5)]),
}
# What the wardens scratched under their roofs, coming down with the egg: whoever goes up reads it backwards.
MARKS = (
    "\"The last roof. We have agreed what we saw up there. We saw nothing.\"",
    "\"Hob hums to it, under the roofs, and it keeps still for him. He has a boy at home.\"",
    "\"It knocks. Nobody had told us that it would knock.\"",
    "\"He will not be back for days, my lord said. Why are we running, then?\"",
    "\"It is warm. A small grey one sat in the rocks the whole time. She thinks we will put it back.\"",
)

# ... and where one ending finds them and the other does not
FOLK_AFTER_BY = {
    "mercy": {
        "nell": dict(at=(70.4, 79.6), job="cheer", face=WEST), "rosalind": dict(at=(66.4, 75.2), job="dance", face=SOUTH),
        "townsman": dict(at=(62.2, 77.4), job="drink", face=EAST), "woman": dict(at=(63.6, 78.6), job="clap", face=NORTH),
        "tobin": dict(at=(66.4, 73.6), job="dance", face=WEST)},
    "vengeance": {
        "aldric": dict(at=(57.5, 49.1), z=0.3, job="sit", face=WEST, talk="aldric_after"),
        "pip": dict(at=(75.4, 84.4), job="sit", face=NORTH, talk="pip_after"),
        "finn": dict(at=(68.0, 82.0), job="sit", face=WEST, talk="finn_after"),
        "greta": dict(at=(71.4, 77.4), job="sweep", face=WEST, talk="greta_after"),
        "monk": dict(at=(56.8, 79.6), job="pray", face=EAST)},
}

BARKS_AFTER = {
    "mercy": ("The little one looked right at me!", "I've stopped dreaming about it.", "They went north. Both of them.",
              "Nobody's burning any straw this year.", "Pip says it winked."),
    "vengeance": ("Well. It's finished, then.", "Did you hear something? In the keep?", "Nobody felt like singing.",
                  "I thought I'd feel better.", "At least the boy's home."),
}

# ------------------------------------------------------------- conversations
TALK: dict[str, dict] = {}


def _say(key: str, *nodes, **more) -> None:
    """A conversation that starts at the first of its nodes."""
    TALK[key] = {"entry": more.get("entry", nodes[0][0]), "nodes": dict(nodes)}


_say("hilde_night", ("a", N(
    "Six people on six roofs and stairs burning under every one of them. My guards climb like cupboards. You don't. "
    "Get them down. When the ground glows, get off it - that's where she'll burn next. A roof over your head will do.", [
        O("How do I put out a fire?", "b"), O("Who is she?", "c"), O("On my way.", None)])),
     ("b", N("There's a bucket on your belt now. Fill it at the well, the fountain, or any of the rain butts we put on the "
             "roofs last summer. And don't come down hard, or you'll arrive with an empty bucket and wet boots.",
             [O("On my way.", None)])),
     ("c", N("Smaller than the old one. Faster. And the old one never screamed like that.", [O("On my way.", None)])))
_say("aldric_night", ("a", N(
    "Every roof in Eldmoor, and she has circled the keep four times without touching it. Four times. He did that too. "
    "The first winter.", [O("What do you mean?", "b"), O("Get inside, my lord.", None)])),
     ("b", N("Nothing. Nothing I can say while people are burning. Go. Please. Come to me when they are safe.",
             leave="I will.")))
_say("maeve_night", ("a", N(
    "In, in, everyone in. The chapel is all stone, and it has stood through worse singing than hers. Let me see those hands.",
    [O("Can you patch me up?", "b"), O("Look after them, Sister.", None)])),
     ("b", N("Hold still. There. You are mostly bruises, and you were mostly bruises last year.", do=["heal"],
             leave="Thank you, Sister.")))
_say("mirela_night", ("a", N(
    "They told me it was over! They told me there was only ever the one!", [
        O("Who told you?", "b"), O("Stay under the arch.", None)])),
     ("b", N("The man who wanted to sell me an egg.", leave="...")))

# the quiet hour -------------------------------------------------------------
_say("aldric", ("a", N(
    [("flag:heard_aldric", "Still here? So am I. It is what I am best at, it seems."),
     (None, "You will want to shout at me. Please do. I have been waiting four winters for somebody to.")], [
        O("Why did you take it?", "why", once="aldric_why"), O("Why did you keep it?", "keep", once="aldric_keep"),
        O("If I just showed it to her?", "show", once="aldric_show"),
        O("What do you want me to do up there?", "want", once="aldric_want"), O("Later.", None)], do=["set:heard_aldric"])),
     ("why", N("The harvest had failed. A dragon's egg buys grain for a whole valley. The wardens knew a nest, and he was away. "
               "I said yes. It took about as long as it takes to say.", next="a")),
     ("keep", N("Because it was warm. I meant to sell it. Then I meant to take it back. Then he had burned a farm with people in "
                "it, and I could not find the words for why. So I put it by my own fire. It has slept well. I have not.",
                next="a")),
     ("show", N("We did that. The second winter I had it held up on the wall, so that he would come within reach of the ballistae. And he "
                "came, so carefully. ... She will have watched, from the rocks. If she sees an egg and a blade together, she will not think "
                "what you would like her to think.", next="a")),
     ("want", N("Bring Pip home. About the rest I have no right to want anything. I sent twelve men up that mountain, and two "
                "came back, and even then I did not say it. I let you go up after them. This time you go up knowing.", next="a")))
_say("bram", ("a", N(
    [("flag:keen", "She's as sharp as I can make her. The rest is you."),
     (None, "She burned my forge. I found the anvil by falling over it. Give me the sword.")], [
        O("Here.", "edge", if_="!flag:keen"), O("Would you kill her?", "kill"), O("I have to go.", None)])),
     ("edge", N("There. An edge you could shave a dragon with. One good stroke at the neck, when she's down, and nobody "
                "has to do this again.", do=["set:keen", "notice:Dragonbane is sharper than ever"], next="a")),
     ("kill", N("Yes. And I'd make the nails for the box, and I'd make them properly. ... And if there is a third one? "
                "Then I sharpen it again. That's what I'm for. Ask me if I like it.", next="a")))
_say("maeve", ("a", N(
    [("flag:heard_maeve", "The burns will keep. Is it your hands or your head?"),
     (None, "Nobody died. Write that on something. Sit, you're dripping.")], [
        O("Can you see to my wounds?", "heal"), O("What does the book say about this?", "book"), O("Goodbye, Sister.", None)],
    do=["set:heard_maeve"])),
     ("heal", N("There. And this goes on your face and hands: fire will like you a little less.", do=["heal", "set:salved"],
                next="a")),
     ("book", N("The book has four words for justice, and three of them are revenge with better handwriting. I have never "
                "been sure which one the fourth is. I think it is the one that costs you something.", next="a")))
_say("greta", ("a", N(
    [("flag:fed", "Eat it on the way. Don't feed it to the egg."),
     (None, "Sit. No, sit. You can't forgive anybody on an empty stomach, and you can't kill anybody on one either.")], [
        O("Thank you, Greta.", "food", if_="!flag:fed"), O("I'm sorry about the tavern.", "roof"), O("I should go.", None)])),
     ("food", N("Bread, and two of Maeve's bottles. You can pay me when I have a till.", do=["set:fed", "give:bread:2", "give:tonic:2"],
                next="a")),
     ("roof", N("I had his claw marks on that roof, you know. From four winters back. I charged people to look at them. "
                "Seems a strange thing to have done, tonight.", next="a")))
_say("mirela", ("a", N(
    [("flag:cloaked", "Slowly, in that cloak. It only works on somebody who isn't running."),
     (None, "I'll say it before Aldric does. I came to this town to buy that egg.")], [
        O("And?", "buy", if_="!flag:cloaked"), O("What is it worth?", "worth"), O("Good night, Mirela.", None)])),
     ("buy", N("And when I got here there was a dragon on the hill, and nobody would admit there had ever been an egg. So I sold "
               "you people salve instead. Take this. Grey wool, from the hills. Dragons hunt by edges, and this hasn't any.",
               do=["set:cloaked", "notice:Mirela's grey cloak: she takes longer to notice you"], next="a")),
     ("worth", N("Four hundred crowns, unhatched. I looked it up again tonight, to see whether the number had changed. It "
                 "hasn't. It just doesn't look like a number any more.", next="a")))
_say("tomas", ("a", N(
    "I have the right page, for once. *Of young dragons, their tempers.* You will find this useful.", [
        O("How do I bring her down?", "charge", once="tomas_charge"), O("Would she have known him?", "know", once="tomas_know"),
        O("Thank you, Tomas.", None)])),
     ("charge", N("The old one kept his distance. The young ones charge. And a charging dragon cannot turn - so do not stand in "
                  "front of nothing. Stand in front of a tower. She will not look past you. Then step aside.", next="a")),
     ("know", N("They stay with the father for ten years. She was there, you know. The day you went up. They hide in the rocks "
                "when they are told to.", next="a")))
_say("granny", ("a", N(
    [("flag:heard_granny", "Hold it lower. Against the ribs. That's it."),
     (None, "I said it, didn't I? *Dragons sleep on what they love best.* Everybody heard gold.")], [
        O("You knew?", "knew"), O("What do I do with it?", "egg"), O("Good night, Granny.", None)], do=["set:heard_granny"])),
     ("knew", N("I'm old, dear, not magic. I knew he flew round that keep every night for a week before he ever burned a barn. "
                "I've lost a child. I know what looking looks like.", next="a")),
     ("egg", N("Keep it warm and keep it close, and don't you run with it. It'll knock, now and then. They do that near the "
               "end. She will hear it. So would you.", next="a")))
_say("finn", ("a", N(
    [("flag:heard_finn", "Forty-two verses. I've crossed out thirty."),
     (None, "I've been trying to find a rhyme for *father* all night. There's *rather*. That's all there is.")], [
        O("Sing it anyway.", "sing"), O("What will you call her?", "name"), O("See you, Finn.", None)], do=["set:heard_finn"])),
     ("sing", N("\"The hero climbed the mountain and the hero struck the blow...\" You see? It doesn't say who was watching. "
                "It never occurred to me that somebody was watching.", do=["play_song"], next="a")),
     ("name", N("Cindrath. It's in Tomas's book, in the margin, in some warden's hand: *the small grey one.* They saw her. "
                "When they took it. They saw her and they wrote it down.", next="a")))
_say("wren", ("a", N(
    "You came down off those roofs six times tonight and went back up six times. I have nothing left to teach you about "
    "that. The pass is another matter.", [
        O("Teach me about the pass.", "pass"), O("I could just run it.", "run"), O("Wish me luck.", None)])),
     ("pass", N("Look at the ground, not the sky. Where the light is, she is looking. Go when it has gone by. The wardens "
                "left stone shelters on the road; get under one before the egg knocks, because then she comes.", next="a")),
     ("run", N("With that in your arms? You could not run if I set fire to you. And tonight somebody might.", next="a")))
_say("rosalind", ("a", N(
    "It was my kite. I made it red so that everyone would see him.", [O("I'll bring him back.", "b"), O("...", None)])),
     ("b", N("She's got a child of ours and we've got a child of theirs. I keep turning it round, and it's the same cloth on "
             "both sides.", leave="I know.")))
_say("nell", ("a", N(
    "He steals a bun every morning. I put one on the sill for him, so he can steal it. Bring him home, would you? "
    "I've already put it out.", leave="I will.")))
_say("hilde", ("a", N(
    [("flag:heard_hilde", "Well?"),
     (None, "Four of mine can't hold a bucket for the burns. I want her dead, and I won't dress it up. But I'm captain of a "
            "gate, not captain of you.")], [
        O("What's up there?", "road"), O("What would you do, with the sword?", "do"), O("Open it. I'm ready.", "go"),
        O("Not yet.", None)], do=["set:heard_hilde"])),
     ("road", N("The Ashen Pass. She's flying up and down it, looking. The old wardens' shelters still stand - five of them, "
                "stone roofs. She can't see through those. The towers in the crater stand too, but she burned the ballistae. "
                "She remembers what they were for.", next="a")),
     ("do", N("Last year I'd have told you before you finished asking. ... Bring the boy down. Whatever else you do, I'll "
              "say it was right, to anyone who asks. That's what I can give you.", next="a")),
     ("go", N("Then go quietly. And, runner - it's knocking. Did you know it's knocking?", do=["tale:depart"], leave="I know.")))

# in the crater --------------------------------------------------------------
CANNOT_RISE = ("She tries to rise, and one wing will not answer. She stops trying.",
               "From the last shelter on the road, very faintly, something knocks.",
               (("flag:waited", "She has heard it too. She is listening again, the way she did when you let her."),
                ("flag:struck", "She has heard it too. This time there is nothing she can do about it."),
                (None, "She has heard it too. It is the first time that she has not been looking at you.")))
# what comes back to who listened: (the conversation in which it was said, the words); None is always there
MEMORIES = {
    "egg": ((None, "It is warm, and heavier than it looks."), ("granny", "Granny:  \"Hold it lower. Against the ribs. That's it.\""),
            ("rosalind", "Rosalind:  \"It's the same cloth on both sides.\""), ("tomas", "Old Tomas:  \"They hide in the rocks when they are told to.\""),
            ("maeve", "Sister Maeve:  \"I think it is the one that costs you something.\""),
            ("aldric", "Lord Aldric:  \"It took about as long as it takes to say.\""),
            ("nell", "Nell:  \"I've already put it out.\""),
            (None, "She could kill you with it in your arms. She has every reason that you would have.")),
    "blade": ((None, "One stroke. Nobody blamed you the last time."), ("hilde", "Captain Hilde:  \"Whatever else you do, I'll say it was right.\""),
              ("bram", "Bram:  \"And nobody has to do this again.\""), ("finn", "Finn:  \"It doesn't say who was watching.\""),
              ("greta", "Greta:  \"You can't kill anybody on an empty stomach, either.\""),
              (None, "Up in the nest, Pip has gone quite still.")),
}

# afterwards -----------------------------------------------------------------
_say("pip_after", ("a", N([
    ("flag:mercy", "She carried me the way Nell's cat carries kittens. And the little one sneezed, and it set fire to my sleeve, and it "
                   "was SORRY. You could tell. I'm going to live on a mountain."),
    (None, "She never hurt me, you know. She put me down soft. I shouted at you to look out. ... I wish I'd shouted at her, too.")],
    leave="Go and get your bun, Pip.")))
_say("aldric_after", ("a", N([
    ("flag:mercy", "I told them, all of it, from the keep steps. I expected stones. Somebody asked whether I wanted soup. I am going "
                   "to write it down properly, and the wardens' names, and mine first."),
    ("flag:knocked", "It answered you. ... It has never once answered me. Come again, if you can bear to. I will have the fire kept in."),
    (None, "I told them, all of it, from the keep steps. Nobody said a word. The nest is empty now, both ways. ... It has been "
           "knocking since you came down. I sit with it. I don't know what I shall say to it.")], leave="Good day, my lord.")))
_say("bram_after", ("a", N([
    ("flag:mercy", "You had her under the edge, they say, and you put it by. Best work I ever did, and that's the best thing "
                   "it ever did. ... No, I'm not annoyed. I'm making hinges. Look at that. A hinge."),
    (None, "Clean cut, I'm told. I made it to be. I thought I'd ask you how it felt, and then I thought I wouldn't.")],
    leave="Good day, Bram.")))
_say("maeve_after", ("a", N([
    ("flag:mercy", "The fourth word. I looked it up. It is the one that costs you something. You paid it with your sword arm down, "
                   "which is the hard way."),
    (None, "Come in, whenever you like. You need not say anything. Most of them don't.")],
    [O("Could you see to my wounds?", "b"), O("Goodbye, Sister.", None)])),
     ("b", N("There. Good as new, or near it.", do=["heal"], leave="Thank you, Sister.")))
_say("greta_after", ("a", N([
    ("flag:mercy", "New roof by spring. I'm calling it the *Swan & Egg*. Your drinks are free till one of us dies."),
    (None, "New roof by spring. Your drinks are free, you know that. You'll be drinking them quietly, I expect.")],
    leave="Thank you, Greta.")))
_say("mirela_after", ("a", N([
    ("flag:mercy", "Four hundred crowns, flying north for nothing. I waved at it! I have never waved at a loss before."),
    (None, "A man on the south road asked me whether there was an egg to be had. I said no. He'll ask somebody else.")],
    leave="Safe roads, Mirela.")))
_say("tomas_after", ("a", N([
    ("flag:mercy", "*Of dragons, their gratitude.* There is no such chapter. I have cut some paper. I am going to begin with the "
                   "sneeze."),
    (None, "An egg will not open without a dragon's breath on it. It is there in the margin. So it will knock, and go on knocking. "
           "There is one line left on that page, and I should rather not be the one to write it.")], leave="Good day, Tomas.")))
_say("granny_after", ("a", N([
    ("flag:mercy", "There, now. You gave a child back and you got a child back. My mother used to say that is all arithmetic is for."),
    (None, "You're not a wicked one, dear. You did what they send people up mountains to do. Sit here a while. Mind, it'll be "
           "awake soon, that egg. And somebody will have to be kind to it.")], leave="Good day, Granny.")))
_say("finn_after", ("a", N([
    ("flag:mercy", "One verse! It only needed one! \"She came for blood and found her blood.\" I'll play it when there's a roof to play "
                   "it under."),
    (None, "I'm not writing this one. If anybody asks, I was asleep.")], leave="See you, Finn.")))
_say("wren_after", ("a", N([
    ("flag:mercy", "The guild voted. We are keeping the wardens' shelters swept, in case somebody ever wants to come back and look at "
                   "where they hatched."),
    (None, "The guild put your name on the board, above mine. You may want to take it down yourself.")], leave="Master Wren.")))
_say("hilde_after", ("a", N([
    ("flag:mercy", "I said I'd say it was right, to anyone who asks. Turns out I don't have to pretend. The gate stays open today."),
    (None, "I said I'd say it was right, to anyone who asks. Nobody has asked.")], leave="Captain.")))

# ------------------------------------------------------------ told in passing
EPILOGUE = {
    "mercy": ["The small one looked back once, over the lake.", "",
              "Lord Aldric read the whole of it out from the keep steps, his own name first.",
              "Eldmoor never burned a straw dragon again.",
              "In the third spring somebody left a red scale on the bakery sill,", "beside the bun."],
    "vengeance": ["There were no bells. Somebody had thought of it, and thought again.", "",
                  "Pip came home and slept for two days.",
                  "You carried the egg back down the pass. Nobody had asked you to.",
                  "The egg lies by the fire in the great hall of the keep.",
                  "On quiet nights it knocks,", "and nobody in Eldmoor likes to be the one to say so."],
}
