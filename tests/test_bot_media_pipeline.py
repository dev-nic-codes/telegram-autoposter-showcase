from __future__ import annotations

import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

SOURCE_DIR = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SOURCE_DIR))

from bot import RedditTelegramBot  # noqa: E402


def build_bot() -> RedditTelegramBot:
    bot = RedditTelegramBot.__new__(RedditTelegramBot)
    bot.config = SimpleNamespace(
        get_admin_user_ids=lambda: [101, 202],
        is_admin_user=lambda user_id: user_id in {101, 202},
    )
    bot.telegram = MagicMock()
    bot.telegram.create_inline_keyboard.side_effect = lambda rows: {"inline_keyboard": rows}
    bot.telegram.looks_like_image.return_value = True
    bot.media = MagicMock()
    bot.media.compress_image_for_retry.return_value = (True, b"preview-jpeg", "")
    bot.make_preview_caption = MagicMock(return_value="Preview")
    bot._record_emergency_failure = MagicMock()
    bot._pending_media_cache_lock = threading.Lock()
    bot._pending_media_cache_key = None
    bot._pending_media_cache_payload = None
    return bot


class BotMediaPipelineTests(unittest.TestCase):
    def test_image_previews_are_sent_as_photos_to_every_admin(self) -> None:
        bot = build_bot()
        bot.telegram.send_photo.side_effect = lambda chat_id, *_args, **_kwargs: {
            "result": {"message_id": chat_id + 1000}
        }
        post = {"id": "post-1", "type": "image", "url": "https://example/image.jpg"}

        first_message_id = bot.send_preview_to_admin(post, b"original-image")

        self.assertEqual(first_message_id, 1101)
        self.assertEqual(bot.telegram.send_photo.call_count, 2)
        bot.telegram.send_document.assert_not_called()
        self.assertEqual(
            post["preview_msg_ids"],
            {"101": 1101, "202": 1202},
        )
        for call in bot.telegram.send_photo.call_args_list:
            self.assertEqual(call.args[1], b"preview-jpeg")
            self.assertEqual(call.kwargs["timeout_seconds"], 45)

    def test_failed_photo_preview_never_falls_back_to_document(self) -> None:
        bot = build_bot()
        bot.telegram.send_photo.side_effect = RuntimeError("Telegram unavailable")
        post = {"id": "post-2", "type": "image", "url": "https://example/image.jpg"}

        self.assertIsNone(bot.send_preview_to_admin(post, b"original-image"))

        self.assertEqual(bot.telegram.send_photo.call_count, 2)
        bot.telegram.send_document.assert_not_called()
        bot._record_emergency_failure.assert_called_once()

    def test_pending_media_cache_is_scoped_to_exact_post(self) -> None:
        bot = build_bot()
        post = {"id": "post-3", "type": "video", "url": "https://example/video.mp4"}
        other = {"id": "post-4", "type": "video", "url": "https://example/video.mp4"}

        bot._cache_pending_media(post, b"downloaded-once")

        self.assertEqual(bot._get_cached_pending_media(post), b"downloaded-once")
        self.assertIsNone(bot._get_cached_pending_media(other))
        bot._clear_cached_pending_media(other)
        self.assertEqual(bot._get_cached_pending_media(post), b"downloaded-once")
        bot._clear_cached_pending_media(post)
        self.assertIsNone(bot._get_cached_pending_media(post))

    def test_approval_reuses_preview_download(self) -> None:
        bot = build_bot()
        pending = {
            "id": "post-5",
            "type": "image",
            "url": "https://example/image.jpg",
            "subreddit": "cats",
            "title": "Cat",
        }
        bot.state = MagicMock()
        bot.state.get_pending.return_value = pending
        bot._status_update = MagicMock()
        bot._download_media_for_post = MagicMock()
        bot.post_to_channel = MagicMock(return_value=True)
        bot._record_successful_channel_post = MagicMock()
        bot._remove_preview_keyboard = MagicMock()
        bot.config.get_default_channel = lambda: "@destination"
        bot._cache_pending_media(pending, b"downloaded-once")

        self.assertTrue(bot.approve_pending())

        bot._download_media_for_post.assert_not_called()
        bot.post_to_channel.assert_called_once_with(pending, b"downloaded-once")
        bot.state.clear_pending.assert_called_once()
        self.assertIsNone(bot._get_cached_pending_media(pending))

    def test_pending_callback_schedules_work_instead_of_running_inline(self) -> None:
        bot = build_bot()
        bot.state = MagicMock()
        bot.state.has_pending.return_value = True
        bot._schedule_pending_action = MagicMock(return_value=True)
        bot._run_posting_work = MagicMock()

        bot.handle_callback_query(
            {
                "id": "callback-1",
                "data": "approve",
                "from": {"id": 101, "username": "admin"},
            }
        )

        bot._schedule_pending_action.assert_called_once()
        bot._run_posting_work.assert_not_called()
        bot.telegram.answer_callback_query.assert_called_once_with(
            "callback-1",
            text="Posting started.",
        )

    def test_stale_preview_callback_gets_clear_feedback(self) -> None:
        bot = build_bot()
        bot.state = MagicMock()
        bot.state.has_pending.return_value = False

        bot.handle_callback_query(
            {
                "id": "callback-2",
                "data": "approve",
                "from": {"id": 101},
            }
        )

        bot.telegram.answer_callback_query.assert_called_once_with(
            "callback-2",
            text="This preview is no longer active.",
        )


if __name__ == "__main__":
    unittest.main()
