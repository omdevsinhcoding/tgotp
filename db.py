import os
import asyncpg
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

async def get_connection():
    return await asyncpg.connect(DATABASE_URL)

async def check_user(user_id: int, username: str):
    conn = await get_connection()
    try:
        exists = await conn.fetchval('SELECT 1 FROM users WHERE id = $1', user_id)
        if not exists:
            await conn.execute('INSERT INTO users (id, username) VALUES ($1, $2)', user_id, username)
    finally:
        await conn.close()

async def get_user(user_id: int):
    conn = await get_connection()
    try:
        return await conn.fetchrow('SELECT * FROM users WHERE id = $1', user_id)
    finally:
        await conn.close()

async def get_panels():
    conn = await get_connection()
    try:
        # returns list of panels
        records = await conn.fetch('SELECT * FROM panels ORDER BY id')
        return [dict(r) for r in records]
    finally:
        await conn.close()

async def add_panel(name: str):
    conn = await get_connection()
    try:
        await conn.execute('INSERT INTO panels (name) VALUES ($1) ON CONFLICT DO NOTHING', name)
    finally:
        await conn.close()

async def delete_panel(panel_id: int):
    conn = await get_connection()
    try:
        await conn.execute('DELETE FROM panels WHERE id = $1', panel_id)
    finally:
        await conn.close()

async def get_numbers_by_panel(panel_id: int):
    conn = await get_connection()
    try:
        records = await conn.fetch('SELECT * FROM numbers WHERE panel_id = $1 ORDER BY id DESC', panel_id)
        return [dict(r) for r in records]
    finally:
        await conn.close()

async def get_channels():
    conn = await get_connection()
    try:
        records = await conn.fetch('SELECT * FROM channels')
        return [dict(r) for r in records]
    finally:
        await conn.close()

async def add_channel(channel_id: int, url: str):
    conn = await get_connection()
    try:
        await conn.execute('INSERT INTO channels (channel_id, channel_url) VALUES ($1, $2) ON CONFLICT DO NOTHING', channel_id, url)
    finally:
        await conn.close()

async def remove_channel(channel_id: int):
    conn = await get_connection()
    try:
        await conn.execute('DELETE FROM channels WHERE channel_id = $1', channel_id)
    finally:
        await conn.close()

async def log_broadcast(message: str):
    conn = await get_connection()
    try:
        await conn.execute('INSERT INTO broadcast_logs (message) VALUES ($1)', message)
    finally:
        await conn.close()

async def get_total_users():
    conn = await get_connection()
    try:
        return await conn.fetchval('SELECT COUNT(*) FROM users')
    finally:
        await conn.close()

async def get_panel_stats(panel_id: int):
    conn = await get_connection()
    try:
        total = await conn.fetchval('SELECT COUNT(*) FROM numbers WHERE panel_id = $1', panel_id)
        online = await conn.fetchval('SELECT COUNT(*) FROM numbers WHERE panel_id = $1 AND status = $2', panel_id, 'online')
        offline = await conn.fetchval('SELECT COUNT(*) FROM numbers WHERE panel_id = $1 AND status = $2', panel_id, 'offline')
        return total or 0, online or 0, offline or 0
    finally:
        await conn.close()
