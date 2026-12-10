import pytest

from poker.cards import Card, Deck, evaluate_hand, rank_to_string


def cards(text):
    """Parse 'As Kd 10h 2c' into Card objects."""
    return [Card(t[:-1], t[-1]) for t in text.split()]


def ev(text):
    return evaluate_hand(cards(text))


def rank(i):
    return Card.RANKS.index(i)


def test_deck_has_52_unique_cards():
    deck = Deck()
    assert len(deck) == 52
    assert len({str(c) for c in deck.cards}) == 52


def test_card_rejects_bad_values():
    with pytest.raises(ValueError):
        Card("1", "h")
    with pytest.raises(ValueError):
        Card("A", "x")


def test_evaluate_empty_and_short_hands():
    assert evaluate_hand([]) == (0, [0])
    assert ev("As Kd") == (0, [12, 11])


@pytest.mark.parametrize("text,name", [
    ("As Ks Qs Js 10s 2d 3c", "Royal Flush"),
    ("9s 8s 7s 6s 5s Ad Kc", "Straight Flush"),
    ("9s 9h 9d 9c 5s Ad Kc", "Four of a Kind"),
    ("9s 9h 9d 5c 5s Ad Kc", "Full House"),
    ("As 9s 7s 4s 2s Kd Qc", "Flush"),
    ("9s 8h 7d 6c 5s Ad Kc", "Straight"),
    ("9s 9h 9d 6c 5s Ad Kc", "Three of a Kind"),
    ("9s 9h 5d 5c 2s Ad Kc", "Two Pair"),
    ("9s 9h 6d 5c 2s Ad Kc", "One Pair"),
    ("9s 7h 6d 4c 2s Ad Kc", "High Card"),
])
def test_hand_names(text, name):
    assert rank_to_string(ev(text)) == name


def test_straight_using_board_card_takes_highest_window():
    # 2-3-4-5-6-7 plus a 9: best straight is 7-high, not 6-high
    result = ev("2h 3d 4c 5s 6h 7d 9c")
    assert result == (4, [rank("7")])


def test_straight_picks_highest_of_longer_run():
    assert ev("5h 6d 7c 8s 9h 10d 2c") == (4, [rank("10")])


def test_wheel_is_five_high():
    assert ev("Ah 2d 3c 4s 5h 9d Kc") == (4, [rank("5")])


def test_wheel_plus_six_is_six_high():
    assert ev("Ah 2d 3c 4s 5h 6d Kc") == (4, [rank("6")])


def test_broadway_beats_wheel():
    assert ev("10h Jd Qc Ks Ah 2d 3c") > ev("Ah 2d 3c 4s 5h 9d Kc")


def test_flush_kickers_come_from_suited_cards_only():
    # Five hearts: A 9 7 4 2. Off-suit K and Q must not count.
    result = ev("Ah 9h 7h 4h 2h Kd Qc")
    assert result == (5, [rank("A"), rank("9"), rank("7"), rank("4"), rank("2")])


def test_flush_with_six_suited_uses_top_five():
    result = ev("Ah Kh 9h 7h 4h 2h 3d")
    assert result == (5, [rank("A"), rank("K"), rank("9"), rank("7"), rank("4")])


def test_two_pair_from_three_pairs_keeps_best_kicker():
    # Three pairs (K, 9, 4) plus an ace: the ace outranks the spare 4
    result = ev("Kh Kd 9c 9s 4h 4d Ac")
    assert result == (2, [rank("K"), rank("9"), rank("A")])
    # The unused third pair supplies the kicker when it is the highest leftover
    result = ev("Kh Kd 9c 9s 4h 4d 2c")
    assert result == (2, [rank("K"), rank("9"), rank("4")])


def test_two_trips_make_a_full_house():
    result = ev("Kh Kd Kc 9s 9h 9d 2c")
    assert result == (6, [rank("K"), rank("9")])


def test_trips_plus_two_pairs_uses_higher_pair():
    result = ev("Kh Kd Kc 9s 9h 4d 4c")
    assert result == (6, [rank("K"), rank("9")])


def test_straight_and_flush_of_different_cards_is_not_straight_flush():
    # Hearts 9 8 7 K 2 are a flush; 9-8-7-6-5 is a straight that needs the
    # off-suit 6d and 5c. No five suited cards form a straight.
    result = ev("9h 8h 7h 6d 5c 2h Kh")
    assert result[0] == 5
    assert result[1] == [rank("K"), rank("9"), rank("8"), rank("7"), rank("2")]


def test_real_straight_flush_is_detected_in_seven_cards():
    result = ev("9h 8h 7h 6h 5h 5d 5c")
    assert result == (8, [rank("9")])


def test_straight_flush_not_confused_by_extra_straight_card():
    # 6h-10h are a straight flush; the 4d does not matter
    result = ev("6h 7h 8h 9h 10h 4d Kc")
    assert result == (8, [rank("10")])


def test_wheel_straight_flush():
    assert ev("Ah 2h 3h 4h 5h Kd Qc") == (8, [rank("5")])


def test_royal_flush_beats_straight_flush():
    assert ev("Ah Kh Qh Jh 10h 2d 3c") > ev("Kh Qh Jh 10h 9h 2d 3c")


def test_category_ordering():
    ordered = [
        "9s 7h 6d 4c 2s Ad Kc",   # high card
        "9s 9h 6d 5c 2s Ad Kc",   # pair
        "9s 9h 5d 5c 2s Ad Kc",   # two pair
        "9s 9h 9d 6c 5s Ad Kc",   # trips
        "9s 8h 7d 6c 5s Ad Kc",   # straight
        "As 9s 7s 4s 2s Kd Qc",   # flush
        "9s 9h 9d 5c 5s Ad Kc",   # full house
        "9s 9h 9d 9c 5s Ad Kc",   # quads
        "9s 8s 7s 6s 5s Ad Kc",   # straight flush
        "As Ks Qs Js 10s 2d 3c",  # royal
    ]
    scores = [ev(t) for t in ordered]
    assert scores == sorted(scores)
    assert len(set(map(lambda s: s[0], scores))) == 10


def test_kicker_ordering_pair():
    assert ev("9s 9h Ad 5c 2s 3d 7c") > ev("9d 9c Kd 5h 2c 3s 7h")


def test_kicker_ordering_second_kicker():
    a = ev("9s 9h Ad Kc 2s 3d 7c")
    b = ev("9d 9c Ad Qh 2c 3s 7h")
    assert a > b


def test_full_house_trips_rank_first():
    assert ev("Ks Kh Kd 2c 2s 3d 7c") > ev("Qs Qh Qd Ac As 3d 7c")


def test_higher_two_pair_wins():
    assert ev("Ks Kh 5d 5c 2s 3d 7c") > ev("Qs Qh Jd Jc As 3d 7c")


def test_exact_ties_compare_equal():
    # Board plays for both
    assert ev("As Kd Qc Jh 9s 2d 3c") == ev("As Kd Qc Jh 9s 4d 5c")


def test_five_card_hand_works():
    assert ev("9s 8h 7d 6c 5s") == (4, [rank("9")])
