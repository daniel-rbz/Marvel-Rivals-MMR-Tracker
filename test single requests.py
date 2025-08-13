import discord
from discord.ext import commands, tasks
import requests
import json
import os

def get_config():
    try:
        with open("config.json", "r") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"notification_channel_id": None}

def save_config(config):
    with open("config.json", "w") as f:
        json.dump(config, f, indent=4)

# Marvel Rivals API configuration
config = get_config()
API_HEADER = {"x-api-key": config["config"]["api_header"]}


 # Verify the user exists in Marvel Rivals
response = requests.get(
                    f'https://marvelrivalsapi.com/api/v1/player/steve',
                    headers=API_HEADER
                )
data = response.json()
print(data)