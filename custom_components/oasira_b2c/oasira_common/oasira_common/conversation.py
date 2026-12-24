"""Conversation platform for the Oasira AI assistant."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Literal

import aiohttp

from homeassistant.components.conversation import (
    ConversationEntity,
    ConversationEntityFeature,
    ConversationInput,
    ConversationResult,
    HOME_ASSISTANT_AGENT,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import intent
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, NAME

_LOGGER = logging.getLogger(__name__)

# Oasira AI agent backend (same service used by Oasira STT).
DEFAULT_AGENT_BASE_URL = "https://agent.oasira.ai"
AGENT_CHAT_PATH = "/v1/chat/completions"
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=60)
MAX_HISTORY_MESSAGES = 20


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Oasira conversation entity."""
    data = hass.data.get(DOMAIN, {})
    async_add_entities([OasiraConversationEntity(config_entry, data)])


class OasiraConversationEntity(ConversationEntity):
    """Oasira AI assistant backed by the Oasira agent service."""

    _attr_has_entity_name = True
    _attr_name = "Oasira Assistant"
    _attr_supported_features = ConversationEntityFeature.CONTROL

    def __init__(self, entry: ConfigEntry, data: dict[str, Any]) -> None:
        """Initialize the conversation entity."""
        self._entry = entry
        self._data = data
        self._attr_unique_id = f"{DOMAIN}_{entry.entry_id}_conversation"
        self._history: dict[str, list[dict[str, str]]] = {}

    @property
    def supported_languages(self) -> list[str] | Literal["*"]:
        """Return supported languages."""
        return "*"

    @property
    def device_info(self) -> dict[str, Any]:
        """Return device information to link this entity to the integration."""
        return {
            "identifiers": {(DOMAIN, NAME)},
            "name": NAME,
            "manufacturer": NAME,
            "model": "Oasira AI Assistant",
        }

    @property
    def available(self) -> bool:
        """Return True when we have enough information to call the agent."""
        return bool(self._system_id() or self._data.get("api_key"))

    def _system_id(self) -> str | None:
        """Return the best available system/home identifier for the agent."""
        for key in ("systemid", "system_id", "home_id", "node_id"):
            value = self._data.get(key) or self._entry.data.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        return None

    def _agent_base_url(self) -> str:
        """Return the agent base URL.

        Prefers an explicitly configured agent URL, otherwise uses the known
        Oasira agent host. Falls back to the configured API URL only as a last
        resort.
        """
        for key in ("agent_url", "agent_api_url"):
            value = self._data.get(key) or self._entry.data.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip().rstrip("/")
        return DEFAULT_AGENT_BASE_URL

    async def async_process(self, user_input: ConversationInput) -> ConversationResult:
        """Process a user utterance by forwarding it to the Oasira AI agent."""
        intent_response = intent.IntentResponse(language=user_input.language)
        conversation_id = user_input.conversation_id or ""

        text = (user_input.text or "").strip()
        if not text:
            intent_response.async_set_speech("I didn't catch that. Please try again.")
            return ConversationResult(
                response=intent_response, conversation_id=conversation_id
            )

        ha_response = await self._async_process_home_assistant_intent(user_input)
        if ha_response is not None:
            response = ha_response.get("response", {})
            speech = response.get("speech", {}).get("plain", {}).get("speech")
            intent_response.async_set_speech(
                speech if isinstance(speech, str) and speech else "Done."
            )
            return ConversationResult(
                response=intent_response,
                conversation_id=ha_response.get("conversation_id")
                or conversation_id,
            )

        messages = self._history.setdefault(conversation_id, [])
        messages.append({"role": "user", "content": text})

        try:
            reply = await self._async_call_agent(text, messages, user_input, conversation_id)
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001 - surface a friendly assistant error
            _LOGGER.exception("Error calling Oasira AI agent: %s", err)
            # Drop the failed user turn so history doesn't get stuck.
            if messages and messages[-1].get("role") == "user":
                messages.pop()
            detail = str(err)
            # Keep spoken error short/safe; full detail is in logs.
            short = detail[:160] if detail else "unknown error"
            intent_response.async_set_error(
                intent.IntentResponseErrorCode.UNKNOWN,
                f"Sorry, I couldn't reach the Oasira AI agent. ({short})",
            )
            return ConversationResult(
                response=intent_response, conversation_id=conversation_id
            )

        reply_text = (reply.get("response") or "").strip() or (
            "Sorry, the Oasira AI agent returned an empty response."
        )
        conversation_id = reply.get("conversation_id") or conversation_id

        # Keep local history aligned with the agent response.
        if reply.get("messages") and isinstance(reply["messages"], list):
            self._history[conversation_id] = [
                m
                for m in reply["messages"]
                if isinstance(m, dict) and "role" in m and "content" in m
            ][-MAX_HISTORY_MESSAGES:]
        else:
            messages.append({"role": "assistant", "content": reply_text})
            self._history[conversation_id] = messages[-MAX_HISTORY_MESSAGES:]

        intent_response.async_set_speech(reply_text)
        return ConversationResult(
            response=intent_response, conversation_id=conversation_id
        )

    async def _async_process_home_assistant_intent(
        self, user_input: ConversationInput
    ) -> dict[str, Any] | None:
        """Run recognized Home Assistant intents, returning None when unmatched."""
        service_data: dict[str, str] = {
            "text": user_input.text,
            "language": user_input.language,
            "agent_id": HOME_ASSISTANT_AGENT,
        }
        if user_input.conversation_id:
            service_data["conversation_id"] = user_input.conversation_id

        result = await self.hass.services.async_call(
            "conversation",
            "process",
            service_data,
            blocking=True,
            context=user_input.context,
            return_response=True,
        )
        response = result.get("response", {}) if isinstance(result, dict) else {}
        error = response.get("error", {}) if isinstance(response, dict) else {}
        if (
            isinstance(error, dict)
            and error.get("code")
            == intent.IntentResponseErrorCode.NO_INTENT_MATCH.value
        ):
            return None
        return result if isinstance(result, dict) else {}

    async def _async_call_agent(
        self,
        text: str,
        messages: list[dict[str, str]],
        user_input: ConversationInput,
        conversation_id: str,
    ) -> dict[str, Any]:
        """Call the Oasira AI agent backend and return a normalized response."""
        session = async_get_clientsession(self.hass)
        system_id = self._system_id()
        api_key = self._data.get("api_key") or self._entry.data.get("api_key")
        agent_base = self._agent_base_url()

        # Request payload: OpenAI-compatible messages plus Oasira context.
        payload: dict[str, Any] = {
            "model": "oasira",
            "messages": messages[-MAX_HISTORY_MESSAGES:],
            "message": text,
            "conversation_id": conversation_id,
            "language": user_input.language,
            "home_id": self._data.get("home_id") or self._entry.data.get("home_id"),
            "node_id": self._data.get("node_id") or self._entry.data.get("node_id"),
            "agent_id": user_input.agent_id,
            "device_id": user_input.device_id,
            "stream": False,
        }

        base_headers: dict[str, str] = {"Content-Type": "application/json"}
        auth_headers = dict(base_headers)
        if isinstance(api_key, str) and api_key:
            auth_headers["Authorization"] = f"Bearer {api_key}"

        # Candidate endpoints in priority order.
        # Each candidate is (url, params, headers).
        candidates: list[tuple[str, dict[str, str], dict[str, str]]] = []

        # Primary: Oasira agent service (same host as Oasira STT).
        # The agent identifies the system via systemid query param (no hub bearer token).
        # Try multiple IDs because B2C hub installs may not use a B2B "systemid".
        seen_ids: set[str] = set()
        for key in ("systemid", "system_id", "home_id", "node_id"):
            value = self._data.get(key) or self._entry.data.get(key)
            if isinstance(value, str) and value.strip() and value not in seen_ids:
                seen_ids.add(value)
                candidates.append(
                    (f"{agent_base}{AGENT_CHAT_PATH}", {"systemid": value.strip()}, base_headers)
                )
        if not seen_ids:
            candidates.append((f"{agent_base}{AGENT_CHAT_PATH}", {}, base_headers))

        # Fallback: some deployments expose the agent on the configured API URL.
        api_url = (self._data.get("api_url") or self._entry.data.get("api_url") or "").rstrip("/")
        if api_url and api_url != agent_base:
            for path in ("/api/agent/chat", "/api/ingest/agent/chat", "/v1/agent/chat"):
                candidates.append((f"{api_url}{path}", {}, auth_headers))

        last_error: Exception | None = None
        for url, params, headers in candidates:
            try:
                data = await self._async_post_json(session, url, headers, params, payload)
                return self._normalize_response(data)
            except Exception as err:  # noqa: BLE001 - try next candidate
                last_error = err
                _LOGGER.debug("Oasira agent candidate failed (%s params=%s): %s", url, params, err)

        assert last_error is not None
        raise last_error

    async def _async_post_json(
        self,
        session: aiohttp.ClientSession,
        url: str,
        headers: dict[str, str],
        params: dict[str, str],
        payload: dict[str, Any],
    ) -> Any:
        """POST JSON and return parsed data, raising on HTTP errors."""
        async with session.post(
            url,
            json=payload,
            headers=headers,
            params=params or None,
            timeout=REQUEST_TIMEOUT,
        ) as response:
            body = await response.text()
            if response.status >= 400:
                raise RuntimeError(
                    f"HTTP {response.status} from {url}: {body[:300]}"
                )
            if not body:
                return {}
            try:
                return await response.json(content_type=None)
            except Exception:
                # Some backends may return plain text.
                return {"response": body}

    @staticmethod
    def _normalize_response(data: Any) -> dict[str, Any]:
        """Normalize common agent response shapes into {'response': ...}."""
        if isinstance(data, str):
            return {"response": data}
        if not isinstance(data, dict):
            raise RuntimeError("Unexpected response type from Oasira AI agent")

        # OpenAI-compatible chat completions.
        choices = data.get("choices")
        if isinstance(choices, list) and choices:
            first = choices[0] or {}
            if isinstance(first, dict):
                message = first.get("message")
                if isinstance(message, dict):
                    content = message.get("content")
                    if isinstance(content, str) and content.strip():
                        data.setdefault("response", content)
                text = first.get("text")
                if isinstance(text, str) and text.strip():
                    data.setdefault("response", text)

        if "response" not in data:
            for key in ("reply", "message", "text", "output", "answer", "content"):
                value = data.get(key)
                if isinstance(value, str) and value.strip():
                    data["response"] = value
                    break

        # Some APIs nest response content.
        if "response" not in data:
            resp = data.get("data")
            if isinstance(resp, dict):
                for key in ("response", "reply", "message", "text", "content"):
                    value = resp.get(key)
                    if isinstance(value, str) and value.strip():
                        data["response"] = value
                        break

        if "response" not in data:
            raise RuntimeError(
                f"Oasira AI agent response did not contain a reply: {str(data)[:300]}"
            )
        return data
