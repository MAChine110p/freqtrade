"""Notification helpers for Feishu webhooks."""

from __future__ import annotations

import json
import logging
import os
from typing import Any

import requests

logger = logging.getLogger(__name__)


class FeishuNotifier:
    """Send plain text alerts to a Feishu robot webhook."""

    def __init__(self, webhook_url: str | None = None, timeout: int = 10) -> None:
        self.webhook_url = webhook_url or os.getenv("FEISHU_WEBHOOK_URL")
        self.timeout = timeout

    def send_text(self, text: str) -> bool:
        """Send a text message. Returns False if no webhook is configured."""
        if not self.webhook_url:
            logger.info("FEISHU_WEBHOOK_URL not configured. Skip notification: %s", text)
            return False

        payload: dict[str, Any] = {"msg_type": "text", "content": {"text": text}}
        response = requests.post(
            self.webhook_url,
            data=json.dumps(payload),
            headers={"Content-Type": "application/json"},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return True
