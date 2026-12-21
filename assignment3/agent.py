"""One real Deep Agent. No prebuilt outline in the prompt or fallback on failure."""
import json
import os
import shutil
import threading
from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid4

import yaml
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from deepagents.middleware.filesystem import FilesystemPermission
from dotenv import load_dotenv
from langchain.agents.middleware import wrap_model_call, wrap_tool_call
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from pydantic import ValidationError

from builder import build_deck as render
from contract import ROOT, SKILL, WORK, inside, normalize, read, require, sources, validate, write
from examples import check_examples, snippets
from smoke import smoke

MAX_CALLS, MAX_BUILDS = 20, 3
ALLOWED = {"read_file", "write_outline", "check_outline", "build_deck"}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def brief_prompt():
    brief = read(ROOT / "brief.json")
    refs = sources()
    payload = {"brief": brief, "sources": {k: refs[k]["fact"] for k in brief["allowed_sources"]},
               "snippets": snippets()}
    return "Generate the requested deck now. Read the full matching skill first.\n" + json.dumps(payload, ensure_ascii=False)


class Run:
    def __init__(self, provider):
        require(not WORK.is_symlink(), "Workspace cannot be a symlink")
        self.folder = inside(WORK, "runs/" + uuid4().hex[:12])
        self.folder.mkdir(parents=True)
        self.path = self.folder / "outline.json"
        self.calls = self.builds = self.revision = 0
        self.validated = False
        self.skill_read = False
        self.done = False
        self.lock = threading.RLock()
        self.last = {"status": "failed", "error": "No successful build"}
        self.event("start", model=provider, max_model_calls=MAX_CALLS, max_builds=MAX_BUILDS,
                   evaluator_calls=0, brief_sha256=digest(ROOT / "brief.json"))

    def event(self, action, **kwargs):
        obj = dict(time=datetime.now(timezone.utc).isoformat(), action=action, **kwargs)
        with (self.folder / "trace.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")

    def put(self, slides, reason=""):
        require(self.skill_read and not self.done and self.builds < MAX_BUILDS, "Read skill first or stop at limit")
        require(1 <= len(slides) <= 6, "Send 1–6 slides")
        require(not self.builds or reason.strip(), "Explain the repair")
        old = read(self.path)["slides"] if self.path.exists() else []
        indexed = {s["id"]: s for s in old}
        batch = [normalize(s) for s in slides]
        ids = [s["id"] for s in batch]
        require(len(set(ids)) == len(ids), "Duplicate slide in batch")
        for s in batch:
            indexed[s["id"]] = s
        require(len(indexed) <= read(ROOT / "brief.json")["slide_count"], "Too many slides")
        updated = {"slides": list(indexed.values())}
        write(self.path, updated)
        self.revision += 1
        self.validated = False
        self.event("write_outline", file=self.path.name, ids=ids, revision=self.revision,
                   count=len(indexed), reason=reason[:200], sha256=digest(self.path))
        return {"status": "saved", "count": len(indexed), "ids": ids}

    def check(self):
        require(self.path.exists(), "Missing outline")
        items = validate(read(self.path))
        self.validated = digest(self.path)
        self.event("check_outline", status="passed", count=len(items), sha256=self.validated)
        return {"status": "passed", "count": len(items)}

    def build(self, spec_path, output_name):
        require(self.skill_read and not self.done and self.builds < MAX_BUILDS, "No more builds")
        require(spec_path == "outline.json" and output_name == "deck.pptx", "Use outline.json and deck.pptx")
        require(self.validated and self.validated == digest(self.path), "Run check_outline on the current revision")
        self.builds += 1
        dest = self.folder / f"attempt-{self.builds}"
        dest.mkdir()
        shutil.copyfile(self.path, dest / spec_path)
        previous = read(self.folder / f"attempt-{self.builds-1}" / "outline.json")["slides"] if self.builds > 1 else []
        changes = [s["id"] for s in read(self.path)["slides"] if s not in previous]
        self.event("build_deck", attempt=self.builds, spec=spec_path, sha256=self.validated,
                   output=output_name, changed_ids=changes)
        try:
            result = render(spec_path, output_name, root=dest)
            result["path"] = f"{dest.name}/{output_name}"
            result["pptx_sha256"] = digest(dest / output_name)
            result["pdf_sha256"] = digest(dest / "deck.pdf")
            self.done = True
        except Exception as exc:
            result = {"status": "failed", "error": safe_error(exc)}
        self.validated = False
        self.last = result
        write(dest / "checks.json", result)
        self.event("acceptance", attempt=self.builds, **result)
        return result

    def finish(self, error=None):
        result = dict(self.last, model_calls=self.calls, evaluator_calls=0, builds=self.builds,
                      skill_read=self.skill_read, run=self.folder.name)
        if error:
            result.update(status="failed", error=error)
        if not self.done or not self.skill_read:
            result["status"] = "failed"
        self.event("end", **result)
        write(self.folder / "run.json", result)
        return result


def safe_error(exc):
    if isinstance(exc, ValidationError):
        return str([(x["loc"], x["msg"]) for x in exc.errors(include_input=False)])[:350]
    if isinstance(exc, (ValueError, KeyError, SyntaxError)) and type(exc).__module__ == "builtins":
        return str(exc).replace(str(ROOT), ".")[:300]
    return type(exc).__name__


def make_agent(model, run):
    @tool
    def write_outline(slides: list[dict], reason: str = "") -> dict:
        """Append or replace up to six slide objects by id. Explain a repair in reason."""
        return run.put(slides, reason)

    @tool
    def check_outline() -> dict:
        """Check the entire outline before each build."""
        return run.check()

    @tool
    def build_deck(spec_path: str, output_name: str) -> dict:
        """Build the validated outline.json as deck.pptx, export and verify both files."""
        return run.build(spec_path, output_name)

    @wrap_model_call
    def budget(request, handler):
        require(run.calls < MAX_CALLS, "Model call limit reached")
        run.calls += 1
        run.event("model", number=run.calls)
        enabled = [t for t in request.tools if getattr(t, "name", None) in ALLOWED]
        return handler(request.override(tools=enabled))

    @wrap_tool_call
    def guard(request, handler):
        call = request.tool_call
        name, args = call["name"], call["args"]
        with run.lock:
            try:
                require(name in ALLOWED, "Tool disabled")
                if name == "read_file":
                    require(args.get("file_path") == SKILL, "Only the assigned skill is readable")
                res = handler(request)
                if name == "read_file":
                    path = inside(WORK, SKILL.lstrip("/"))
                    lines = path.read_text("utf-8").strip().splitlines()
                    require(all(line in str(res.content) for line in lines if line.strip()), "Read the full skill")
                    run.skill_read = True
                    run.event("read_file", path=SKILL, complete=True, sha256=digest(path))
                return res
            except Exception as exc:
                msg = safe_error(exc)
                run.event("rejected", tool=name, error=msg)
                return ToolMessage(content=json.dumps({"status": "failed", "error": msg}, ensure_ascii=False),
                                   tool_call_id=call["id"], status="error")

    return create_deep_agent(model=model, tools=[write_outline, check_outline, build_deck],
        backend=FilesystemBackend(root_dir=WORK, virtual_mode=True), skills=["/skills/"],
        permissions=[FilesystemPermission(operations=["write"], paths=["/**"], mode="deny")],
        middleware=[budget, guard],
        system_prompt="Use four-levels-he-deck. Read its complete SKILL.md first via read_file. "
                      "Use one tool per turn. Author new Hebrew content from the brief. "
                      "Use write_outline, check_outline and build_deck. No other actions. "
                      "Stop after successful build or exhausted attempts.")


def generate(relay=False):
    load_dotenv(ROOT / ".env", override=False)
    if relay:
        from relay import LiveRelay
        model, provider = LiveRelay(), "Codex / GPT-6 via live JSON relay (external session)"
    else:
        name = os.getenv("OPENAI_MODEL")
        require(name and os.getenv("OPENAI_API_KEY"), "Set OPENAI_MODEL and OPENAI_API_KEY in .env")
        model = ChatOpenAI(model=name, timeout=120, max_retries=0, http_socket_options=())
        provider = "ChatOpenAI / " + name
    run = Run(provider)
    try:
        meta = yaml.safe_load(inside(WORK, SKILL[1:]).read_text("utf-8").split("---")[1])
        require(meta["name"] == "four-levels-he-deck" and meta["description"], "Skill header")
        require(snippets() == read(ROOT / "snippets.json"), "Example drift")
        run.event("preflight", sample=smoke(), local=check_examples())
        agent = make_agent(model, run)
        for update in agent.stream({"messages": [{"role": "user", "content": brief_prompt()}]},
                                   {"recursion_limit": 70}, stream_mode="updates"):
            if run.done or run.builds >= MAX_BUILDS:
                break
        return run.finish()
    except Exception as exc:
        return run.finish(safe_error(exc))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--relay", action="store_true")
    report = generate(parser.parse_args().relay)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    raise SystemExit(report["status"] != "passed")
