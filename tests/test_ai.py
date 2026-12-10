import random

import pytest

from poker.ai import AIPlayer
from poker.cards import Card
from poker.game import GameAction, PokerGame
from poker.player import Player

VALID_ACTIONS = {"fold", "check", "call", "raise", "all_in"}


def hand(text):
    return [Card(t[:-1], t[-1]) for t in text.split()]


def state(pot=100, current_bet=0, community="", min_raise=10):
    return {
        "pot": pot,
        "current_bet": current_bet,
        "community_cards": hand(community),
        "min_raise": min_raise,
    }


@pytest.mark.parametrize("difficulty", ["Easy", "Medium", "Hard", "Expert"])
def test_decisions_are_always_valid(difficulty):
    random.seed(1)
    for hole in ["Ah Ad", "7c 2d", "Ks Qs"]:
        for board in ["", "3s 8c 9d", "3s 8c 9d Jh 4c"]:
            for bet in (0, 20, 400):
                ai = AIPlayer("AI", 1000, difficulty)
                ai.hand = hand(hole)
                action, amount = ai.decide_action(state(current_bet=bet, community=board))
                assert action in VALID_ACTIONS
                assert amount >= 0


def test_never_folds_when_checking_is_free():
    random.seed(2)
    for _ in range(100):
        ai = AIPlayer("AI", 1000, "Medium")
        ai.hand = hand("7c 2d")
        action, _ = ai.decide_action(state(current_bet=0, community="3s 8c 9d"))
        assert action in ("check", "raise")


def test_monster_hand_does_not_fold_to_a_bet():
    random.seed(3)
    for _ in range(100):
        ai = AIPlayer("AI", 1000, "Easy")
        ai.hand = hand("Ah Kh")
        action, _ = ai.decide_action(state(pot=100, current_bet=50, community="Qh Jh 10h"))
        assert action != "fold"


def test_hand_strength_orders_made_hands():
    ai = AIPlayer("AI", 1000)
    ai.hand = hand("Ah Ad")
    strong = ai._evaluate_hand_strength(hand("Ac As 2d"))   # quads
    ai.hand = hand("7c 2d")
    weak = ai._evaluate_hand_strength(hand("Ks 9s 4d"))     # king high
    assert strong > weak


def test_strength_counts_straight_with_board_card():
    ai = AIPlayer("AI", 1000)
    ai.hand = hand("2h 3d")
    strength = ai._evaluate_hand_strength(hand("4c 5s 6h 7d 9c"))
    ai.hand = hand("Kh Qd")
    high_card = ai._evaluate_hand_strength(hand("4c 5s 8h 2d 9c"))
    assert strength > high_card


def test_pocket_pair_stronger_preflop_than_trash():
    ai = AIPlayer("AI", 1000)
    ai.hand = hand("Kh Kd")
    pair = ai._evaluate_hand_strength([])
    ai.hand = hand("7h 2d")
    trash = ai._evaluate_hand_strength([])
    assert pair > trash


def test_harder_ai_is_more_aggressive():
    random.seed(4)
    easy = [AIPlayer("E", 1000, "Easy").aggression for _ in range(30)]
    expert = [AIPlayer("X", 1000, "Expert").aggression for _ in range(30)]
    assert max(easy) < min(expert)


def test_ai_players_complete_a_full_hand():
    random.seed(5)
    players = [AIPlayer(f"AI{i}", 500, "Hard") for i in range(4)]
    game = PokerGame(players)
    game.start_new_hand()
    game.process_round()
    assert game.is_hand_complete()
    game.finalize_hand()
    assert sum(p.chips for p in players) == 2000
