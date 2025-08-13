# Discord - Marvel Rivals MMR Tracker

A Discord bot that automatically tracks and notifies servers about ranked match results for Marvel Rivals players. Get real-time updates when your tracked players win, lose, rank up, or drop ranks!

## ✨ Features

- **Real-time Match Tracking**: Automatically monitors ranked matches for tracked players
- **Server-specific Tracking**: Each Discord server can track their own set of players
- **Rich Match Notifications**: Detailed embeds showing match results, ELO changes, and performance stats
- **Leaderboard System**: Display server-specific ranked leaderboards
- **Rank Progression**: Track rank ups and downs with visual indicators
- **Map Integration**: Shows match maps with proper thumbnails
- **Performance Stats**: Kills, deaths, assists, and hero information
- **Rate Limiting**: Built-in Discord rate limit handling with per-guild queues

## Issues -
These are some issues that have occured or are known. I no longer actively work on this project but the issues are pretty minimal.
- **Negative Rank Rating**: When a player falls under 0, they begin to have negative rank rating, and it does not translate correctly.

## Quick Start

### Prerequisites

- Python 3.8 or higher
- Discord Bot Token
- https://marvelrivalsapi.com API Key
- Discord server with admin permissions

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/Marvel-Rivals-Tracker-MMR.git
   cd Marvel-Rivals-Tracker-MMR
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up configuration**
   Create a `config.json` file in the project root:
   ```json
   {
     "config": {
       "api_header": "your_marvel_rivals_api_key_here",
       "bot_key": "your_discord_bot_token_here"
     }
   }
   ```

4. **Initialize the database**
   ```bash
   python setup_db.py
   ```

5. **Run the bot**
   ```bash
   python bot.py
   ```

## Commands

### Admin Commands (Server Administrators Only)

| Command | Description | Usage |
|---------|-------------|-------|
| `/initialize` | Set the current channel as the notification destination | `/initialize` |
| `/add_user` | Add a player to track for this server | `/add_user <player_name>` |
| `/remove_user` | Remove a player from tracking | `/remove_user <player_name>` |

### User Commands (All Users)

| Command | Description | Usage |
|---------|-------------|-------|
| `/leaderboard` | Display the ranked leaderboard for this server | `/leaderboard` |
| `/help` | Show help and setup instructions | `/help` |

## How It Works

### Match Tracking Process

1. **Player Addition**: When you add a player, the bot fetches their current match history and stores their latest ranked match ID
2. **Background Monitoring**: Every 30 minutes, the bot checks all tracked players for new ranked matches
3. **Match Processing**: New matches are processed and formatted into rich Discord embeds
4. **Notifications**: Match results are sent to each server's designated notification channel

## Database Structure

The bot uses SQLite with two main tables:

- **`users`**: Stores tracked players per guild with their current stats
- **`guild_config`**: Stores per-guild settings like notification channels

## ⚙️ Configuration

### Environment Variables

- `API_HEADER`: Your Marvel Rivals API key
- `BOT_KEY`: Your Discord bot token

### Timeout Settings

- **Background Processing**: 60 seconds timeout for match checking
- **User Commands**: 30 seconds timeout for interactive commands
- **Rate Limiting**: 2-second delays between messages per guild

## Monitoring

The bot includes comprehensive logging:

- **Console Output**: Real-time status updates
- **Error Tracking**: Detailed error reporting with stack traces
- **Performance Monitoring**: Match check cycle timing

## Acknowledgments

- Marvel Rivals API for providing match data

---

**Note**: This bot is not affiliated with Marvel Rivals or NetEase Games. It's a community project for tracking player statistics.
