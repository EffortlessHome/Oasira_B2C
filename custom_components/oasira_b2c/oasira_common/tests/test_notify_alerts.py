import ast
import asyncio
import logging
import types
import unittest
from pathlib import Path
from uuid import UUID, uuid4


class HomeAssistantError(Exception):
    pass


class ClientError(Exception):
    pass


class Response:
    def __init__(self, status=201, body=""):
        self.status = status
        self.body = body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def text(self):
        return self.body


class Session:
    def __init__(self):
        self.requests = []
        self.response = Response()
        self.service_descriptions = []

    def post(self, url, **kwargs):
        self.requests.append((url, kwargs))
        return self.response


class Services:
    def has_service(self, domain, name):
        return False

    def async_register(self, domain, name, handler, schema):
        self.handler = handler


def load_notification_setup(session):
    path = Path(__file__).resolve().parents[1] / "oasira_common" / "b2c.py"
    tree = ast.parse(path.read_text())
    function = next(
        node for node in tree.body
        if isinstance(node, ast.AsyncFunctionDef)
        and node.name == "async_setup_notification_service"
    )
    module = ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[]))
    vol = types.SimpleNamespace(
        Schema=lambda value, **kwargs: value,
        Required=lambda value: value,
        Optional=lambda value: value,
        ALLOW_EXTRA=object(),
    )
    namespace = {
        "HomeAssistant": object,
        "ServiceCall": object,
        "Any": object,
        "DOMAIN": "oasira_b2c",
        "ATTR_MESSAGE": "message",
        "ATTR_TITLE": "title",
        "ATTR_DATA": "data",
        "_LOGGER": logging.getLogger(__name__),
        "HomeAssistantError": HomeAssistantError,
        "uuid4": uuid4,
        "asyncio": asyncio,
        "aiohttp": types.SimpleNamespace(
            ClientError=ClientError, ClientTimeout=lambda **kwargs: kwargs
        ),
        "async_get_clientsession": lambda hass: session,
        "async_set_service_schema": lambda hass, domain, name, schema:
            session.service_descriptions.append((domain, name, schema)),
        "vol": vol,
        "cv": types.SimpleNamespace(string=str),
    }
    exec(compile(module, str(path), "exec"), namespace)
    return namespace["async_setup_notification_service"]


class NotificationAlertsTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.session = Session()
        self.entry = types.SimpleNamespace(reauth_calls=0)

        def reauth(hass):
            self.entry.reauth_calls += 1

        self.entry.async_start_reauth = reauth
        self.hass = types.SimpleNamespace(
            data={"oasira_b2c": {
                "api_url": "https://example.test/",
                "api_key": "test-key",
                "config_entry": self.entry,
            }},
            services=Services(),
        )
        await load_notification_setup(self.session)(self.hass)

    async def send(self, **data):
        await self.hass.services.handler(types.SimpleNamespace(data=data))

    async def test_ui_description_matches_registered_fields(self):
        [(domain, name, description)] = self.session.service_descriptions
        self.assertEqual((domain, name), ("notify", "oasira"))
        fields = description["fields"]
        self.assertEqual(set(fields), {"message", "title", "data"})
        self.assertTrue(fields["message"]["required"])
        self.assertFalse(fields["title"].get("required", False))
        self.assertFalse(fields["data"].get("required", False))
        self.assertEqual(fields["message"]["selector"], {"text": {"multiline": True}})
        self.assertEqual(fields["title"]["selector"], {"text": {}})
        self.assertEqual(fields["data"]["selector"], {"object": {}})
        self.assertEqual(
            fields["data"]["example"],
            {
                "kind": "security",
                "media_url": "https://example.com/recording.mp4",
                "media_source": "media-source://media_source/local/recording.mp4",
            },
        )

    async def test_existing_service_description_is_not_overwritten(self):
        self.session.service_descriptions.clear()
        self.hass.services.has_service = lambda domain, name: True
        await load_notification_setup(self.session)(self.hass)
        self.assertEqual(self.session.service_descriptions, [])

    async def test_missing_credentials_do_not_register_description(self):
        self.session.service_descriptions.clear()
        self.hass.data["oasira_b2c"].pop("api_key")
        await load_notification_setup(self.session)(self.hass)
        self.assertEqual(self.session.service_descriptions, [])

    async def test_posts_new_alerts_with_title_and_kind(self):
        await self.send(
            title="Animal detected",
            message="Camera detected an animal.",
            data={"kind": "security"},
        )
        await self.send(message="Another event")
        url, request = self.session.requests[0]
        self.assertEqual(url, "https://example.test/api/ingest/alerts")
        self.assertEqual(request["headers"]["Authorization"], "Bearer test-key")
        alert = request["json"]["alerts"][0]
        self.assertEqual(
            {key: value for key, value in alert.items() if key != "external_id"},
            {
                "type": "security",
                "severity": "medium",
                "description": "Animal detected: Camera detected an animal.",
                "status": "active",
            },
        )
        UUID(alert["external_id"])
        other = self.session.requests[1][1]["json"]["alerts"][0]
        self.assertEqual(other["type"], "device")
        self.assertEqual(other["description"], "Another event")
        self.assertNotEqual(alert["external_id"], other["external_id"])
        self.assertNotIn("media_url", alert)
        self.assertNotIn("media_url", other)
        self.assertNotIn("media_source", alert)
        self.assertNotIn("media_source", other)

    async def test_media_url_is_forwarded_to_alert(self):
        await self.send(
            message="Animal detected",
            data={"kind": "security", "media_url": " https://example.com/clip.mp4 "},
        )
        alert = self.session.requests[0][1]["json"]["alerts"][0]
        self.assertEqual(alert["media_url"], "https://example.com/clip.mp4")
        self.assertEqual(alert["type"], "security")

    async def test_invalid_media_url_is_rejected(self):
        for value in (None, "", "   ", 42, []):
            with self.subTest(value=value):
                with self.assertRaisesRegex(HomeAssistantError, "data.media_url"):
                    await self.send(message="Alert", data={"media_url": value})
        self.assertEqual(self.session.requests, [])

    async def test_media_source_is_forwarded_to_alert(self):
        source = "media-source://media_source/local/recording.mp4"
        await self.send(
            message="Animal detected",
            data={
                "kind": "security",
                "media_url": "https://example.com/recording.mp4",
                "media_source": f" {source} ",
            },
        )
        alert = self.session.requests[0][1]["json"]["alerts"][0]
        self.assertEqual(alert["media_source"], source)
        self.assertEqual(alert["media_url"], "https://example.com/recording.mp4")

    async def test_invalid_media_source_is_rejected(self):
        for value in (None, "", "   ", 42, []):
            with self.subTest(value=value):
                with self.assertRaisesRegex(HomeAssistantError, "data.media_source"):
                    await self.send(message="Alert", data={"media_source": value})
        self.assertEqual(self.session.requests, [])

    async def test_auth_failure_starts_reauth(self):
        self.session.response = Response(401)
        with self.assertRaisesRegex(HomeAssistantError, "re-pair"):
            await self.send(message="Alert")
        self.assertEqual(self.entry.reauth_calls, 1)

    async def test_api_error_is_reported(self):
        self.session.response = Response(404, "Unknown ingest path")
        with self.assertRaisesRegex(HomeAssistantError, "HTTP 404.*Unknown ingest path"):
            await self.send(message="Alert")

    async def test_timeout_is_reported(self):
        def timeout(*args, **kwargs):
            raise asyncio.TimeoutError()

        self.session.post = timeout
        with self.assertRaisesRegex(HomeAssistantError, "Could not reach"):
            await self.send(message="Alert")


if __name__ == "__main__":
    unittest.main()
