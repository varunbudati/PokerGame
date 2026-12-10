import itertools
import random

class Card:
    """Represents a standard playing card"""
    RANKS = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
    SUITS = ['h', 'd', 'c', 's']  # hearts, diamonds, clubs, spades
    
    def __init__(self, rank, suit):
        if rank not in self.RANKS:
            raise ValueError(f"Invalid rank: {rank}")
        if suit not in self.SUITS:
            raise ValueError(f"Invalid suit: {suit}")
            
        self.rank = rank
        self.suit = suit
        self.rank_value = self.RANKS.index(rank)
        
    def __str__(self):
        return f"{self.rank}{self.suit}"
    
    def __repr__(self):
        return self.__str__()

class Deck:
    """Represents a standard deck of 52 playing cards"""
    
    def __init__(self):
        self.cards = []
        self.reset()
        
    def reset(self):
        """Reset the deck with all 52 cards"""
        self.cards = [Card(rank, suit) 
                     for suit in Card.SUITS 
                     for rank in Card.RANKS]
        
    def shuffle(self):
        """Shuffle the deck"""
        random.shuffle(self.cards)
        
    def deal(self, num_cards=1):
        """Deal a specific number of cards from the deck"""
        if len(self.cards) < num_cards:
            raise ValueError(f"Not enough cards in deck. {len(self.cards)} remaining.")
            
        dealt_cards = []
        for _ in range(num_cards):
            dealt_cards.append(self.cards.pop())
            
        return dealt_cards if num_cards > 1 else dealt_cards[0]
    
    def __len__(self):
        return len(self.cards)

class Hand:
    """Represents a poker hand"""
    
    def __init__(self, cards=None):
        self.cards = cards or []
        
    def add_card(self, card):
        """Add a card to the hand"""
        self.cards.append(card)
        
    def add_cards(self, cards):
        """Add multiple cards to the hand"""
        self.cards.extend(cards)
        
    def __len__(self):
        return len(self.cards)
    
    def __str__(self):
        return ", ".join(str(card) for card in self.cards)

def _straight_high(rank_values):
    """Return the high card (rank_value) of the best straight in a set of
    rank values, or None. The ace plays low in A-2-3-4-5 (5-high)."""
    present = set(rank_values)
    if 12 in present:
        present.add(-1)  # ace as the low card
    for high in range(12, 2, -1):
        if all(r in present for r in range(high - 4, high + 1)):
            return high
    return None


def _score_five(cards):
    """Score exactly five cards as (hand_rank, [tie_breakers])."""
    ranks = sorted((c.rank_value for c in cards), reverse=True)
    is_flush = len({c.suit for c in cards}) == 1
    straight_high = _straight_high(ranks) if len(set(ranks)) == 5 else None

    if straight_high is not None and is_flush:
        if straight_high == 12:
            return (9, [])
        return (8, [straight_high])

    counts = {}
    for r in ranks:
        counts[r] = counts.get(r, 0) + 1
    # Group by (count, rank), biggest group first, then highest rank
    groups = sorted(counts.items(), key=lambda kv: (kv[1], kv[0]), reverse=True)
    shape = [c for _, c in groups]

    if shape == [4, 1]:
        return (7, [groups[0][0], groups[1][0]])
    if shape == [3, 2]:
        return (6, [groups[0][0], groups[1][0]])
    if is_flush:
        return (5, ranks)
    if straight_high is not None:
        return (4, [straight_high])
    if shape == [3, 1, 1]:
        return (3, [g[0] for g in groups])
    if shape == [2, 2, 1]:
        return (2, [g[0] for g in groups])
    if shape == [2, 1, 1, 1]:
        return (1, [g[0] for g in groups])
    return (0, ranks)


def evaluate_hand(cards):
    """
    Evaluate the best five-card poker hand that can be made from the given
    cards (5 to 7 in normal play).

    Returns a tuple of (hand_rank_value, [tie_breaker_values]) that compares
    correctly with ordinary tuple comparison, where hand_rank_value is:
    9: Royal Flush
    8: Straight Flush
    7: Four of a Kind
    6: Full House
    5: Flush
    4: Straight
    3: Three of a Kind
    2: Two Pair
    1: One Pair
    0: High Card

    Straights report their high card (5 for the wheel A-2-3-4-5).
    """
    if not cards:
        return (0, [0])  # Safety check - return high card with 0 value

    if len(cards) < 5:
        # Not enough cards, use what we have to evaluate high card
        ranks = [card.rank_value for card in cards]
        return (0, sorted(ranks, reverse=True)[:5])

    return max(_score_five(combo) for combo in itertools.combinations(cards, 5))


def rank_to_string(rank_tuple):
    """Convert a hand rank tuple to a human-readable string"""
    hand_names = [
        "High Card",
        "One Pair",
        "Two Pair",
        "Three of a Kind",
        "Straight",
        "Flush",
        "Full House",
        "Four of a Kind",
        "Straight Flush",
        "Royal Flush"
    ]
    
    rank_value = rank_tuple[0]
    return hand_names[rank_value]