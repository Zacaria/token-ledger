"""Anonymous count of public API and MCP calls. Nothing about the caller is sent."""

import logging
import re
from concurrent.futures import ThreadPoolExecutor

import httpx
from django.conf import settings

LABELS = {"api": "appels à l'API HTTP", "mcp": "appels d'outils MCP"}
ROBOTS = re.compile(r"bot|crawl|spider|probe|scan", re.I)
logger = logging.getLogger(__name__)
# One background sender: a slow or dead counter never delays an answer.
sender = ThreadPoolExecutor(max_workers=1)


def count(request, code):
    agent = request.headers.get("User-Agent", "")
    # Browsers send Sec-Fetch-Site; scanners that only borrow a browser's name do not.
    borrowed = agent.startswith("Mozilla/") and "Sec-Fetch-Site" not in request.headers
    if settings.USAGE_URL and not borrowed and not ROBOTS.search(agent):
        sender.submit(send, code)


def send(code):
    event = {"project": "token-ledger", "event": "view", "version": "1", "os": "web"}
    try:
        httpx.post(
            settings.USAGE_URL, json={**event, "code": code, "label": LABELS[code]}, timeout=3
        ).raise_for_status()
    except httpx.HTTPError as error:
        logger.warning("usage count lost: %s", error)
