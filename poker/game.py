import logging

from .cards import Deck, evaluate_hand, rank_to_string

logger = logging.getLogger(__name__)


class GameState:
    """Represents the current state of a poker game"""
    PRE_FLOP = "Pre-Flop"
    FLOP = "Flop"
    TURN = "Turn"
    RIVER = "River"
    SHOWDOWN = "Showdown"


class GameAction:
    """Possible player actions"""
    FOLD = "fold"
    CHECK = "check"
    CALL = "call"
    RAISE = "raise"
    ALL_IN = "all_in"


class PokerGame:
    """A Texas Hold'em hand loop: blinds, betting rounds, showdown and side pots.

    Raise semantics: a RAISE action's `amount` is "raise by". The player first
    matches the current bet and then adds `amount` on top, so the new bet is
    `current_bet + amount`. `minimum_raise` is the smallest allowed `amount`.
    """

    def __init__(self, players, small_blind=5, big_blind=10):
        self.players = players
        self.human_player = next((p for p in players if p.name == "You"), None)
        self.deck = Deck()
        self.community_cards = []
        self.pot = 0
        self.current_state = None
        self.current_player_index = 0
        self.current_player = None
        self.current_bet = 0
        self.small_blind = small_blind
        self.big_blind = big_blind
        self.minimum_raise = big_blind  # Smallest legal "raise by" amount
        self.dealer_index = 0
        self.active_players = []
        self.winning_hand_name = ""
        self.last_payouts = {}
        self.game_over = False
        self._settled = False
        self._bb_index = None

    # ------------------------------------------------------------------
    # Hand setup
    # ------------------------------------------------------------------
    def start_game(self):
        """Start a new poker game"""
        self.start_new_hand()

    def start_new_hand(self):
        """Start a new hand"""
        self.deck = Deck()
        self.deck.shuffle()
        self.community_cards = []
        self.pot = 0
        self.current_bet = 0
        self.minimum_raise = self.big_blind
        self.winning_hand_name = ""
        self.last_payouts = {}
        self._settled = False

        for player in self.players:
            player.reset_for_hand()
            if player.chips <= 0:
                # Busted players sit out
                player.folded = True
                player.is_active = False
                player.last_action = "Out"

        funded = [p for p in self.players if not p.folded]
        self.update_active_players()
        if len(funded) < 2:
            self.game_over = True
            self.current_state = GameState.SHOWDOWN
            self.current_player = None
            return self.get_game_state()
        self.game_over = False

        self.dealer_index = (self.dealer_index + 1) % len(self.players)
        self.post_blinds()
        self.deal_hole_cards()
        self.current_state = GameState.PRE_FLOP

        # First to act is the next player after the big blind
        self.current_player = self._next_to_act(self._bb_index)
        self._sync_player_index()
        if self.current_player is None or self.is_round_complete():
            self._advance_streets()
        return self.get_game_state()

    def _next_seat(self, index, predicate):
        """Index of the next seat after `index` whose player matches."""
        n = len(self.players)
        for step in range(1, n + 1):
            j = (index + step) % n
            if predicate(self.players[j]):
                return j
        return None

    @staticmethod
    def _can_act(player):
        return not player.folded and not player.is_all_in and player.chips > 0

    def _next_to_act(self, index):
        seat = self._next_seat(index, self._can_act)
        return self.players[seat] if seat is not None else None

    def _sync_player_index(self):
        if self.current_player in self.active_players:
            self.current_player_index = self.active_players.index(self.current_player)

    def post_blinds(self):
        """Post small and big blinds (heads-up: the dealer posts the small blind)"""
        in_hand = lambda p: not p.folded
        funded = [p for p in self.players if in_hand(p)]
        dealer = self.dealer_index
        if len(funded) == 2 and in_hand(self.players[dealer]):
            sb_index = dealer
        else:
            sb_index = self._next_seat(dealer, in_hand)
        bb_index = self._next_seat(sb_index, in_hand)
        self._bb_index = bb_index

        sb_player = self.players[sb_index]
        sb_amount = sb_player.place_bet(self.small_blind)
        self.pot += sb_amount
        sb_player.last_action = f"Small Blind ${sb_amount}"

        bb_player = self.players[bb_index]
        bb_amount = bb_player.place_bet(self.big_blind)
        self.pot += bb_amount
        bb_player.last_action = f"Big Blind ${bb_amount}"

        self.current_bet = max(sb_player.current_bet, bb_player.current_bet)
        self.minimum_raise = self.big_blind

    def deal_hole_cards(self):
        """Deal two hole cards to each player still in the hand"""
        for _ in range(2):
            for player in self.players:
                if not player.folded:
                    player.add_cards([self.deck.deal()])

    def deal_community_cards(self, count=1):
        """Deal community cards"""
        new_cards = self.deck.deal(count)
        if not isinstance(new_cards, list):
            new_cards = [new_cards]
        self.community_cards.extend(new_cards)

    def get_community_cards(self):
        """Get the current community cards"""
        return self.community_cards

    def get_game_state(self):
        """Get the current game state"""
        return {
            "current_state": self.current_state,
            "betting_round": (self.current_state or "").lower(),
            "pot": self.pot,
            "current_bet": self.current_bet,
            "dealer_position": self.dealer_index,
            "active_players": len(self.active_players),
            "community_cards": self.community_cards,
            "player_cards": self.human_player.hand if self.human_player else [],
            "min_raise": self.minimum_raise,
            "hand_complete": self.is_hand_complete(),
        }

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def process_action(self, player, action, amount=0):
        """Apply a player action. Returns False if the action is not allowed."""
        logger.info("Player %s action %s amount %s", player.name, action, amount)
        if self.is_hand_complete() or player != self.current_player:
            logger.warning("It is not %s's turn.", player.name)
            return False

        if action == GameAction.FOLD:
            player.fold()

        elif action == GameAction.CHECK:
            if self.current_bet > player.current_bet:
                logger.warning("Player %s cannot check.", player.name)
                return False
            player.check()

        elif action == GameAction.CALL:
            if self.current_bet <= player.current_bet:
                player.check()  # nothing to call
            else:
                self.pot += player.call(self.current_bet)

        elif action == GameAction.RAISE:
            to_call = max(0, self.current_bet - player.current_bet)
            raise_by = max(int(amount), self.minimum_raise)
            if to_call + raise_by >= player.chips:
                # Can't afford the raise (or it takes the whole stack)
                return self._all_in(player)
            self.pot += player.raise_bet(to_call + raise_by)
            self.current_bet = player.current_bet
            self.minimum_raise = raise_by
            self._reopen_action(player)

        elif action == GameAction.ALL_IN:
            if not self._all_in(player):
                return False
            return True

        else:
            logger.warning("Unknown action %s", action)
            return False

        player.has_acted = True
        self._after_action()
        return True

    def _all_in(self, player):
        """Push the player's whole stack in, treating it as a raise if it is one."""
        if player.chips <= 0:
            return False
        self.pot += player.all_in()
        if player.current_bet > self.current_bet:
            raise_size = player.current_bet - self.current_bet
            self.current_bet = player.current_bet
            if raise_size >= self.minimum_raise:
                # A full raise reopens the action; a short all-in does not
                self.minimum_raise = raise_size
                self._reopen_action(player)
        player.has_acted = True
        self._after_action()
        return True

    def _reopen_action(self, raiser):
        for other in self.players:
            if other is not raiser:
                other.has_acted = False

    def _after_action(self):
        """Move play along once an action has been applied."""
        self.update_active_players()
        if len(self.active_players) <= 1:
            self.current_player = None
            return
        if self.is_round_complete():
            self._advance_streets()
        else:
            self.move_to_next_player()
            self._sync_player_index()

    def _advance_streets(self):
        """Deal the next street, and keep going while nobody can bet."""
        self.update_active_players()
        while self.current_state != GameState.SHOWDOWN and len(self.active_players) > 1:
            self.next_round()
            if self.current_state == GameState.SHOWDOWN or not self.is_round_complete():
                break

    def move_to_next_player(self):
        """Move to the next player who can still act"""
        if self.current_player is None:
            return
        seat = self.players.index(self.current_player)
        self.current_player = self._next_to_act(seat)

    def is_round_complete(self):
        """A betting round is over once every player who can still act has
        acted since the last bet or raise and has matched the current bet."""
        live = [p for p in self.players if not p.folded]
        if len(live) <= 1:
            return True
        able = [p for p in live if self._can_act(p)]
        if not able:
            return True
        if len(able) == 1 and able[0].current_bet >= self.current_bet:
            return True  # everyone else is all-in; nobody left to bet against
        return all(p.has_acted and p.current_bet == self.current_bet for p in able)

    def next_round(self):
        """Move to the next betting round"""
        if self.current_state == GameState.PRE_FLOP:
            self.current_state = GameState.FLOP
            self.deal_community_cards(3)
        elif self.current_state == GameState.FLOP:
            self.current_state = GameState.TURN
            self.deal_community_cards(1)
        elif self.current_state == GameState.TURN:
            self.current_state = GameState.RIVER
            self.deal_community_cards(1)
        elif self.current_state == GameState.RIVER:
            self.current_state = GameState.SHOWDOWN
            self.showdown()

        # Reset betting for the new round
        self.current_bet = 0
        self.minimum_raise = self.big_blind
        for player in self.players:
            player.current_bet = 0
            player.has_acted = False

        if self.current_state == GameState.SHOWDOWN:
            self.current_player = None
        else:
            self.current_player = self._next_to_act(self.dealer_index)
            self._sync_player_index()
        return self.current_state

    def is_hand_complete(self):
        """The hand is over at showdown or when one player is left"""
        return self.current_state == GameState.SHOWDOWN or (
            self.current_state is not None and len(self.active_players) <= 1
        )

    def showdown(self):
        """Reveal the hands of everyone still in"""
        for player in self.players:
            if not player.folded:
                player.reveal_cards()

    # ------------------------------------------------------------------
    # Winners and pots
    # ------------------------------------------------------------------
    def _score_players(self, players):
        scores = {}
        for player in players:
            score = evaluate_hand(player.hand + self.community_cards)
            player.hand_name = rank_to_string(score)
            scores[player] = score
        return scores

    def determine_winners(self):
        """Players holding the best hand among everyone who has not folded
        (all-in players included). Ties return several players."""
        self.update_active_players()
        live = list(self.active_players)
        if not live:
            return []
        if len(live) == 1:
            winner = live[0]
            winner.hand_name = "Default Win (others folded)"
            self.winning_hand_name = winner.hand_name
            return [winner]

        for player in live:
            player.reveal_cards()
        scores = self._score_players(live)
        best = max(scores.values())
        winners = [p for p in live if scores[p] == best]
        self.winning_hand_name = winners[0].hand_name
        return winners

    def calculate_side_pots(self):
        """Split the pot into layers by contribution.

        Returns a list of (amount, eligible_players). Each layer holds what
        every player (folded or not) put in up to that level; only players who
        did not fold and covered the level can win it.
        """
        levels = sorted({p.total_bet for p in self.players if p.total_bet > 0})
        pots = []
        previous = 0
        carry = 0
        for level in levels:
            amount = sum(min(p.total_bet, level) - min(p.total_bet, previous)
                         for p in self.players) + carry
            eligible = [p for p in self.players
                        if not p.folded and p.total_bet >= level]
            previous = level
            if not eligible:
                carry = amount  # only folded players reached this level
                continue
            carry = 0
            pots.append((amount, eligible))
        if carry and pots:
            amount, eligible = pots[-1]
            pots[-1] = (amount + carry, eligible)
        return pots

    def _split_order(self, players):
        """Order players clockwise starting left of the dealer (odd chips go first)."""
        n = len(self.players)
        return sorted(players, key=lambda p: (self.players.index(p) - self.dealer_index - 1) % n)

    def finalize_hand(self):
        """Award every pot (main and side) and return {player: chips won}."""
        if self._settled:
            return self.last_payouts
        self.update_active_players()
        live = list(self.active_players)
        if not live:
            return {}
        self._settled = True

        scores = self._score_players(live) if len(live) > 1 else {}
        payouts = {}
        for amount, eligible in self.calculate_side_pots():
            if len(live) == 1 or len(eligible) == 1:
                winners = eligible
            else:
                best = max(scores[p] for p in eligible)
                winners = [p for p in eligible if scores[p] == best]
            winners = self._split_order(winners)
            share, remainder = divmod(amount, len(winners))
            for i, winner in enumerate(winners):
                payouts[winner] = payouts.get(winner, 0) + share + (1 if i < remainder else 0)

        for player, won in payouts.items():
            player.collect_winnings(won)
        self.last_payouts = payouts
        self.pot = 0
        return payouts

    # ------------------------------------------------------------------
    # Helpers for the UI and AI
    # ------------------------------------------------------------------
    def update_active_players(self):
        """Update the list of active players (not folded)"""
        self.active_players = [p for p in self.players if not p.folded]

    def get_call_amount(self, player):
        """Amount needed for player to call the current bet"""
        return max(0, min(self.current_bet - player.current_bet, player.chips))

    def can_check(self, player):
        """Check if player can check (no bet to call)"""
        return player.current_bet >= self.current_bet

    def can_call(self, player):
        """Check if player can call"""
        return (self.current_bet > player.current_bet) and (player.chips > 0)

    def can_raise(self, player):
        """A player can raise if they have chips beyond the call"""
        return player.chips > max(0, self.current_bet - player.current_bet)

    def process_round(self):
        """Let AI players act until it is the human's turn or the hand ends."""
        guard = 0
        while (not self.is_hand_complete() and self.current_player is not None
               and self.current_player != self.human_player and guard < 500):
            guard += 1
            player = self.current_player
            if not hasattr(player, 'decide_action'):
                self.process_action(player, GameAction.CHECK if self.can_check(player)
                                    else GameAction.FOLD)
                continue
            action, amount = player.decide_action(self.get_game_state())
            if not self.process_action(player, action, amount):
                # Fall back to a safe action so the hand can never stall
                fallback = GameAction.CHECK if self.can_check(player) else GameAction.FOLD
                self.process_action(player, fallback)
