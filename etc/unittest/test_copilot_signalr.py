"""Unit tests for Copilot SignalR framing, noise filtering, and mode helpers."""
from __future__ import annotations

import json
import unittest

from g4f.Provider.free import Copilot as copilot_mod


class CopilotSignalRTest(unittest.TestCase):
    def test_rs_delimited_frames_do_not_leak_raw_json(self) -> None:
        rs = "\x1e"
        self.assertEqual(list(copilot_mod.iter_stream_events("{}" + rs, True)), [])
        self.assertEqual(
            list(copilot_mod.iter_stream_events('{"type":3,"invocationId":"0"}' + rs, True)),
            [],
        )
        self.assertEqual(list(copilot_mod.iter_stream_events('{"type":6}' + rs, True)), [])
        self.assertEqual(
            list(copilot_mod.iter_stream_events('{"type":7,"invocationId":"0"}' + rs, True)),
            [],
        )
        self.assertEqual(
            list(
                copilot_mod.iter_stream_events(
                    '{"type":1,"target":"update","arguments":[{"writeAtCursor":"Hello"}]}' + rs,
                    True,
                )
            ),
            [{"event": "appendText", "text": "Hello"}],
        )
        self.assertEqual(
            list(
                copilot_mod.iter_stream_events(
                    '{"type":2,"invocationId":"0","item":{"result":{"value":"Success"}}}' + rs,
                    True,
                )
            ),
            [{"event": "done"}],
        )

    def test_batched_and_concatenated_frames(self) -> None:
        payload = (
            "{}\x1e"
            '{"type":1,"target":"update","arguments":[{"writeAtCursor":"Hi"}]}\x1e'
            '{"type":6}\x1e'
            '{"type":1,"target":"update","arguments":[{"writeAtCursor":"!"}]}\x1e'
            '{"type":2,"item":{"result":{"value":"Success"}}}\x1e'
        )
        self.assertEqual(
            list(copilot_mod.iter_stream_events(payload, True)),
            [
                {"event": "appendText", "text": "Hi"},
                {"event": "appendText", "text": "!"},
                {"event": "done"},
            ],
        )

    def test_broken_json_is_never_emitted_as_plain_text(self) -> None:
        self.assertEqual(
            list(copilot_mod.iter_stream_events('{"type":1,"broken":', True)),
            [],
        )

    def test_noise_message_types_and_close_error(self) -> None:
        noise = json.dumps(
            {
                "type": 1,
                "target": "update",
                "arguments": [
                    {
                        "messages": [
                            {"author": "bot", "messageType": "NetworkInfo"},
                            {"author": "bot", "messageType": "TypingIndicator"},
                        ],
                        "throttling": {"maxNumUserMessagesInConversation": 600},
                    }
                ],
            }
        )
        self.assertEqual(list(copilot_mod.iter_stream_events(noise + "\x1e", True)), [])
        self.assertEqual(
            list(copilot_mod.iter_stream_events('{"type":5,"error":"closed"}\x1e', True)),
            [{"event": "error", "error": "closed"}],
        )


if __name__ == "__main__":
    unittest.main()
