"""Write down every step the agent takes, once, for two readers.

  TrajectDB  : its own span format, with the conversation and tool results, so any step can be replayed.
  Future AGI : OpenTelemetry spans, when FI_API_KEY and FI_SECRET_KEY are set (or an OTLP address is given).

Names, villages and phone numbers are taken out before anything is sent to Future AGI. For a real case, the words people
said are not sent at all: only what the agent understood and did. Made-up cases send the words, so we can test on them.
"""

from __future__ import annotations

import hashlib
import os
import re
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from .memory import dumps

PROJECT = "still-here"
SOON = 500                                                         # thousandths of a second until a step is sent. What is still waiting when the program is killed is missing from the trace, though never from the case file


def readers(model) -> str:
    """Which readers looked at the replies. This is written on every trace, so it has to be the ones really used."""
    return "word list" + (f" + {model.name}" if getattr(model, "name", "") else "") + " (on this computer)"


A = r"[A-Za-z\u00C0-\u024F\u0900-\u0963\u0971-\u097F]"          # a letter, counting Hindi vowel signs
_provider = None
_given = threading.local()                                        # the numbers that the next span has to have, see send()


def load_env() -> None:
    """Read .env from this folder or the one above. Never prints a value, and never replaces one already set."""
    for folder in Path(__file__).resolve().parents[1:3]:
        if (folder / ".env").is_file():
            for line in (folder / ".env").read_text(encoding="utf-8").splitlines():
                name, eq, value = line.strip().partition("=")
                if eq and value.strip() and not name.startswith("#"):
                    os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


def start_future_agi(exporter=None) -> bool:
    """Returns False, and sends nothing, when Future AGI is not configured."""
    global _provider
    keys = os.environ.get("FI_API_KEY") and os.environ.get("FI_SECRET_KEY")
    address = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT") or os.environ.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
    if not (exporter or keys or address):
        return False
    if keys and not exporter:
        from fi_instrumentation import register
        from fi_instrumentation.fi_types import ProjectType

        _provider = _numbered(register(project_type=ProjectType.OBSERVE, project_name=PROJECT, verbose=False, schedule_delay_millis=SOON))
        return True
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor

    _provider = _numbered(TracerProvider())
    if exporter:
        _provider.add_span_processor(SimpleSpanProcessor(exporter))
    else:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        _provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(), schedule_delay_millis=SOON))
    return True


def _numbered(provider):
    """Lets send() choose the numbers of a span. All others get theirs as before."""
    from opentelemetry.sdk.trace.id_generator import IdGenerator

    usual = provider.id_generator

    class Ids(IdGenerator):
        def generate_trace_id(self) -> int:
            return getattr(_given, "trace", 0) or usual.generate_trace_id()

        def generate_span_id(self) -> int:
            return getattr(_given, "span", 0) or usual.generate_span_id()

    provider.id_generator = Ids()
    return provider


def tracing() -> bool:
    return _provider is not None


def span_of(trace: str, what: str) -> str:
    """The number of one part of a job. It follows from the job, so a new process after a stop, and Omega, come to the same number."""
    return hashlib.sha256(f"{trace}/{what}".encode()).hexdigest()[:16]


def _under(place: tuple[str, str] | None):
    from opentelemetry import trace
    from opentelemetry.context import Context

    if not place:
        return Context()
    return trace.set_span_in_context(trace.NonRecordingSpan(trace.SpanContext(int(place[0], 16), int(place[1], 16), True, trace.TraceFlags(1))), Context())


def send(name: str, kind: str, start: int, end: int, given: str, result: str, *, place: tuple[str, str] | None, me: tuple[str, str] | None = None, **attrs) -> None:
    """One step of a job, for Future AGI only. `place` is what it belongs to. A job itself, and each person in it, is sent when it is over, under the number `me` that its steps have used all along."""
    if not _provider:
        return
    _given.trace, _given.span = (int(x, 16) for x in me) if me else (0, 0)
    try:
        span = _provider.get_tracer(PROJECT).start_span(name, context=_under(place), start_time=start, attributes={KIND: kind, "input.value": given, "output.value": result, **attrs})
    finally:
        _given.trace = _given.span = 0
    span.end(end_time=max(end, start + 1000))


def stop_future_agi() -> None:
    global _provider
    if _provider:
        _provider.force_flush()
        _provider.shutdown()
    _provider = None


class Step:
    def __init__(self, kind, name, given, messages=None):
        self.kind, self.name, self.given, self.messages = kind, name, given, messages
        self.result, self.attrs, self.start, self.end = "", {}, time.time_ns(), 0
        self.ok = True
        self.outside = None              # a shorter result to send out for a real case, when the full one quotes somebody


class Run:
    """One stretch of work on one case. Call `finish()` to send it."""

    def __init__(self, db, case_id: str, private: list[str] = (), version: str = "1", experiment: str = "", trace_id: str | None = None,
                 name: str = "investigate", about: str = "", send_words: bool = True, readers: str = "word list", place: tuple[str, str] | None = None):
        self.readers, self.place = readers, place             # place: the job and the person this is a part of
        self.name, self.about, self.send_words = name, about or case_id, send_words
        self.db, self.case_id, self.version, self.experiment = db, case_id, version, experiment
        self.trace_id = trace_id or uuid4().hex
        self.steps: list[Step] = []
        self.attrs: dict = {}             # small facts to search by later. Never a name: these also go to Future AGI
        whole = {p.strip() for p in private if p and len(p.strip()) > 1}
        self.private = sorted(whole | {w for p in whole for w in p.split() if len(w) > 1}, key=len, reverse=True)
        self._hide = re.compile(f"(?<!{A})(?:{'|'.join(map(re.escape, self.private))})(?!{A})", re.I) if self.private else None
        self.start = time.time_ns()

    @contextmanager
    def step(self, kind: str, name: str, given="", messages=None):
        s = Step(kind, name, given, messages)
        self.steps.append(s)
        try:
            yield s
        except Exception:
            s.ok = False
            raise
        finally:
            s.end = max(time.time_ns(), s.start + 1000)

    def finish(self, result="", **attrs) -> str:
        attrs = {"version": self.version, **self.attrs, **attrs}
        root = uuid4().hex[:16]
        end = max([s.end for s in self.steps] + [time.time_ns()])
        self.start = min([s.start for s in self.steps] + [self.start])
        spans = [{"trace_id": self.trace_id, "span_id": root, "name": self.name, "kind": "AGENT", "step_index": 0, "start_ns": self.start, "end_ns": end,
                  "status": "OK", "conversation_id": self.case_id, "agent_name": PROJECT, "agent_version": self.version,
                  "attributes": {"input": self.about, "output": dumps(result), "experiment": self.experiment, **attrs}}]
        for i, s in enumerate(self.steps, 1):
            span = {"trace_id": self.trace_id, "span_id": uuid4().hex[:16], "parent_span_id": root, "name": s.name, "kind": s.kind, "step_index": i, "start_ns": s.start, "end_ns": s.end,
                    "status": "OK" if s.ok else "ERROR", "conversation_id": self.case_id, "agent_name": PROJECT, "agent_version": self.version, "attributes": {"experiment": self.experiment, **s.attrs}}
            if s.kind == "TOOL":
                span |= {"tool_name": s.name, "tool_args": dumps(s.given), "tool_result": dumps(s.result)}
            elif s.kind == "LLM":
                span |= {"model": self.readers, "input_messages": s.messages or [], "output_messages": [{"role": "assistant", "content": dumps(s.result)}]}
            else:
                span["attributes"]["input"] = dumps(s.given)
            span["attributes"]["output"] = dumps(s.result)          # TrajectDB's trace tree leaves out tool results and messages
            spans.append(span)
        self.db.ingest_spans(spans)
        if _provider:
            self._to_future_agi(result, end, attrs)
        return self.trace_id

    def hidden(self, value) -> str:
        """Text with every known name, village and number taken out. A name we do not hold cannot be caught."""
        text = dumps(value)
        text = self._hide.sub("[private]", text) if self._hide else text
        return re.sub(r"(?<!\d)(?:\+?91[ -]?)?\d{5}[ -]?\d{5}(?!\d)", "[phone]", text)

    def _to_future_agi(self, result, end, attrs) -> None:
        from opentelemetry import trace

        tracer = _provider.get_tracer(PROJECT)
        base = {"session.id": self.case_id, "stillhere.version": self.version}
        root = tracer.start_span(self.name, context=_under(self.place), start_time=self.start, attributes={**base, KIND: "AGENT", "input.value": self.hidden(self.about), "output.value": self.hidden(result), **{f"stillhere.{k}": v for k, v in attrs.items() if k != "source"}})
        ctx = trace.set_span_in_context(root)
        for s in self.steps:
            a = {**base, KIND: s.kind, "input.value": self.hidden((s.messages if self.send_words else "[a real call: the words stay in the office]") if s.messages else s.given), "output.value": self.hidden(s.result if self.send_words or s.outside is None else s.outside)}
            if s.kind == "TOOL":
                a["gen_ai.tool.name"] = s.name
            if s.kind == "LLM":
                a["gen_ai.request.model"] = self.readers
            child = tracer.start_span(s.name, context=ctx, start_time=s.start, attributes=a)
            child.end(end_time=s.end)
        root.end(end_time=end)


KIND = "gen_ai.span.kind"
