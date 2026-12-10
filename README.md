# Interactive Poker Game

A Texas Hold'em poker game built with Streamlit. You play against computer opponents with a choice of difficulty.

## Features

- **AI opponents**: One to five computer players with Easy, Medium, Hard and Expert styles
- **Correct betting**: Blinds, the big blind's option, minimum raises, all-ins and side pots
- **Best five of seven**: Hands are scored from the best five cards of your hole cards and the board
- **Game history**: Track wins and losses over a session

## Installation

```bash
# Clone this repository
git clone https://github.com/varunbudati/PokerGame.git

# Navigate to the project directory
cd PokerGame

# Install required packages
pip install -r requirements.txt

# Run the game
streamlit run app.py

# Run the tests
pip install pytest
pytest
```

## How to Play

1. **Starting the Game**: Choose the number of opponents, starting chips and AI difficulty, then start
2. **Betting Round**: Act when it is your turn
3. **Game Actions**: Choose Check, Call, Raise, All In or Fold. "Raise By" is the amount added on top of the current bet
4. **Hand Evaluation**: After the final betting round, hands are compared and a winner is declared
5. **New Round**: Cards are reshuffled and a new round begins

## Game Rules

This game follows standard Texas Hold'em poker rules:

- Each player is dealt two private cards (hole cards)
- Five community cards are dealt face-up in three stages:
  - The Flop: First three community cards
  - The Turn: Fourth community card
  - The River: Fifth community card
- Players make the best five-card poker hand using any combination of their hole cards and the community cards
- Betting rounds occur before the flop and after each community card is revealed
- Hand rankings follow standard poker rules (Royal Flush > Straight Flush > Four of a Kind > etc.)

## License

[MIT License](LICENSE)

## Credits

- Card and chip visuals are drawn with inline HTML and CSS in `app.py`
