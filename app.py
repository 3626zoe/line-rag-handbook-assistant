"""Receive signed LINE text events and reply through the Messaging API."""
import logging
import os
from functools import lru_cache

from fastapi import FastAPI, HTTPException, Request
from linebot.v3 import WebhookParser
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import (
    ApiClient, Configuration, MessagingApi, ReplyMessageRequest, TextMessage,
)
from linebot.v3.webhooks import MessageEvent, TextMessageContent

from rag import format_reply, load_chain

app = FastAPI()
parser = WebhookParser(os.environ["LINE_CHANNEL_SECRET"])
line_conf = Configuration(access_token=os.environ["LINE_CHANNEL_ACCESS_TOKEN"])
logger = logging.getLogger(__name__)
get_answer = lru_cache(maxsize=1)(load_chain)


@app.get("/")
def health():
    """Report HTTP availability independently of retrieval and provider health."""
    return {"status": "ok"}


@app.post("/callback")
async def callback(request: Request):
    """Verify the signature before processing user text or calling a model."""
    body = (await request.body()).decode("utf-8")
    try:
        events = parser.parse(body, request.headers.get("X-Line-Signature", ""))
    except InvalidSignatureError:
        raise HTTPException(status_code=400, detail="Invalid signature") from None

    for event in events:
        if isinstance(event, MessageEvent) and isinstance(event.message, TextMessageContent):
            try:
                answer = get_answer()
                reply = format_reply(*answer(event.message.text))
            except Exception as exc:
                logger.warning("Answer generation failed (%s)", type(exc).__name__)
                reply = "目前無法回答，請稍後再試。"
            with ApiClient(line_conf) as client:
                MessagingApi(client).reply_message(ReplyMessageRequest(
                    reply_token=event.reply_token,
                    messages=[TextMessage(text=reply[:5000])],
                ))
    return "OK"
