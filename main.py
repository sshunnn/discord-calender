import os
import discord
from discord.ext import commands
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
TOKEN = os.getenv('DISCORD_TOKEN')

# Bot setup
intents = discord.Intents.default()
intents.message_content = True  # Required for commands if not using slash completely
bot = commands.Bot(command_prefix='!', intents=intents)

@bot.event
async def on_ready():
    print(f'Logged in as {bot.user} (ID: {bot.user.id})')
    print('------')

    # Load cogs
    try:
        bot.load_extension('cogs.scheduler')
        print("Loaded extension: cogs.scheduler")
    except Exception as e:
        print(f"Failed to load extension cogs.scheduler: {type(e).__name__}: {e}")
        
    # Sync commands for slash commands
    try:
        await bot.sync_commands()
        print("Synced slash commands")
    except Exception as e:
        print(f"Failed to sync commands: {e}")

@bot.command()
async def ping(ctx):
    await ctx.send("Pong! 🏓 (Bot is working!)")

@bot.event
async def on_message(message):
    if message.author == bot.user:
        return
    print(f"Message received from {message.author}: {message.content}")
    await bot.process_commands(message)

if __name__ == '__main__':
    if not TOKEN:
        print("Error: DISCORD_TOKEN not found in .env")
    else:
        try:
            bot.run(TOKEN)
        except discord.errors.PrivilegedIntentsRequired:
            print("❌ エラー: Privileged Intents (特権インテント) が無効です。")
            print("Discord Developer Portal の Bot 設定ページで 'Message Content Intent' を ON にして保存してください。")
            print("URL: https://discord.com/developers/applications")
        except Exception as e:
            print(f"❌ 予期せぬエラーが発生しました: {e}")
