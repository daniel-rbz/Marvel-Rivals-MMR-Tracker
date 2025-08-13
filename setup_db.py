#!/usr/bin/env python3
"""
Simple setup script to initialize the database
"""

from database import db

def main():
    print("=== Marvel Rivals Tracker Database Setup ===")
    print()
    
    # Initialize database
    print("Initializing database...")
    db.init_database()
    print("Database initialized successfully!")
    print("Database file 'marvel_rivals.db' has been created")
    print()
    print("=== Setup Complete ===")
    print("You can now run your bot with: python bot.py")
    print()
    print("Features:")
    print("- Each Discord server can have its own notification channel")
    print("- Each server can track its own list of players")
    print("- All data is stored in SQLite database")
    print("- Config (API keys) remains in config.json")

if __name__ == "__main__":
    main() 