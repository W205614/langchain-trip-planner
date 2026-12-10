"""Observe Chat Completions SSE without changing bytes delivered to the SDK."""

import json
import time

import httpx


class CompletionEvents:
    def __init__(self, started):
        self._started = started
        self._buffer = b""
        self._data = []
        self._size = 0
        self.done = False
        self.model = None
        self.usage = None
        self.ttft = None

    def observe(self, chunk):
        lines = (self._buffer + chunk).split(b"\n")
        self._buffer = lines.pop()
        for line in lines:
            line = line.rstrip(b"\r")
            if line.startswith(b"data:"):
                self._size += len(line)
                if self._size <= 1024 * 1024:
                    self._data.append(line[5:].lstrip(b" "))
            elif not line:
                if self._data and self._size <= 1024 * 1024:
                    self._event(b"\n".join(self._data))
                self._data.clear()
                self._size = 0
        if len(self._buffer) > 1024 * 1024:
            self._buffer = b""
            self._size = 1024 * 1024 + 1

    def _event(self, data):
        if data == b"[DONE]":
            self.done = True
            return
        try:
            event = json.loads(data)
        except (ValueError, UnicodeError):
            return
        if not isinstance(event, dict):
            return
        if isinstance(event.get("model"), str):
            self.model = event["model"]
        if isinstance(event.get("usage"), dict):
            self.usage = event["usage"]
        choices = event.get("choices")
        if self.ttft is None and isinstance(choices, list) and any(
            isinstance(choice, dict) and isinstance(choice.get("delta"), dict) and choice["delta"].get("content")
            for choice in choices
        ):
            self.ttft = time.perf_counter() - self._started


class ObservedStream(httpx.SyncByteStream):
    def __init__(self, source, events, on_close):
        self.source = source
        self.events = events
        self.on_close = on_close
        self.closed = False

    def __iter__(self):
        for chunk in self.source:
            self.events.observe(chunk)
            yield chunk

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            self.source.close()
        finally:
            self.on_close(self.events)


class ObservedAsyncStream(httpx.AsyncByteStream):
    def __init__(self, source, events, on_close):
        self.source = source
        self.events = events
        self.on_close = on_close
        self.closed = False

    async def __aiter__(self):
        async for chunk in self.source:
            self.events.observe(chunk)
            yield chunk

    async def aclose(self):
        if self.closed:
            return
        self.closed = True
        try:
            await self.source.aclose()
        finally:
            await self.on_close(self.events)
