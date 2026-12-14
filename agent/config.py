"""Every provider and tunable lives here, so swapping a vendor is a one-line change."""

import os

import aiohttp
from livekit.agents import llm, tts
from livekit.plugins import deepgram, elevenlabs, groq, openai

AGENT_NAME = "lumi"  # must match the agentName the web app dispatches

# Public demo URL on free tiers: cap how long one visitor can hold a session.
MAX_SESSION_SECONDS = 10 * 60
IDLE_TIMEOUT_SECONDS = 3 * 60

# How many upcoming days the prompt lists with their dates, so the model looks up
# "next Friday" instead of computing it. 0 turns the calendar off (used to measure it:
# CALENDAR_DAYS=0 uv run pytest -m eval -k due_date).
CALENDAR_DAYS = int(os.getenv("CALENDAR_DAYS", "14"))
# How many recent chat items (messages, tool calls, tool results) each LLM request
# carries. A task turn is about four items, so this is the last five to ten turns:
# enough for "undo" and "which one?" follow-ups.
MAX_HISTORY_ITEMS = 20
# Notes are cut to this many characters in the prompt: enough to tell tasks apart,
# without paying for long notes on every request.
NOTES_PREVIEW_CHARS = 60
# Every saved fact is in every LLM request's prompt, so the memory is capped: 20 facts
# of up to 40 + 120 characters is at most ~800 tokens per request on a 200K-a-day quota.
# The count is only checked for typed edits: speaking 20 facts takes a while, pasting doesn't.
MAX_FACTS = 20
MAX_FACT_KEY_CHARS = 40
MAX_FACT_VALUE_CHARS = 120

# Tavily web search. Free tier: 1,000 credits a month; a basic search costs 1.
SEARCH_URL = "https://api.tavily.com/search"
# The user is waiting in silence while this runs; better a quick "couldn't get it".
# A basic search with an answer usually takes 1-3 s.
SEARCH_TIMEOUT_SECONDS = 5
# What the model reads back is cut short: it is re-sent on every later request, and
# the 8K tokens/min free tier counts it. The board's notes keep the longer version.
SEARCH_SPOKEN_CHARS = 300
SEARCH_NOTES_CHARS = 600
SEARCH_SOURCES = 2  # source links saved with each answer, so it can be checked

# Checked 2026-11-11: llama-3.3-70b is no longer offered. gpt-oss-120b made correct tool
# calls in testing.
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
# Groq's free caps (8K tokens/min, 200K tokens/day) are per model, so a backup Groq
# model adds a full day of capacity before we reach Gemini. gpt-oss-20b passed our
# hardest evals 6/6 at ~0.3 s (2026-11-12). qwen3.8-27b was dropped despite the extra
# capacity: it sent create_task with priority and date null in 6/6 runs, then told the
# user they were set. A wrong change confirmed out loud is worse than a slow answer.
GROQ_BACKUP_MODELS = ["openai/gpt-oss-20b"]
# Flash-Lite, not Flash: on the free tier Flash allows ~20 requests/day, Flash-Lite ~500.
# The "-latest" alias follows Google's current Flash-Lite, so a model retirement can't break us.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest")
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
TTS_VOICE = os.getenv("TTS_VOICE", "aura-2-andromeda-en")

# ElevenLabs is Lumi's voice while its free credits last; Aura is the voice otherwise.
# Flash, not Multilingual: ~75 ms to first audio, and half the credits per character.
# Unlike Aura, it reports when each word is spoken, so the read-along highlight follows
# the real audio instead of LiveKit's estimate from the speech rate.
ELEVEN_MODEL = "eleven_flash_v2_5"
# The free plan's API can't use Voice Library voices, only premade ones and voices you
# design or clone in your own account. This default is the plugin's own premade voice.
ELEVEN_VOICE_ID = os.getenv("ELEVEN_VOICE_ID", "hpp4J3VqNfWAUOO0d1Us")
ELEVEN_SUBSCRIPTION_URL = "https://api.elevenlabs.io/v1/user/subscription"
# A session starts on ElevenLabs only if this many credits are left: ~2,000 Flash
# characters (half a credit each on the free plan), about two minutes of speech. That is
# a margin so a session doesn't run out halfway and lose its voice; Lumi's replies are
# one or two short sentences.
ELEVEN_MIN_CREDITS_LEFT = 1_000
# The check runs while the database connects, so it rarely adds to startup. If
# ElevenLabs is slow or down, Lumi speaks with Aura rather than make the user wait.
ELEVEN_CHECK_TIMEOUT_SECONDS = 2


def build_stt() -> deepgram.STT:
    return deepgram.STT(model="nova-3", language="en-US")


def build_llm() -> llm.LLM:
    # Temperature 0 keeps evals stable; the persona comes from the prompt, not randomness.
    # FallbackAdapter moves down the list when a model errors or rate-limits (free-tier
    # risk). Gemini speaks the OpenAI API, so the OpenAI plugin covers it, no extra package.
    return llm.FallbackAdapter(
        [
            # gpt-oss "thinks" before answering; low effort keeps that to a few tokens,
            # which matters for latency and the 8K tokens/min free-tier cap.
            groq.LLM(model=GROQ_MODEL, temperature=0, reasoning_effort="low"),
            *[
                groq.LLM(model=m, temperature=0, reasoning_effort="low")
                for m in GROQ_BACKUP_MODELS
            ],
            openai.LLM(
                model=GEMINI_MODEL,
                base_url=GEMINI_BASE_URL,
                api_key=os.getenv("GEMINI_API_KEY"),
                temperature=0,
                # Flash-Lite thinks by default: first token took 2-7.6 s (2026-11-12).
                # "low" usually cuts that to ~2 s, though the free tier is erratic.
                reasoning_effort="low",
            ),
        ],
        # Groq's rate-limit errors come back instantly, so this limit only matters for a
        # slow provider: Gemini's free tier took 0.8-30 s for the same prompt
        # (2026-11-12). A slow last-resort answer beats none; the default is 5 s.
        attempt_timeout=10,
    )


# Gemini rejects a turn whose tool calls lack a "thought signature" (found 2026-11-12:
# HTTP 400 "Function call is missing a thought_signature"). Gemini signs its own calls,
# but calls made by Groq have none, so falling back to Gemini in the middle of a tool
# turn would fail exactly when Groq is rate-limited. Google documents this placeholder
# for tool calls that came from another model; Groq ignores the field.
GEMINI_PLACEHOLDER_SIGNATURE = "skip_thought_signature_validator"


def sign_tool_calls_for_gemini(chat_ctx: llm.ChatContext) -> None:
    for item in chat_ctx.items:
        if item.type == "function_call" and "google" not in item.extra:
            item.extra["google"] = {"thought_signature": GEMINI_PLACEHOLDER_SIGNATURE}


async def elevenlabs_credits_left() -> int | None:
    """Credits left this month on the ElevenLabs account, or None if there is no key or
    ElevenLabs didn't answer. Asked once per session, to choose the voice."""
    key = os.getenv("ELEVEN_API_KEY")
    if not key:
        return None
    timeout = aiohttp.ClientTimeout(total=ELEVEN_CHECK_TIMEOUT_SECONDS)
    try:
        async with (
            aiohttp.ClientSession(timeout=timeout) as http,
            http.get(ELEVEN_SUBSCRIPTION_URL, headers={"xi-api-key": key}) as resp,
        ):
            resp.raise_for_status()
            plan = await resp.json()
        # Named "character" by the API, but on the current plans they count credits.
        return plan["character_limit"] - plan["character_count"]
    except (aiohttp.ClientError, TimeoutError, KeyError, TypeError, ValueError):
        return None


def use_elevenlabs(credits_left: int | None) -> bool:
    return credits_left is not None and credits_left >= ELEVEN_MIN_CREDITS_LEFT


# One voice per session, chosen at the start. Not a tts.FallbackAdapter: the adapter
# keeps word timings only if every voice in it has them, and Aura doesn't, so a
# fallback to Aura would lose the exact read-along timing for every session.
def build_tts(elevenlabs_voice: bool) -> tts.TTS:
    if elevenlabs_voice:
        return elevenlabs.TTS(model=ELEVEN_MODEL, voice_id=ELEVEN_VOICE_ID)
    return deepgram.TTS(model=TTS_VOICE)
