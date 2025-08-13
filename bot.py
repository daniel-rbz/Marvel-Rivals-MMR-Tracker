import discord
from discord import app_commands
from discord.ext import commands, tasks
import requests
import traceback
import json
import asyncio
import time
import urllib.parse
import logging
from concurrent.futures import ThreadPoolExecutor
from database import db
import aiohttp
from datetime import datetime

# === Logging Setup === #
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bot.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# === Config Helpers === #
def get_config():
    try:
        with open("config.json", "r") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"config": {"api_header": "", "bot_key": ""}}

def save_config(config):
    with open("config.json", "w") as f:
        json.dump(config, f, indent=4)

# === Constants === #
config = get_config()
API_HEADER = {"x-api-key": config["config"]["api_header"]}

# You can extract RANKS and MAP_NAMES to a separate file if you want to clean this more.
from constants import RANKS, MAP_NAMES

# === Utility Functions === #
def ordinal(n):
    if 10 <= n % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"

# === Bot Setup === #
class WatcherBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=discord.Intents.default())

    async def setup_hook(self):
        await self.tree.sync()
        print("Slash commands synced!")

    async def on_ready(self):
        print(f'Bot is ready! Logged in as {self.user.name}')
        check_matches.start()

bot = WatcherBot()

# embed maker
async def embed_maker(title, description, cat):
    color = 0x00ff00 if cat else 0xf50000
    embed = discord.Embed(title=title, description=description, color=color)
    embed.set_footer(text="MV Elo Tracker", icon_url=f"https://i.imgur.com/B2ayoR9.png")
    return embed

# === Command: Set Notification Channel === #
@app_commands.checks.has_permissions(administrator=True)
@bot.tree.command(name='initialize', description='Set this channel as notification destination for this server')
async def initialize(interaction: discord.Interaction):
    try:
        guild_id = interaction.guild_id
        channel_id = interaction.channel_id

        db.set_guild_notification_channel(guild_id, channel_id)
        reason = "This channel has been set as the notification destination for match updates!"
        embed = await embed_maker("Success", reason, True)
        await interaction.response.send_message(embed=embed)
    except Exception as e:
        logger.error(f"Error initializing notification channel for guild '{interaction.guild.name}' (ID: {interaction.guild_id}): {str(e)}", exc_info=True)
        reason = "An error occurred while setting the notification channel. Please try again later."
        embed = await embed_maker("Error", reason, False)
        await interaction.response.send_message(embed=embed)

# === Command: Add User === #
@app_commands.checks.has_permissions(administrator=True)
@bot.tree.command(name='add_user', description='Add a user to track for this server')
async def add_user(interaction: discord.Interaction, name: str):
    """Add a user to track for this server"""
    try:
        if not name or not name.strip():
            reason = "Please provide a valid player name."
            embed = await embed_maker("Error", reason, False)
            await interaction.response.send_message(embed=embed)
            return

        guild_id = interaction.guild_id
        guild_name = interaction.guild.name
        
        # Check if user already exists in this guild
        if db.user_exists(guild_id, name):
            reason = f"**{name}** is already being tracked in this server."
            embed = await embed_maker("Error", reason, False)
            await interaction.response.send_message(embed=embed)
            return

        await interaction.response.defer(thinking=True)

        logger.info(f"Adding user '{name}' to guild '{guild_name}' (ID: {guild_id})")

        # Use separate sessions for different request types
        async with aiohttp.ClientSession() as update_session:  # No timeout for update requests
            async with aiohttp.ClientSession(timeout=USER_TIMEOUT) as data_session:  # Timeout for data requests
                # Send update request - no timeout
                async with update_session.get(f'https://marvelrivalsapi.com/api/v1/player/{urllib.parse.quote(name)}/update', headers=API_HEADER) as update_response:
                    update_data = await update_response.json()
                    logger.info(f"Update response for '{name}': {update_data}")
                
                await asyncio.sleep(1)  # Small delay after update

                # Fetch player data - with timeout
                async with data_session.get(f'https://marvelrivalsapi.com/api/v1/player/{urllib.parse.quote(name)}', headers=API_HEADER) as response:
                    if response.status != 200:
                        logger.warning(f"Failed to find player '{name}' in Marvel Rivals API (Status: {response.status})")
                        reason = f"Could not find player **{name}** in Marvel Rivals. Please check the spelling and try again."
                        embed = await embed_maker("Error", reason, False)
                        await interaction.followup.send(embed=embed)
                        return
                    
                    data = await response.json()

        match_history = data.get("match_history", [])
        player_uid = data.get("uid")
        player_name = data.get("name")

        if not player_uid or not player_name:
            logger.error(f"Missing UID or name for player '{name}' in guild '{guild_name}'")
            reason = f"Could not retrieve player data for **{name}**. Please try again later."
            embed = await embed_maker("Error", reason, False)
            await interaction.followup.send(embed=embed)
            return

        # Find the most recent ranked match
        ranked_match = next((m for m in match_history if m.get("game_mode_id") == 2), None)
        if not ranked_match:
            logger.warning(f"No recent ranked matches found for player '{name}' in guild '{guild_name}'")
            reason = f"No recent ranked matches found for **{name}**. They need to play at least one ranked match to be tracked."
            embed = await embed_maker("Error", reason, False)
            await interaction.followup.send(embed=embed)
            return

        logger.info(f"Found ranked match for '{name}': {ranked_match['match_uid']}")
        match_perf = ranked_match["player_performance"]

        # Add user to database for this guild
        success = db.add_user(guild_id, player_uid, player_name, ranked_match["match_uid"], match_perf["new_score"], match_perf["new_level"])
        
        if success:
            logger.info(f"Successfully added user '{player_name}' (UID: {player_uid}) to guild '{guild_name}'")
            reason = f"**{player_name}** has been added to the tracking list! I'll notify you when they play ranked matches."
            embed = await embed_maker("Success", reason, True)
            await interaction.followup.send(embed=embed)
        else:
            logger.warning(f"User '{player_name}' already exists in guild '{guild_name}'")
            reason = f"**{player_name}** is already being tracked in this server."
            embed = await embed_maker("Error", reason, False)
            await interaction.followup.send(embed=embed)

    except Exception as e:
        logger.error(f"Error adding user '{name}' to guild '{interaction.guild.name}' (ID: {interaction.guild_id}): {str(e)}", exc_info=True)
        reason = f"An error occurred while adding **{name}**. Please try again later."
        embed = await embed_maker("Error", reason, False)
        await interaction.followup.send(embed=embed)

# === Command: Remove User === #
@app_commands.checks.has_permissions(administrator=True)
@bot.tree.command(name='remove_user', description='Remove a user from tracking for this server')
async def remove_user(interaction: discord.Interaction, name: str):
    try:
        guild_id = interaction.guild_id
        guild_name = interaction.guild.name
        
        # Look up user by name to get uid
        user = db.get_user_by_name(guild_id, name)
        if not user:
            logger.warning(f"Attempted to remove non-existent user '{name}' from guild '{guild_name}'")
            reason = f"**{name}** is not being tracked in this server."
            embed = await embed_maker("Error", reason, False)
            return await interaction.response.send_message(embed=embed)
        
        db.remove_user(guild_id, user['name'])
        logger.info(f"Removed user '{user['name']}' (UID: {user['uid']}) from guild '{guild_name}'")
        reason = f"**{user['name']}** has been removed from the tracking list."
        embed = await embed_maker("Success", reason, True)
        await interaction.response.send_message(embed=embed)
    except Exception as e:
        logger.error(f"Error removing user '{name}' from guild '{interaction.guild.name}' (ID: {interaction.guild_id}): {str(e)}", exc_info=True)
        reason = f"An error occurred while removing **{name}**. Please try again later."
        embed = await embed_maker("Error", reason, False)
        await interaction.response.send_message(embed=embed)

# === Command: Leaderboard === #
@bot.tree.command(name='leaderboard', description='Display ranked leaderboard for this server')
async def leaderboard(interaction: discord.Interaction):
    try:
        guild_id = interaction.guild_id
        guild_name = interaction.guild.name
        users = db.get_guild_users(guild_id)
        
        tracked = [u for u in users if "current_elo" in u and "current_level" in u]
        if not tracked:
            logger.info(f"No ranked data available for guild '{guild_name}'")
            reason = "No ranked data available for this server yet. Add some players to get started!"
            embed = await embed_maker("Error", reason, False)
            return await interaction.response.send_message(embed=embed)
        
        tracked.sort(key=lambda x: x["current_elo"], reverse=True)
        top_icon_url = f"https://marvelrivalsapi.com/rivals{RANKS.get(tracked[0]['current_level'], {}).get('icon', '')}"

        description = "\n\n".join(
            f"{'🥇 1st' if i == 0 else '🥈 2nd' if i == 1 else '🥉 3rd' if i == 2 else ordinal(i+1)}\n"
            f"{RANKS.get(u['current_level'], {}).get('emoji', '🎖️')} **{u['name']}** "
            f"({RANKS.get(u['current_level'], {}).get('name', 'Unknown')} | {int(u['current_elo'])} ELO)"
            for i, u in enumerate(tracked)
        )

        embed = discord.Embed(title="🏆 Server Leaderboard", description=description, color=0xFFD700)
        embed.set_thumbnail(url=top_icon_url)
        embed.set_footer(text="Updated every 30 minutes")
        await interaction.response.send_message(embed=embed)
    except Exception as e:
        logger.error(f"Error displaying leaderboard for guild '{interaction.guild.name}' (ID: {interaction.guild_id}): {str(e)}", exc_info=True)
        reason = "An error occurred while loading the leaderboard. Please try again later."
        embed = await embed_maker("Error", reason, False)
        await interaction.response.send_message(embed=embed)

# === Command: Help === #
@bot.tree.command(name='help', description='Show help and setup instructions for the bot')
async def help_command(interaction: discord.Interaction):
    description = (
        "**Welcome to the MV Elo Tracker Bot!**\n\n"
        "Here are the main commands to get started and manage your server's player tracking:\n\n"
        "`/initialize` — **Set this channel as the notification destination for match updates.**\n"
        "`/add_user <player_name>` — **Add a player to track their ranked matches.**\n"
        "<`/remove_user <player_name>` — **Remove a player from tracking.**\n"
        "<`/leaderboard` — **Show the ranked leaderboard for this server.**\n"
        "<`/help` — **Show this help message.**\n\n"
        "*Tip: Only server admins can use setup commands. Each server has its own tracked users and notification channel.*"
    )
    embed = await embed_maker(
        "MV Elo Tracker — Help & Setup",
        description,
        True
    )
    await interaction.response.send_message(embed=embed)

async def process_single_user(user, guild_id, channel_id, update_session, data_session):
    try:
        # Update user (API call) - no timeout
        async with update_session.get(f'https://marvelrivalsapi.com/api/v1/player/{urllib.parse.quote(user["uid"])}/update', headers=API_HEADER) as update_response:
            await update_response.json()
        await asyncio.sleep(1)  # Small delay after update

        # Fetch user data (API call) - with timeout
        async with data_session.get(f'https://marvelrivalsapi.com/api/v1/player/{urllib.parse.quote(user["uid"])}', headers=API_HEADER) as response:
            if response.status != 200:
                return
            data = await response.json()

        match_history = data.get("match_history", [])
        player_name = data.get("name", user["name"])  # Always use latest display name
        if not match_history:
            return

        matches_to_process = []
        for match in match_history:
            if match.get("game_mode_id") != 2:
                continue  # Skip non-ranked
            if match["match_uid"] == user["last_game_id"]:
                break  # Stop at the last processed ranked match
            matches_to_process.append(match)
            if len(matches_to_process) >= 7:
                break
        if not matches_to_process:
            return
        matches_to_process.reverse()
        player_icon = data["player"]["icon"]["player_icon"]

        for match in matches_to_process:
            match_player = match.get("player_performance")
            if not match_player:
                continue
            map_image = match.get("map_thumbnail", "")
            map_image = map_image.replace("maps/", "maps/large/") if map_image else None
            if not map_image:
                print(f"Skipping match {match['match_uid']} — no map_thumbnail")
                continue
            map_id = match.get("map_id")
            map_name = MAP_NAMES.get(map_id, f"Unknown Map ({map_id})")
            current_elo = match_player["new_score"]
            last_two_digits = int(current_elo) % 100
            old_level = match_player["level"]
            new_level = match_player["new_level"]
            elo_change = int(match_player["score_change"])
            rank_info = RANKS.get(new_level, {"name": "Unknown", "icon": "/ranks/default.png"})
            rank_name = rank_info["name"]
            # Eternity/One Above All RS display logic
            if rank_name in ["Eternity", "One Above All"]:
                display_rs = max(0, int(current_elo) - 5100)
            else:
                display_rs = last_two_digits
            result = match_player["is_win"]["is_win"]
            final, cat, color_code = ("Win", "gained", 0x00ff00) if result else ("Loss", "lost", 0xff0000)
            winner_side = match.get("winner_side")  # 0 or 1
            loser_side = 1 if winner_side == 0 else 0
            if result:
                score_display = f"{match['score_info'][str(winner_side)]}-{match['score_info'][str(loser_side)]}"
            else:
                score_display = f"{match['score_info'][str(loser_side)]}-{match['score_info'][str(winner_side)]}"
            if new_level > old_level:
                description = f"{player_name} just ranked up! ({rank_name} +{elo_change} RS)"
            elif new_level < old_level:
                description = f"{player_name} has dropped a rank! ({rank_name} -{elo_change} RS)"
            else:
                description = f"{player_name} just {'gained' if result else 'lost'} {elo_change} RS ({rank_name} {display_rs} RS)"
            channel = bot.get_channel(channel_id)
            if channel:
                embed = discord.Embed(
                    title=f"{final} ({score_display})",
                    url=f"https://tracker.gg/marvel-rivals/matches/{match['match_uid']}",
                    description=description,
                    color=color_code
                )
                embed.set_author(
                    name="Match Results",
                    icon_url=f"https://marvelrivalsapi.com/rivals{player_icon}"
                )
                embed.set_thumbnail(
                    url=f"https://marvelrivalsapi.com/rivals{match_player['hero_type']}"
                )
                embed.add_field(name="Score", value=f"{match_player['kills']}/{match_player['deaths']}/{match_player['assists']}", inline=True)
                embed.add_field(name="Hero", value=match_player['hero_name'].replace("-", " ").title(), inline=True)
                embed.add_field(name="Map", value=map_name, inline=True)
                embed.set_image(url=f"https://marvelrivalsapi.com{map_image}")
                # Add match timestamp to embed footer using Discord's native timestamp
                match_timestamp = match.get("match_time_stamp")
                embed.timestamp = datetime.fromtimestamp(int(match_timestamp))
                # Add message to guild-specific queue
                guild_queue = get_or_create_guild_queue(guild_id)
                await guild_queue.put((channel, embed))
        # Update only after successful loop
        latest = matches_to_process[-1]
        db.update_user_match(
            guild_id,
            user["uid"],
            player_name,  # always update to latest display name
            latest["match_uid"],
            latest["player_performance"]["new_score"],
            latest["player_performance"]["new_level"]
        )
        await asyncio.sleep(2)  # 2-second delay between users
    except Exception as e:
        logger.error(f"Error processing user '{user['name']}' in guild {guild_id}: {str(e)}", exc_info=True)

async def process_guild(guild_id, users, channel_id):
    # Create separate sessions for different request types
    async with aiohttp.ClientSession() as update_session:  # No timeout for update requests
        async with aiohttp.ClientSession(timeout=AIOHTTP_TIMEOUT) as data_session:  # Timeout for data requests (background processing)
            tasks = [
                process_single_user(user, guild_id, channel_id, update_session, data_session)
                for user in users
            ]
            await asyncio.gather(*tasks)

@tasks.loop(minutes=30)
async def check_matches():
    logger.info("=== Starting 30-minute match check cycle ===")
    try:
        # Get all users from database
        users = db.get_all_users()
        if not users:
            logger.info("No users to check, skipping cycle")
            return
        
        logger.info(f"Checking {len(users)} users across all guilds")
        
        # Group users by guild
        users_by_guild = {}
        for user in users:
            users_by_guild.setdefault(user["guild_id"], []).append(user)
        
        tasks = []
        for guild_id, guild_users in users_by_guild.items():
            channel_id = db.get_guild_notification_channel(guild_id)
            if not channel_id:
                continue
            tasks.append(process_guild(guild_id, guild_users, channel_id))
        await asyncio.gather(*tasks)
        
        logger.info("=== Completed 30-minute match check cycle ===")
        
    except Exception as e:
        logger.error(f"Error in check_matches: {e}")

# === Queue Setup === #
# Per-guild message queues to handle rate limits
guild_queues = {}
guild_senders = {}

async def message_sender(guild_id: int):
    """Message sender for a specific guild"""
    await bot.wait_until_ready()
    queue = guild_queues.get(guild_id)
    if not queue:
        return
    
    while True:
        try:
            channel, embed = await queue.get()
            await channel.send(embed=embed)
            await asyncio.sleep(2)  # Rate limit delay per guild
        except Exception as e:
            logger.error(f"Failed to send embed for guild {guild_id}: {str(e)}")
        except asyncio.CancelledError:
            break

def get_or_create_guild_queue(guild_id: int):
    """Get or create a message queue for a guild"""
    if guild_id not in guild_queues:
        guild_queues[guild_id] = asyncio.Queue()
        # Start message sender task for this guild
        task = asyncio.create_task(message_sender(guild_id))
        guild_senders[guild_id] = task
        logger.info(f"Created message queue for guild {guild_id}")
    return guild_queues[guild_id]

# === Timeout for aiohttp === #
AIOHTTP_TIMEOUT = aiohttp.ClientTimeout(total=60)  # 1 minute for background processing
USER_TIMEOUT = aiohttp.ClientTimeout(total=30)  # 30 seconds for user commands

# === Guild Message Sender Cleanup === #
async def cleanup_guild_queue(guild_id: int):
    # Cancel and remove the message sender task and queue for a guild
    task = guild_senders.pop(guild_id, None)
    if task:
        task.cancel()
    guild_queues.pop(guild_id, None)
    logger.info(f"Cleaned up message queue and sender for guild {guild_id}")

@bot.event
async def on_guild_remove(guild):
    await cleanup_guild_queue(guild.id)
    logger.info(f"Bot removed from guild {guild.name} (ID: {guild.id})")

# === Run Bot === #
bot.run(config["config"]["bot_key"])
