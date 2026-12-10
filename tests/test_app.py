from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def _click(at, label):
    next(b for b in at.button if b.label == label).click().run()


def test_app_starts_and_plays_a_hand():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception

    _click(at, "Start New Game")
    assert not at.exception

    game = at.session_state["game"]
    for _ in range(300):
        if game.is_hand_complete():
            break
        if game.current_player is game.human_player:
            enabled = {b.label: b for b in at.button if not b.disabled}
            if "Check" in enabled:
                enabled["Check"].click().run()
            else:
                call = next((l for l in enabled if l.startswith("Call $")), "Fold")
                enabled[call].click().run()
        else:
            at.run()
        assert not at.exception
        game = at.session_state["game"]

    assert game.is_hand_complete()
    assert sum(p.chips for p in game.players) == 4000
    assert any(b.label in ("Next Hand", "End Game") for b in at.button)


def test_settings_feed_the_new_game():
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.session_state["settings"] = {"ai_difficulty": "Expert", "starting_chips": 500}
    at.run()
    _click(at, "Start New Game")
    game = at.session_state["game"]
    assert all(p.difficulty == "Expert" for p in game.players if p is not game.human_player)
    assert sum(p.chips + p.total_bet for p in game.players) == 500 * len(game.players)
