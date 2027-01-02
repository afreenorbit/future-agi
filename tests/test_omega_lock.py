"""Omega marks a workflow as its own for five minutes. If it is killed in that moment, the next Omega must not wait for the five minutes."""

import json
import os
import subprocess

import pytest

from stillhere.app import OMEGA, omega_ready

node = omega_ready()
pytestmark = pytest.mark.skipif(not node, reason="Omega is not installed")

TRY = """
import { claimWaitingWorkflowRun, createOmega, createWorkflowCheckpointer, defineWorkflow, inputStep, outputStep, SqliteWorkflowRunStore, waitStep } from "@future-agi/omega-core";
import { letGo } from "./let_go.ts";
const store = await SqliteWorkflowRunStore.open(process.env.RUNS), checkpointer = createWorkflowCheckpointer({ store }), app = createOmega({});
const flow = defineWorkflow({ id: "w", name: "W", outputNodeId: "out", steps: [inputStep("in"), waitStep("turn", { reason: "r" }), outputStep("out", { input: { done: "yes" } })] });
const run = async (answer) => {
  const saved = await app.getWorkflowState("one", { checkpointer });
  const w = saved?.state.steps.at(-1)?.waiting;
  return app.runWorkflow(flow, { a: 1 }, { threadId: "one", checkpointer, ...(w && answer ? { metadata: { workflowResumes: { [w.resumeKey ?? w.approvalId]: answer } } } : {}) }).then((r) => r.status, (e) => e.message);
};
const first = await run();
const { runId } = await app.getWorkflowState("one", { checkpointer });
await claimWaitingWorkflowRun(store, runId, { leaseMs: 300000 });      // a process that is killed right now
const held = await run("go");
const went = await letGo(store, runId);
const after = await run("go");
console.log(JSON.stringify({ first, held, went, after, again: await letGo(store, runId) }));
"""


def test_the_lock_of_a_killed_omega_is_taken_off(tmp_path):
    out = subprocess.run([node, "--input-type=module", "-e", TRY], cwd=OMEGA, env={**os.environ, "RUNS": str(tmp_path / "runs.sqlite"), "NODE_NO_WARNINGS": "1", "FI_API_KEY": "", "FI_SECRET_KEY": ""}, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert out.returncode == 0, out.stderr[-800:]
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert r["first"] == "waiting" and "already being resumed" in r["held"]         # this is what stopped one person for five minutes
    assert r["went"] and r["after"] == "succeeded" and not r["again"]
