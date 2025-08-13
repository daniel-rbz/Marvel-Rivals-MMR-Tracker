#!/usr/bin/env python3
"""
Quick script to reset all last_game_id values to "0" for testing
"""

import sqlite3

def reset_last_game_ids():
    with sqlite3.connect("marvel_rivals.db") as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET last_game_id = '0'")
        conn.commit()
        print(f"Reset last_game_id to '0' for {cursor.rowcount} users")

if __name__ == "__main__":
    reset_last_game_ids() 