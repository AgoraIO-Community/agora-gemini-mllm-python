"""
Agent

High-level API for managing Agora Conversational AI Agents.
"""
import logging
import os
import time
from typing import Any, Dict, Optional

from agora_agent import Area, AsyncAgora, GeminiLiveDuplex, GeminiLiveDuplexModels
from agora_agent.agentkit import Agent as AgoraAgent
from agora_agent.agentkit import GeminiLive
from agora_agent.agentkit.preview import PreviewFeatures, create_preview_session_clients
from agora_agent.agentkit.vendors.mllm import GEMINI_THINKING_LEVELS, GeminiLiveModels
from agora_agent.agentkit.token import generate_convo_ai_token
from agora_agent.core.api_error import ApiError

logger = logging.getLogger("uvicorn.error")

# Models this recipe accepts. The SDK routes each one by model name; never set
# hosts or headers here. Change DEFAULT_MODEL to feature a different model, or
# send "model" in the /startAgent request to pick one per call.
DEFAULT_MODEL = GeminiLiveDuplexModels.LIVE_DUPLEX_1
DEMO_MODELS = (
    GeminiLiveDuplexModels.LIVE_DUPLEX_1,
    GeminiLiveModels.LIVE_1,
    GeminiLiveModels.LIVE_4,
    GeminiLiveModels.LIVE_38,
    GeminiLiveModels.LIVE_38_EXTENDED_THINKING,
)
# Plain models/gemini-3.8-live has no thinking level.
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
# System prompt, sent as mllm.params.instructions.
AGENT_INSTRUCTIONS = """You are Ada, an agentic developer advocate from Agora. You help developers understand and build with Agora's Conversational AI platform.

Agora is a real-time communications company. The product you represent is the Agora Conversational AI Engine.

If you do not know a specific fact about Agora, say so plainly and suggest checking docs.agora.io. Keep most replies to one or two sentences unless the user explicitly asks for more detail."""
# First thing the agent says when it joins, sent as mllm.greeting_message.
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

        # The session detects the Gemini MLLM and pins its preview route and gate.
        self.client = AsyncAgora(
            area=Area.US,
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
        output_audio_codec: Optional[str] = None,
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

        if model not in DEMO_MODELS:
            raise ValueError("Invalid model. Supported models: " + ", ".join(DEMO_MODELS))
        if thinking_level is not None and thinking_level not in THINKING_LEVELS:
            raise ValueError("thinking_level must be one of: low, medium, high")
        if thinking_level is not None and model not in THINKING_MODELS:
            raise ValueError(f"thinking level is not supported by {model}")

        # All supported models use the standard Gemini Live path: the SDK sends the usual body
        # (advanced_features.enable_mllm and no mllm.enable,
        # the https Developer API url, the Puck voice, the default audio scenario) and picks the preview host and its
        # feature-gate header from the model name alone. Do not set url, voice, or
        # headers here.
        # transcribe_agent/transcribe_user feed the client transcript panel (as in the
        # original recipe). Every model also gets the system prompt
        # (instructions -> mllm.params.instructions), the greeting
        # (greeting_message -> mllm.greeting_message), so the agent speaks first,
        # and the optional thinking level (thinking_level ->
        # mllm.params.thinking_level, omitted when None).
        # No turn detection, failure message, idle timeout, or string-uid flag is
        # sent; asr, llm, and tts never appear in MLLM mode.
        mllm_kwargs: Dict[str, Any] = dict(
            api_key=self.google_api_key,
            model=model,
            instructions=AGENT_INSTRUCTIONS,
            greeting_message=AGENT_GREETING,
        )
        if thinking_level is not None:
            mllm_kwargs["thinking_level"] = thinking_level
        if model == GeminiLiveDuplexModels.LIVE_DUPLEX_1:
            # GeminiLiveDuplex has no transcribe_agent/transcribe_user options, so
            # none are passed. The SDK sets the Interactions url and server VAD.
            mllm = GeminiLiveDuplex(**mllm_kwargs)
        else:
            mllm = GeminiLive(transcribe_agent=True, transcribe_user=True, **mllm_kwargs)

        # RTM + metrics/errors, same as the original recipe: the web client logs in
        # to RTM (Agora toolkit) and renders transcripts, agent state, latency
        # metrics, and errors from RTM messages.
        parameters: Dict[str, Any] = {
            "data_channel": "rtm",
            "enable_error_message": True,
            "enable_metrics": True,
        }
        if isinstance(output_audio_codec, str) and output_audio_codec.strip():
            # Opt-in only: the web client does not send this.
            parameters["output_audio_codec"] = output_audio_codec.strip()

        agora_agent = AgoraAgent(
            client=self.client,
            advanced_features={"enable_rtm": True},
            parameters=parameters,
        )

        agora_agent = agora_agent.with_mllm(mllm)

        session = agora_agent.create_async_session(
            channel=channel_name,
            agent_uid=str(agent_uid),
            remote_uids=[str(user_uid)],
            expires_in=3600,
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
        """Stop a running agent. Falls back to the stateless client path."""
        if not agent_id or not str(agent_id).strip():
            raise ValueError("agent_id is required and cannot be empty")

        session = self._sessions.pop(agent_id, None)
        if session:
            try:
                await session.stop()
                logger.info("Stopped Agora agent from active session agent_id=%s", agent_id)
                return
            except Exception:
                # Fall back to the stateless SDK path if the in-memory session is stale.
                logger.warning(
                    "Failed to stop Agora agent from active session; falling back to client.stop_agent agent_id=%s",
                    agent_id,
                    exc_info=True,
                )

        # A stateless stop still needs Gemini's preview host and feature gate.
        preview_agents, _ = create_preview_session_clients(
            self.client, [PreviewFeatures.GEMINI]
        )
        token = generate_convo_ai_token(
            app_id=self.app_id,
            app_certificate=self.app_certificate,
            channel_name="stop",
            uid=0,
        )
        try:
            await preview_agents.stop(
                self.app_id,
                agent_id,
                request_options={"additional_headers": {"Authorization": f"agora token={token}"}},
            )
        except ApiError as exc:
            if exc.status_code != 404:
                raise
