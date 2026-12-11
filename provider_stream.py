"""Normalize provider stream events without exposing raw reasoning or tool output."""

import json
from queue import Empty, Full, Queue
from subprocess import TimeoutExpired
from threading import Event, Thread
from time import monotonic


def api_stream(response, cancel, progress):
    for line in response:
        if cancel.is_set():
            raise ValueError("Запрос прерван.")
        if not line.startswith(b"data: "):
            continue
        data = line[6:].strip()
        if data == b"[DONE]":
            break
        event = json.loads(data)
        kind = event.get("type")
        if kind == "response.output_item.added" and event.get("item", {}).get("type") == "reasoning":
            progress("Рассуждение")
        elif kind == "response.output_text.delta":
            progress("Получение ответа")
        elif kind == "response.completed":
            return event["response"]
        elif kind in {"error", "response.failed", "response.incomplete"}:
            break
    raise ValueError("Провайдер завершил поток без готового ответа.")


def cli_stream(process, provider, prompt, cancel, progress):
    lines = Queue(maxsize=32)
    closed = Event()

    def drain():
        try:
            for line in process.stdout:
                while not closed.is_set():
                    try:
                        lines.put(line, timeout=0.25)
                        break
                    except Full:
                        continue
        finally:
            while not closed.is_set():
                try:
                    lines.put(None, timeout=0.25)
                    break
                except Full:
                    continue

    def send():
        try:
            with process.stdin:
                process.stdin.write(prompt)
        except (BrokenPipeError, OSError):
            pass

    Thread(target=drain, daemon=True).start()
    Thread(target=send, daemon=True).start()
    deadline = monotonic() + 180
    output = None
    try:
        while not cancel.is_set() and monotonic() < deadline:
            try:
                line = lines.get(timeout=0.25)
            except Empty:
                continue
            if line is None:
                if process.wait(timeout=2) == 0 and output is not None:
                    return output
                break
            try:
                event = json.loads(line)
            except ValueError:
                continue
            kind = event.get("type")
            if provider == "codex":
                item = event.get("item", {})
                if item.get("type") == "reasoning":
                    progress("Рассуждение")
                elif kind == "item.completed" and item.get("type") == "agent_message":
                    progress("Получение ответа")
                    output = item.get("text")
            elif kind == "stream_event":
                content = event.get("event", {})
                block = content.get("content_block", {})
                if block.get("type") == "thinking":
                    progress("Рассуждение")
                elif block.get("type") == "text":
                    progress("Получение ответа")
            elif kind == "result" and not event.get("is_error") and "structured_output" in event:
                output = json.dumps(event["structured_output"])
    except TimeoutExpired:
        pass
    finally:
        closed.set()
        if process.poll() is None:
            process.kill()
        process.wait()
    raise ValueError("CLI завершился без готового ответа. Проверьте версию и вход в аккаунт.")
