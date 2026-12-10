class Player:
    """Represents a poker player"""
    
    def __init__(self, name, chips=1000):
        self.name = name
        self.chips = chips
        self.hand = []
        self.is_active = True
        self.current_bet = 0   # chips put in during the current betting round
        self.total_bet = 0     # chips put in over the whole hand (for side pots)
        self.has_acted = False  # acted since the last bet/raise this round
        self.is_all_in = False
        self.last_action = None
        self.folded = False
        self.revealed = False
        self.hand_name = ""  # Store the name of the player's hand
    
    @property
    def stake(self):
        """Compatibility property - returns current_bet"""
        return self.current_bet
    
    @stake.setter
    def stake(self, value):
        """Compatibility setter - sets current_bet"""
        self.current_bet = value
    
    def reset_for_hand(self):
        """Reset player state for a new hand"""
        self.hand = []
        self.is_active = True
        self.current_bet = 0
        self.total_bet = 0
        self.has_acted = False
        self.is_all_in = False
        self.last_action = None
        self.folded = False
        self.revealed = False
        self.hand_name = ""  # Reset hand name
    
    def add_cards(self, cards):
        """Add cards to player's hand"""
        self.hand.extend(cards)
    
    def place_bet(self, amount):
        """Move up to `amount` chips from the stack into the pot.
        Returns the amount actually placed (capped at the stack)."""
        amount = max(0, min(amount, self.chips))
        self.chips -= amount
        self.current_bet += amount
        self.total_bet += amount
        if self.chips == 0 and self.total_bet > 0:
            self.is_all_in = True
        return amount
    
    def fold(self):
        """Fold the hand"""
        self.is_active = False
        self.folded = True
        self.last_action = "Fold"
    
    def check(self):
        """Check (bet nothing)"""
        self.last_action = "Check"
    
    def call(self, call_amount):
        """Call a bet"""
        amount_to_call = call_amount - self.current_bet
        bet_amount = self.place_bet(amount_to_call)
        self.last_action = f"Call ${bet_amount}"
        return bet_amount
    
    def raise_bet(self, raise_amount):
        """Raise: put `raise_amount` more chips in (call plus the raise)."""
        bet_amount = self.place_bet(raise_amount)
        self.last_action = f"Raise to ${self.current_bet}"
        return bet_amount
    
    def all_in(self):
        """Go all-in"""
        bet_amount = self.place_bet(self.chips)
        self.last_action = f"All-In ${self.current_bet}"
        return bet_amount
    
    def collect_winnings(self, amount):
        """Collect winnings from the pot"""
        self.chips += amount
    
    def reveal_cards(self):
        """Reveal the player's cards"""
        self.revealed = True