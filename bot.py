import os
import discord
from aiohttp import web
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

DISCORD_TOKEN = os.environ["DISCORD_TOKEN"]
ai = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

MODEL = "gemini-2.5-flash"
SYSTEM_PROMPT = (
    "You are kingtherace, a friendly, confident Discord bot. "
    "Keep replies short and conversational (under 1500 characters). "
    "You're talking in a Discord server with multiple people; "
    "messages are prefixed with the speaker's name."
)

intents = discord.Intents.default()
intents.message_content = True
bot = discord.Client(intents=intents)

history: dict[int, list[types.Content]] = {}
MAX_TURNS = 20


@bot.event
async def setup_hook():
    app = web.Application()

    async def alive(_request):
        return web.Response(text="kingtherace is alive")

    app.router.add_get("/", alive)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    await web.TCPSite(runner, "0.0.0.0", port).start()


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} (kingtherace is online)")


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    is_dm = message.guild is None
    mentioned = bot.user in message.mentions
    if not (is_dm or mentioned):
        return

    text = message.content.replace(f"<@{bot.user.id}>", "").strip() or "hey"

    convo = history.setdefault(message.channel.id, [])
    convo.append(
        types.Content(
            role="user",
            parts=[types.Part(text=f"{message.author.display_name}: {text}")],
        )
    )
    del convo[:-MAX_TURNS]
    while convo and convo[0].role != "user":
        convo.pop(0)

    async with message.channel.typing():
        try:
            resp = await ai.aio.models.generate_content(
                model=MODEL,
                contents=convo,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    max_output_tokens=500,
                ),
            )
            reply = (resp.text or "").strip() or "..."
        except Exception as e:
            print("API error:", e)
            reply = "My brain glitched for a sec. Try again!"

    convo.append(types.Content(role="model", parts=[types.Part(text=reply)]))
    await message.reply(reply[:2000], mention_author=False)


bot.run(DISCORD_TOKEN)
