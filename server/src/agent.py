"""
Agent

High-level API for managing Agora Conversational AI Agents.
"""
import logging
import os
from typing import Any, Dict, Optional

from agora_agent import AsyncAgora, GeminiLiveDuplex, GeminiLiveDuplexModels
from agora_agent.agentkit import Agent as AgoraAgent
from agora_agent.agentkit import GeminiLive
from agora_agent.agentkit.vendors.mllm import GEMINI_THINKING_LEVELS, GeminiLiveModels

logger = logging.getLogger("uvicorn.error")

# v3 limits, checked before any request is sent.
MAX_CHANNEL_NAME_BYTES = 64
MAX_RTC_UID = 2147483647

# Models this recipe accepts. Every model starts as an ephemeral v3 session; the
# SDK adds the agora-feature: gemini header for the early access models
# (duplex, gemini-live-1, gemini-4-live). Never set hosts or headers here. Change DEFAULT_MODEL to feature a different model, or
# send "model" in the /startAgent request to pick one per call.
DEFAULT_MODEL = GeminiLiveDuplexModels.LIVE_DUPLEX_1
DEMO_MODELS = (
    GeminiLiveDuplexModels.LIVE_DUPLEX_1,
    GeminiLiveModels.LIVE_1,
    GeminiLiveModels.LIVE_4,
    GeminiLiveModels.LIVE_38,
    GeminiLiveModels.LIVE_38_EXTENDED_THINKING,
)
# Plain models/gemini-3.8-live has no thinking level (agora-agents 3.0.0b1 drops
# thinking_level for it), so the recipe rejects one.
# Gemini Live Duplex 1 uses its own GeminiLiveDuplex class (vendor gemini_duplex,
# Interactions API). It is English (en-US) only, server VAD only (the SDK always
# sends it), prebuilt voices only, and takes no conversation history or text
# input, so the recipe sets no voice, language, or Google Search for it.
THINKING_MODELS = frozenset({
    GeminiLiveDuplexModels.LIVE_DUPLEX_1,
    GeminiLiveModels.LIVE_1,
    GeminiLiveModels.LIVE_4,
    GeminiLiveModels.LIVE_38_EXTENDED_THINKING,
})
# Thinking levels, sent as mllm.params.thinking_level. None means
# "model default": the SDK omits the param.
THINKING_LEVELS = frozenset(GEMINI_THINKING_LEVELS)

# Agent persona, used for all supported models.
# Edit these two strings to change what the agent says first and how it behaves.
# The same text ships in the Next.js and Go versions of this recipe.
#
# System prompt, sent as agent.instructions.
AGENT_INSTRUCTIONS = """You are Ada, an agentic developer advocate from Agora. You help developers understand and build with Agora's Conversational AI platform.

Agora is a real-time communications company. The product you represent is the Agora Conversational AI Engine.

If you do not know a specific fact about Agora, say so plainly and suggest checking docs.agora.io. Keep most replies to one or two sentences unless the user explicitly asks for more detail."""
# First thing the agent says when it joins, sent as agent.greeting.
AGENT_GREETING = "Hi there! I'm Ada, your virtual assistant from Agora. How can I help?"


class Agent:
    """
    High-level wrapper for Agora Conversational AI Agent operations.
    
    Uses AgentSession for full lifecycle management (start/stop),
    which handles Token007 authentication automatically.
    """
    
    def __init__(self):
        self.app_id = os.getenv("AGORA_APP_ID")
        self.app_certificate = os.getenv("AGORA_APP_CERTIFICATE")

        self.google_api_key = os.getenv("GOOGLE_API_KEY")
        if not self.google_api_key:
            raise ValueError("GOOGLE_API_KEY is required for the Gemini Live provider")

        if not self.app_id or not self.app_certificate:
            raise ValueError("AGORA_APP_ID and AGORA_APP_CERTIFICATE are required")

        # v3 platform client (https://agents.api.agora.io). The session adds the
        # agora-feature: gemini header for early access models by itself.
        self.client = AsyncAgora(
            app_id=self.app_id,
            app_certificate=self.app_certificate,
        )

        # Track active sessions by agent_id
        self._sessions: Dict[str, Any] = {}

    async def start(
        self,
        channel_name: str,
        agent_uid: int,
        user_uid: int,
        model: str = DEFAULT_MODEL,
        thinking_level: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Start agent with the same default vendor chain as the Next.js quickstart."""
        if not channel_name or not str(channel_name).strip():
            raise ValueError("channel_name is required and cannot be empty")
        if agent_uid <= 0:
            raise ValueError("agent_uid is required and cannot be empty")
        if user_uid <= 0:
            raise ValueError("user_uid is required and cannot be empty")
        if len(channel_name.encode("utf-8")) > MAX_CHANNEL_NAME_BYTES:
            raise ValueError(f"channel_name must be at most {MAX_CHANNEL_NAME_BYTES} bytes")
        if agent_uid > MAX_RTC_UID or user_uid > MAX_RTC_UID:
            raise ValueError(f"agent_uid and user_uid must be at most {MAX_RTC_UID}")

        if model not in DEMO_MODELS:
            raise ValueError("Invalid model. Supported models: " + ", ".join(DEMO_MODELS))
        if thinking_level is not None and thinking_level not in THINKING_LEVELS:
            raise ValueError("thinking_level must be one of: low, medium, high")
        if thinking_level is not None and model not in THINKING_MODELS:
            raise ValueError(f"thinking level is not supported by {model}")

        # GeminiLive (vendor gemini) supplies the Developer API url and the Puck
        # voice; GeminiLiveDuplex (vendor gemini_duplex) supplies the Interactions
        # url and server VAD. Do not set url, voice, or headers here.
        # The system prompt and greeting are agent-level in v3 (agent.instructions,
        # agent.greeting), so the agent speaks first on every model. The optional
        # thinking level goes to mllm.params.thinking_level (omitted when None).
        # transcribe_agent/transcribe_user feed the client transcript panel.
        mllm_kwargs: Dict[str, Any] = dict(api_key=self.google_api_key, model=model)
        if thinking_level is not None:
            mllm_kwargs["thinking_level"] = thinking_level
        if model == GeminiLiveDuplexModels.LIVE_DUPLEX_1:
            # GeminiLiveDuplex has no transcribe_agent/transcribe_user options, so
            # none are passed.
            mllm = GeminiLiveDuplex(**mllm_kwargs)
        else:
            mllm = GeminiLive(transcribe_agent=True, transcribe_user=True, **mllm_kwargs)

        # v3 always delivers transcripts, agent state, metrics and errors over
        # RTM, so there are no parameters or advanced_features to set.
        agora_agent = AgoraAgent(
            client=self.client,
            instructions=AGENT_INSTRUCTIONS,
            greeting=AGENT_GREETING,
        ).with_mllm(mllm)

        session = agora_agent.create_async_session(
            channel=channel_name,
            agent_uid=str(agent_uid),
            remote_uids=[str(user_uid)],
            max_duration=3600,  # seconds; matches the one-hour client token
            audio_scenario="chorus",  # web client -> ultra-low-latency chorus profile
        )

        logger.info(
            "Starting Agora agent channel=%s agent_uid=%s user_uid=%s",
            channel_name,
            agent_uid,
            user_uid,
        )

        try:
            agent_id = await session.start()
        except Exception:
            logger.exception(
                "Failed to start Agora agent channel=%s agent_uid=%s user_uid=%s",
                channel_name,
                agent_uid,
                user_uid,
            )
            raise

        # Save session for later stop
        self._sessions[agent_id] = session

        logger.info(
            "Started Agora agent agent_id=%s channel=%s agent_uid=%s user_uid=%s",
            agent_id,
            channel_name,
            agent_uid,
            user_uid,
        )
        
        return {
            "agent_id": agent_id,
            "channel_name": channel_name,
            "status": "started",
        }

    async def stop(self, agent_id: str) -> None:
        """Stop a session. Succeeds if it has already ended or is already stopping."""
        if not agent_id or not str(agent_id).strip():
            raise ValueError("agent_id is required and cannot be empty")

        session = self._sessions.pop(agent_id, None)
        try:
            if session:
                await session.stop()
            else:
                # Not started by this process, for example after a restart. The
                # v3 stop (sessions/{id}:stop) needs no agora-feature header,
                # and the SDK treats 404 / 409 TaskNotRunning as already stopped.
                await self.client.stop_agent(agent_id)
        except Exception:
            # The agent may still be running. Keep the session so the caller can retry.
            if session:
                self._sessions[agent_id] = session
            logger.exception("Failed to stop Agora agent agent_id=%s", agent_id)
            raise
        logger.info("Stopped Agora agent agent_id=%s", agent_id)
