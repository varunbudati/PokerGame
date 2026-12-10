import random

import pytest

from poker.cards import Card
from poker.game import GameAction, GameState, PokerGame
from poker.player import Player


def hand(text):
    return [Card(t[:-1], t[-1]) for t in text.split()]


def new_game(stacks, dealer=None):
    """Start a hand. `dealer` is the seat that holds the button."""
    players = [Player(f"P{i}", chips) for i, chips in enumerate(stacks)]
    game = PokerGame(players)
    if dealer is not None:
        game.dealer_index = (dealer - 1) % len(players)
    game.start_new_hand()
    return game, players


def rig(game, hands, board):
    """Fix the hole cards and the cards that will be dealt to the board."""
    for player, text in zip(game.players, hands):
        player.hand = hand(text)
    game.deck.cards = list(reversed(hand(board)))


def act(game, player, action, amount=0):
    assert game.current_player is player, f"{game.current_player.name} to act, not {player.name}"
    assert game.process_action(player, action, amount)


def total_chips(game):
    return sum(p.chips for p in game.players) + game.pot


# ----------------------------------------------------------------------
# Setup
# ----------------------------------------------------------------------
def test_blinds_and_first_to_act_three_handed():
    game, (p0, p1, p2) = new_game([1000] * 3, dealer=0)
    assert (p1.current_bet, p2.current_bet) == (5, 10)  # SB, BB
    assert game.pot == 15
    assert game.current_bet == 10
    assert game.current_player is p0  # button acts first pre-flop 3-handed
    assert game.current_state == GameState.PRE_FLOP


def test_heads_up_dealer_posts_small_blind_and_acts_first():
    game, (p0, p1) = new_game([1000, 1000], dealer=0)
    assert p0.current_bet == 5 and p1.current_bet == 10
    assert game.current_player is p0


def test_busted_players_sit_out():
    game, (p0, p1, p2) = new_game([1000, 0, 1000], dealer=0)
    assert p1.folded and p1.hand == []
    assert game.pot == 15
    assert p1 not in game.active_players


def test_game_over_when_one_funded_player_left():
    game, players = new_game([1000, 0, 0])
    assert game.game_over


# ----------------------------------------------------------------------
# Raise semantics: "raise by"
# ----------------------------------------------------------------------
def test_big_blind_raise_by_20_pays_20_more():
    game, (p0, p1, p2) = new_game([1000] * 3, dealer=0)
    act(game, p0, GameAction.CALL)
    act(game, p1, GameAction.CALL)
    assert game.current_player is p2
    act(game, p2, GameAction.RAISE, 20)
    assert p2.current_bet == 30
    assert p2.chips == 970
    assert game.current_bet == 30
    assert game.minimum_raise == 20
    assert game.pot == 10 + 10 + 30


def test_raise_over_existing_bet_adds_on_top_of_call():
    game, (p0, p1, p2) = new_game([1000] * 3, dealer=0)
    act(game, p0, GameAction.RAISE, 40)  # 10 to call + 40 -> bet is 50
    assert p0.current_bet == 50 and p0.chips == 950
    assert game.current_bet == 50 and game.minimum_raise == 40
    act(game, p1, GameAction.RAISE, 40)  # call 45 more, plus 40 -> bet is 90
    assert p1.current_bet == 90 and game.current_bet == 90


def test_raise_below_minimum_is_bumped_to_minimum():
    game, (p0, p1, p2) = new_game([1000] * 3, dealer=0)
    act(game, p0, GameAction.RAISE, 3)
    assert game.current_bet == 20  # 10 + minimum raise of 10


def test_raise_reopens_action_for_others():
    game, (p0, p1, p2) = new_game([1000] * 3, dealer=0)
    act(game, p0, GameAction.CALL)
    act(game, p1, GameAction.CALL)
    act(game, p2, GameAction.CHECK)
    assert game.current_state == GameState.FLOP
    act(game, p1, GameAction.CHECK)
    act(game, p2, GameAction.RAISE, 20)
    assert not p1.has_acted and not p0.has_acted and p2.has_acted
    assert not game.is_round_complete()


def test_raise_bigger_than_stack_becomes_all_in():
    game, (p0, p1, p2) = new_game([100, 1000, 1000], dealer=0)
    act(game, p0, GameAction.RAISE, 5000)
    assert p0.chips == 0 and p0.is_all_in
    assert p0.current_bet == 100 and game.current_bet == 100


def test_all_in_raise_updates_minimum_raise():
    game, (p0, p1, p2) = new_game([100, 1000, 1000], dealer=0)
    act(game, p0, GameAction.ALL_IN)  # bet 100 over a bet of 10: raise of 90
    assert game.current_bet == 100
    assert game.minimum_raise == 90
    assert not p1.has_acted and not p2.has_acted


def test_short_all_in_does_not_change_minimum_raise():
    game, (p0, p1, p2) = new_game([15, 1000, 1000], dealer=0)
    act(game, p0, GameAction.ALL_IN)  # 15 over a bet of 10: raise of 5 < min 10
    assert game.current_bet == 15
    assert game.minimum_raise == 10


def test_cannot_check_facing_a_bet():
    game, (p0, p1, p2) = new_game([1000] * 3, dealer=0)
    assert not game.process_action(p0, GameAction.CHECK)


def test_cannot_act_out_of_turn():
    game, (p0, p1, p2) = new_game([1000] * 3, dealer=0)
    assert not game.process_action(p1, GameAction.CALL)


# ----------------------------------------------------------------------
# Betting round completion
# ----------------------------------------------------------------------
def test_big_blind_gets_option_when_everyone_limps():
    game, (p0, p1, p2) = new_game([1000] * 3, dealer=0)
    act(game, p0, GameAction.CALL)
    act(game, p1, GameAction.CALL)
    # Bets are all equal (10) but the big blind has not acted yet
    assert game.current_state == GameState.PRE_FLOP
    assert not game.is_round_complete()
    assert game.current_player is p2
    act(game, p2, GameAction.CHECK)
    assert game.current_state == GameState.FLOP
    assert len(game.community_cards) == 3


def test_big_blind_can_raise_with_option():
    game, (p0, p1, p2) = new_game([1000] * 3, dealer=0)
    act(game, p0, GameAction.CALL)
    act(game, p1, GameAction.CALL)
    act(game, p2, GameAction.RAISE, 30)
    assert game.current_state == GameState.PRE_FLOP
    assert game.current_player is p0


def test_postflop_round_not_complete_before_anyone_acts():
    game, (p0, p1, p2) = new_game([1000] * 3, dealer=0)
    act(game, p0, GameAction.CALL)
    act(game, p1, GameAction.CALL)
    act(game, p2, GameAction.CHECK)
    # All bets are 0 on the flop but nobody has acted
    assert all(p.current_bet == 0 for p in game.players)
    assert not game.is_round_complete()


def test_postflop_check_around_advances_each_street():
    game, (p0, p1, p2) = new_game([1000] * 3, dealer=0)
    act(game, p0, GameAction.CALL)
    act(game, p1, GameAction.CALL)
    act(game, p2, GameAction.CHECK)
    for street, cards in [(GameState.FLOP, 3), (GameState.TURN, 4), (GameState.RIVER, 5)]:
        assert game.current_state == street
        assert len(game.community_cards) == cards
        first = game.current_player
        assert first is p1  # first active player left of the dealer
        act(game, p1, GameAction.CHECK)
        assert not game.is_round_complete()
        act(game, p2, GameAction.CHECK)
        act(game, p0, GameAction.CHECK)
    assert game.current_state == GameState.SHOWDOWN
    assert game.is_hand_complete()


def test_everyone_folds_to_one_player_ends_hand():
    game, (p0, p1, p2) = new_game([1000] * 3, dealer=0)
    act(game, p0, GameAction.FOLD)
    act(game, p1, GameAction.FOLD)
    assert game.is_hand_complete()
    winners = game.determine_winners()
    assert winners == [p2]
    game.finalize_hand()
    assert p2.chips == 1005  # wins the small blind
    assert p1.chips == 995
    assert game.pot == 0


def test_all_in_runs_out_the_board():
    game, (p0, p1) = new_game([1000, 1000], dealer=0)
    rig(game, ["Ah Ad", "Kh Kd"], "2c 7d 9s 3h 4c")
    act(game, p0, GameAction.ALL_IN)
    act(game, p1, GameAction.CALL)
    assert game.current_state == GameState.SHOWDOWN
    assert len(game.community_cards) == 5
    game.finalize_hand()
    assert p0.chips == 2000 and p1.chips == 0


# ----------------------------------------------------------------------
# Winners and side pots
# ----------------------------------------------------------------------
def test_all_in_player_can_win():
    game, (p0, p1) = new_game([100, 1000], dealer=0)
    rig(game, ["Ah Ad", "Kh Kd"], "2c 7d 9s 3h 4c")
    act(game, p0, GameAction.ALL_IN)
    act(game, p1, GameAction.CALL)
    assert p0.chips == 0 and p0.is_all_in
    assert game.determine_winners() == [p0]
    game.finalize_hand()
    assert p0.chips == 200
    assert p1.chips == 900


def test_all_in_player_loses_only_what_they_put_in():
    game, (p0, p1) = new_game([100, 1000], dealer=0)
    rig(game, ["Kh Kd", "Ah Ad"], "2c 7d 9s 3h 4c")
    act(game, p0, GameAction.ALL_IN)
    act(game, p1, GameAction.CALL)
    game.finalize_hand()
    assert p0.chips == 0
    assert p1.chips == 1100


def test_uncalled_excess_is_returned_to_the_big_stack():
    game, (p0, p1) = new_game([100, 1000], dealer=0)
    rig(game, ["Ah Ad", "Kh Kd"], "2c 7d 9s 3h 4c")
    act(game, p0, GameAction.ALL_IN)
    act(game, p1, GameAction.RAISE, 400)  # bet 500 against an all-in of 100
    game.finalize_hand()
    assert p0.chips == 200   # wins the 100 matched by each side
    assert p1.chips == 900   # 400 of the raise is uncalled and comes back


def test_three_players_two_different_all_in_amounts():
    game, (p0, p1, p2) = new_game([50, 150, 500], dealer=0)
    rig(game, ["Ah Ad", "Kh Kd", "7c 2d"], "3s 8c 9d Jh 4c")
    act(game, p0, GameAction.ALL_IN)            # 50
    act(game, p1, GameAction.ALL_IN)            # 150 total (SB 5 + 145)
    act(game, p2, GameAction.RAISE, 150)        # BB 10 + 140 to call + 150 = 300
    assert (p0.total_bet, p1.total_bet, p2.total_bet) == (50, 150, 300)
    assert game.current_state == GameState.SHOWDOWN

    pots = game.calculate_side_pots()
    assert [amount for amount, _ in pots] == [150, 200, 150]
    assert [len(e) for _, e in pots] == [3, 2, 1]

    game.finalize_hand()
    assert p0.chips == 150   # wins the main pot only
    assert p1.chips == 200   # wins the side pot against p2
    assert p2.chips == 350   # lost 150 to the others, got 150 back
    assert sum(p.chips for p in game.players) == 700


def test_middle_all_in_wins_main_and_side_pot_but_not_the_uncalled_bet():
    game, (p0, p1, p2) = new_game([50, 150, 500], dealer=0)
    rig(game, ["7c 2d", "Ah Ad", "Kh Kd"], "3s 8c 9d Jh 4c")  # p1 best, p2 next
    act(game, p0, GameAction.ALL_IN)
    act(game, p1, GameAction.ALL_IN)
    act(game, p2, GameAction.RAISE, 150)
    game.finalize_hand()
    assert p0.chips == 0
    assert p1.chips == 350   # main pot 150 + side pot 200
    assert p2.chips == 350   # 500 - 300, plus 150 uncalled back
    assert p0.chips + p1.chips + p2.chips == 700


def test_short_all_in_wins_main_pot_and_others_keep_playing():
    game, (p0, p1, p2) = new_game([50, 500, 500], dealer=0)
    rig(game, ["Ah Ad", "7c 2d", "Kh Kd"], "3s 8c 9d Jh 4c")
    act(game, p0, GameAction.ALL_IN)
    act(game, p1, GameAction.CALL)
    act(game, p2, GameAction.CALL)
    while not game.is_hand_complete():
        act(game, game.current_player, GameAction.CHECK)
    game.finalize_hand()
    assert (p0.chips, p1.chips, p2.chips) == (150, 450, 450)


def test_split_pot_with_odd_chip():
    game, (p0, p1, p2) = new_game([1000] * 3, dealer=0)
    game.community_cards = hand("2c 5d 9h Jd Kc")
    p0.hand, p1.hand, p2.hand = hand("Ah 3s"), hand("Ad 3c"), hand("7h 8c")
    p0.total_bet, p1.total_bet, p2.total_bet = 1, 1, 1
    p0.chips = p1.chips = p2.chips = 0
    p2.fold()
    game.pot = 3
    game.current_state = GameState.SHOWDOWN
    game.dealer_index = 0
    payouts = game.finalize_hand()
    # 3 chips between p0 and p1: p1 sits first left of the dealer and gets the odd chip
    assert payouts == {p1: 2, p0: 1}
    assert p1.chips == 2 and p0.chips == 1 and p2.chips == 0


def test_split_pot_even():
    game, (p0, p1) = new_game([1000, 1000], dealer=0)
    rig(game, ["Ah 3s", "Ad 3c"], "2c 5d 9h Jd Kc")
    act(game, p0, GameAction.CALL)
    act(game, p1, GameAction.CHECK)
    while not game.is_hand_complete():
        act(game, game.current_player, GameAction.CHECK)
    winners = game.determine_winners()
    assert set(winners) == {p0, p1}
    game.finalize_hand()
    assert p0.chips == 1000 and p1.chips == 1000


def test_folded_players_chips_stay_in_the_pot():
    game, (p0, p1, p2) = new_game([1000] * 3, dealer=0)
    rig(game, ["Ah Ad", "Kh Kd", "7c 2d"], "3s 8c 9d Jh 4c")
    act(game, p0, GameAction.RAISE, 40)   # bet 50
    act(game, p1, GameAction.FOLD)        # SB folds, 5 dead
    act(game, p2, GameAction.CALL)
    while not game.is_hand_complete():
        act(game, game.current_player, GameAction.CHECK)
    game.finalize_hand()
    assert p0.chips == 1055  # wins the 105 pot after putting in 50
    assert p1.chips == 995
    assert p2.chips == 950


def test_side_pot_with_folded_contributor_gives_dead_money_to_eligible_players():
    game, players = new_game([1000] * 3, dealer=0)
    p0, p1, p2 = players
    for p, total in zip(players, [30, 100, 100]):
        p.total_bet = total
        p.chips = 0
    p0.is_all_in = True
    p1.fold()  # contributed 100 then folded
    game.pot = 230
    pots = game.calculate_side_pots()
    assert [a for a, _ in pots] == [90, 140]
    assert pots[0][1] == [p0, p2]
    assert pots[1][1] == [p2]


def test_multiple_winners_get_separate_pot_layers():
    game, players = new_game([1000] * 4, dealer=0)
    p0, p1, p2, p3 = players
    game.community_cards = hand("2c 5d 9h Jd Kc")
    p0.hand, p1.hand, p2.hand, p3.hand = hand("Ah As"), hand("Qh Qs"), hand("10h 10s"), hand("3h 4s")
    for p, total in zip(players, [20, 50, 100, 100]):
        p.total_bet = total
        p.chips = 0
    game.pot = 270
    game.current_state = GameState.SHOWDOWN
    game.finalize_hand()
    # p0 (aces) takes the 4-way layer: 80. p1 (queens) wins the 3-way layer: 90.
    # p2 (tens) wins the remaining 2-way layer: 100.
    assert p0.chips == 80
    assert p1.chips == 90
    assert p2.chips == 100
    assert p3.chips == 0


def test_finalize_hand_is_idempotent():
    game, (p0, p1) = new_game([1000, 1000], dealer=0)
    act(game, p0, GameAction.FOLD)
    game.finalize_hand()
    chips = [p.chips for p in game.players]
    game.finalize_hand()
    assert [p.chips for p in game.players] == chips


# ----------------------------------------------------------------------
# Whole-hand simulations
# ----------------------------------------------------------------------
@pytest.mark.parametrize("seed", range(15))
def test_random_play_conserves_chips_and_terminates(seed):
    rng = random.Random(seed)
    stacks = [rng.choice([40, 100, 300, 1000]) for _ in range(rng.randint(2, 6))]
    players = [Player(f"P{i}", s) for i, s in enumerate(stacks)]
    game = PokerGame(players)
    total = sum(stacks)
    for _ in range(25):
        game.start_new_hand()
        if game.game_over:
            break
        steps = 0
        while not game.is_hand_complete():
            steps += 1
            assert steps < 200, "hand did not terminate"
            player = game.current_player
            assert player is not None
            roll = rng.random()
            if roll < 0.15:
                ok = game.process_action(player, GameAction.FOLD)
            elif roll < 0.35 and game.can_raise(player):
                ok = game.process_action(player, GameAction.RAISE, rng.randint(1, 120))
            elif roll < 0.45:
                ok = game.process_action(player, GameAction.ALL_IN)
            elif game.can_check(player):
                ok = game.process_action(player, GameAction.CHECK)
            else:
                ok = game.process_action(player, GameAction.CALL)
            assert ok
        game.finalize_hand()
        assert game.pot == 0
        assert sum(p.chips for p in players) == total
        assert all(p.chips >= 0 for p in players)
