import sqlite3
import json
from typing import List, Dict, Optional

class Database:
    def __init__(self, db_path: str = "marvel_rivals.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize the database with required tables"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Create users table with guild_id
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id INTEGER NOT NULL,
                    uid TEXT NOT NULL,
                    name TEXT NOT NULL,
                    last_game_id TEXT,
                    current_elo INTEGER,
                    current_level INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(guild_id, uid)
                )
            ''')
            
            # Create guild_config table for per-guild settings
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS guild_config (
                    guild_id INTEGER PRIMARY KEY,
                    notification_channel_id INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            conn.commit()
    
    def add_user(self, guild_id: int, uid: str, name: str, last_game_id: str, current_elo: int, current_level: int) -> bool:
        """Add a new user to track for a specific guild"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO users (guild_id, uid, name, last_game_id, current_elo, current_level)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (guild_id, uid, name, last_game_id, current_elo, current_level))
                conn.commit()
                return True
        except sqlite3.IntegrityError:
            # User already exists in this guild
            return False
    
    def remove_user(self, guild_id: int, name: str) -> bool:
        """Remove a user from tracking for a specific guild by display name"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM users WHERE guild_id = ? AND name = ?', (guild_id, name))
            conn.commit()
            return cursor.rowcount > 0
    
    def get_guild_users(self, guild_id: int) -> List[Dict]:
        """Get all tracked users for a specific guild"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT uid, name, last_game_id, current_elo, current_level 
                FROM users 
                WHERE guild_id = ?
            ''', (guild_id,))
            rows = cursor.fetchall()
            
            return [
                {
                    "uid": row[0],
                    "name": row[1],
                    "last_game_id": row[2],
                    "current_elo": row[3],
                    "current_level": row[4]
                }
                for row in rows
            ]
    
    def get_all_users(self) -> List[Dict]:
        """Get all tracked users across all guilds (for the check_matches task)"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT guild_id, uid, name, last_game_id, current_elo, current_level 
                FROM users
            ''')
            rows = cursor.fetchall()
            
            return [
                {
                    "guild_id": row[0],
                    "uid": row[1],
                    "name": row[2],
                    "last_game_id": row[3],
                    "current_elo": row[4],
                    "current_level": row[5]
                }
                for row in rows
            ]
    
    def update_user_match(self, guild_id: int, uid: str, name: str, last_game_id: str, current_elo: int, current_level: int):
        """Update user's last match and current stats for a specific guild by uid"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE users 
                SET name = ?, last_game_id = ?, current_elo = ?, current_level = ?
                WHERE guild_id = ? AND uid = ?
            ''', (name, last_game_id, current_elo, current_level, guild_id, uid))
            conn.commit()
    
    def user_exists(self, guild_id: int, name: str) -> bool:
        """Check if a user exists in a specific guild by display name"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT 1 FROM users WHERE guild_id = ? AND name = ?', (guild_id, name))
            return cursor.fetchone() is not None
    
    def set_guild_notification_channel(self, guild_id: int, channel_id: int):
        """Set the notification channel for a guild"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO guild_config (guild_id, notification_channel_id)
                VALUES (?, ?)
            ''', (guild_id, channel_id))
            conn.commit()
    
    def get_guild_notification_channel(self, guild_id: int) -> Optional[int]:
        """Get the notification channel ID for a guild"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT notification_channel_id FROM guild_config WHERE guild_id = ?', (guild_id,))
            result = cursor.fetchone()
            return result[0] if result else None
    
    def get_all_guild_configs(self) -> Dict[int, int]:
        """Get all guild notification channels"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT guild_id, notification_channel_id FROM guild_config')
            rows = cursor.fetchall()
            return {row[0]: row[1] for row in rows}

    def get_user_by_name(self, guild_id: int, name: str) -> Optional[Dict]:
        """Get a user by display name for a guild"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT uid, name, last_game_id, current_elo, current_level FROM users WHERE guild_id = ? AND name = ?', (guild_id, name))
            row = cursor.fetchone()
            if row:
                return {
                    "uid": row[0],
                    "name": row[1],
                    "last_game_id": row[2],
                    "current_elo": row[3],
                    "current_level": row[4]
                }
            return None

    def get_user_by_uid(self, guild_id: int, uid: str) -> Optional[Dict]:
        """Get a user by uid for a guild"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT uid, name, last_game_id, current_elo, current_level FROM users WHERE guild_id = ? AND uid = ?', (guild_id, uid))
            row = cursor.fetchone()
            if row:
                return {
                    "uid": row[0],
                    "name": row[1],
                    "last_game_id": row[2],
                    "current_elo": row[3],
                    "current_level": row[4]
                }
            return None

# Global database instance
db = Database() 