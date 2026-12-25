import os
import shutil
import asyncio
from collections import deque
import discord
from discord.ext import commands
from dotenv import load_dotenv
import imageio_ffmpeg
import yt_dlp

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SONG_QUEUES = {}

def extract(query):
    opts = {"format": "bestaudio", "noplaylist": True, "quiet": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.extract_info(query, download=False)

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

def play_next(vc):
    queue = SONG_QUEUES.get(vc.guild.id)
    if not queue or not vc.is_connected() or vc.is_playing() or vc.is_paused():
        return
    url, title = queue.popleft()
    log = open("ffmpeg.log", "w")
    source = discord.FFmpegOpusAudio(
        url, executable=FFMPEG, stderr=log, options="-vn -loglevel info",
        before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5")

    def finished(error):
        print(f"Finished: {title} | error: {error}")
        bot.loop.call_soon_threadsafe(play_next, vc)

    print(f"Starting: {title}")
    vc.play(source, after=finished)

@bot.tree.command(name="play", description="Play a song or add it to the queue")
async def play(interaction: discord.Interaction, song_query: str):
    await interaction.response.defer()
    if interaction.user.voice is None:
        await interaction.followup.send("Join a voice channel first.")
        return
    try:
        results = await asyncio.to_thread(extract, "ytsearch1:" + song_query)
        track = results["entries"][0]
    except Exception as e:
        print(e)
        await interaction.followup.send("Couldn't get that song.")
        return
    vc = interaction.guild.voice_client or await interaction.user.voice.channel.connect()
    SONG_QUEUES.setdefault(interaction.guild.id, deque()).append((track["url"], track["title"]))
    await interaction.followup.send(f"Added: {track['title']}")
    play_next(vc)

@bot.tree.command(name="skip", description="Skip the current song")
async def skip(interaction: discord.Interaction):
    if interaction.guild.voice_client:
        interaction.guild.voice_client.stop()
    await interaction.response.send_message("Skipped.")

@bot.tree.command(name="stop", description="Clear the queue and leave")
async def stop(interaction: discord.Interaction):
    SONG_QUEUES.pop(interaction.guild.id, None)
    if interaction.guild.voice_client:
        await interaction.guild.voice_client.disconnect()
    await interaction.response.send_message("Stopped.")

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"{bot.user} is online!")

@bot.tree.command(name="queue", description="Show upcoming songs")
async def show_queue(interaction: discord.Interaction):
    songs = SONG_QUEUES.get(interaction.guild.id)
    if not songs:
        await interaction.response.send_message("The queue is empty.")
        return
    lines = [f"{i}. {title}" for i, (url, title) in enumerate(songs, 1)]
    await interaction.response.send_message("\n".join(lines[:15]))

bot.run(TOKEN)