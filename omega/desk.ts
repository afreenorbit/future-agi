/*
 * The desk: this is where Omega runs a whole job, from the officer's sentence to the finished case files.
 *
 * There are three saved workflows, and four workers:
 *
 *   one job      read -> settle -> (an officer presses Start) -> (everybody has been seen) -> hand over
 *                "read" is an Omega agent on the language model of this computer. It fills in a form about the officer's words.
 *
 *   one person   records -> plan -> (their turn on the phone line) -> ring -> (the call is over) -> plan again ... -> (the officer decides)
 *                "clerk" checks the papers, "caller" phones. Both are Python programs behind HTTP (../stillhere/jobs.py).
 *
 *   one call     fetch -> check -> note
 *                "check" is a second Omega agent on the language model. It reads a finished call once more, and can only add doubt.
 *
 * Every step is saved in omega.sqlite before the next one starts. If this process or the whole computer stops, the next start goes on from
 * the last saved step of every person. The step that was running is asked for once more, so every step on the other side can be asked for twice.
 *
 * Omega only sees case numbers. The exceptions are the two agents: they need the officer's words, or a call. Of what they do, only the names of the steps, the times and the
 * number of tokens may go to Future AGI, never a word. ../stillhere/app.py sees to that (OMEGA_FI_CAPTURE_CONTENT).
 */
import {
  agentStep, approvalStep, createOmega, createWorkflowCheckpointer, defineWorkflow, inputStep, outputStep, SqliteWorkflowRunStore, tool, toolStep, waitStep, workflowEdge,
} from "@future-agi/omega-core";
import { checker } from "./checker.ts";
import { letGo } from "./let_go.ts";
import { gemma, quiet, reader, readOnce } from "./reader.ts";

const APP = process.env.STILLHERE_URL ?? "http://127.0.0.1:8090";
const WORKER = process.env.STILLHERE_WORKER ?? "";
const RUNS = process.env.STILLHERE_RUNS ?? "omega.sqlite";
const wait = (ms: number) => new Promise((done) => setTimeout(done, ms));
const say = (text: string) => console.log(`${new Date().toISOString().slice(11, 19)} ${text}`);

/** Ask the app. While it is away (it was stopped, or is starting), keep asking: a step waits, it never fails. */
async function ask(step: string, body: object = {}): Promise<any> {
  for (let away = 0; ; away++) {
    let answer: Response | undefined;
    try {
      answer = await fetch(`${APP}/api/desk/${step}`, { method: "POST", headers: { "content-type": "application/json", "x-worker": WORKER }, body: JSON.stringify(body) });
    } catch {
      if (away === 0) say("The app is away. Waiting for it.");
      if (away > 150) { say("It did not come back."); process.exit(0); }
    }
    if (answer?.ok) return answer.json();
    if (answer?.status === 410) { say("Another process does this work now. Goodbye."); process.exit(0); }
    if (answer && answer.status !== 409 && answer.status < 500) throw new Error(`${step}: ${answer.status} ${await answer.text()}`);
    await wait(400);                                                  // 409: the phone line is busy. 5xx: the app is in trouble
  }
}

/* ---- the tools: one for each thing the agent can do ---- */
const step = (name: string, path: string, description: string, inputSchema: Record<string, any>) =>
  tool({ name, description, inputSchema, execute: async ({ callId: _, ...input }: any) => ask(path, input) });
const look = step("read_the_job", "job", "What the officer wrote.", { job: "number" });
const settle = step("find_the_people", "settle", "Find the people that the job means.", { job: "number", reading: "string" });
const handOver = step("hand_over", "hand-over", "Tell the officer that every file is ready.", { job: "number" });
const records = step("check_records", "records", "Check the papers of one case.", { case: "string" });
const plan = step("plan_next_step", "next", "Decide whom to phone next, or that the file is ready for the officer.", { case: "string" });
const ring = step("phone", "ring", "Ring the person that the plan names. `calls` is how many calls there were when the plan was made.", { case: "string", calls: "number" });
const fetchCall = step("fetch_the_call", "call", "A finished call, to be read once more.", { call: "number" });
const note = step("note_the_doubt", "second-look", "Write down whether the checker had a doubt.", { call: "number", reading: "string" });

/* ---- one person ---- */
const onePerson = defineWorkflow({
  id: "one-person", name: "One person", outputNodeId: "closed",
  steps: [
    inputStep("start"),
    toolStep("records", records, { arguments: { case: "{{input.case}}" } }),
    toolStep("plan", plan, { arguments: { case: "{{input.case}}" } }),
    waitStep("turn", { reason: "Waiting for the time they asked for, and for the phone line." }),
    toolStep("ring", ring, { arguments: { case: "{{input.case}}", calls: "{{nodes.plan.content.calls}}" } }),
    waitStep("talk", { reason: "The family is on the phone." }),
    waitStep("officer", { reason: "The file is ready. Only an officer can decide." }),
    toolStep("after", plan, { arguments: { case: "{{input.case}}" } }),
    outputStep("closed", { input: { case: "{{input.case}}" } }),
  ],
  edges: [
    workflowEdge("start", "records"),
    workflowEdge("records", "plan"),
    workflowEdge("plan", "turn", { kind: "branch", condition: { path: "output.content.step", equals: "call" } }),
    workflowEdge("plan", "officer", { kind: "branch", condition: { path: "output.content.step", equals: "officer" } }),
    workflowEdge("turn", "ring"),
    workflowEdge("ring", "talk"),
    workflowEdge("talk", "after"),
    workflowEdge("officer", "after"),
    { ...workflowEdge("after", "plan"), loop: { until: { path: "output.content.decided", equals: true }, maxPasses: 200 } },
    workflowEdge("after", "closed", { kind: "branch", condition: { path: "output.content.decided", equals: true } }),
  ],
});

/* ---- one job ---- */
function oneJob(seen: any) {
  return defineWorkflow({
    id: "one-job", name: "One job", outputNodeId: "done",
    steps: [
      inputStep("start"),
      toolStep("look", look, { arguments: { job: "{{input.job}}" } }),
      ...(seen.model ? [agentStep("read", reader(seen.form), { input: "{{nodes.look.content.ask}}" })] : []),
      toolStep("settle", settle, { arguments: { job: "{{input.job}}", reading: seen.model ? "{{nodes.read.content}}" : "" } }),
      approvalStep("officer", { reason: "The officer looks at who is meant, and presses Start." }),
      waitStep("everybody", { reason: "The agent is working through the list." }),
      toolStep("hand_over", handOver, { arguments: { job: "{{input.job}}" } }),
      outputStep("done", { input: { job: "{{input.job}}" } }),
    ],
  });
}

/* ---- one finished call ---- */
const oneCall = (seen: any) => defineWorkflow({
  id: "one-call", name: "One call, read once more", outputNodeId: "done",
  steps: [
    inputStep("start"),
    toolStep("fetch", fetchCall, { arguments: { call: "{{input.call}}" } }),
    agentStep("check", checker(seen.form), { input: "{{nodes.fetch.content.ask}}" }),
    toolStep("note", note, { arguments: { call: "{{input.call}}", reading: "{{nodes.check.content}}" } }),
    outputStep("done", { input: { call: "{{input.call}}" } }),
  ],
});

/* ---- run and remember ---- */
const checkpointer = createWorkflowCheckpointer({ store: await SqliteWorkflowRunStore.open(RUNS), maxCheckpoints: 4 });
const tools = [look, settle, handOver, records, plan, ring, fetchCall, note];
const people = createOmega({ tools });
let readers: any, checkers: any, flow: any, warm = false, noChecker = false;

/** `waits` is the question a workflow is waiting on, `busy` means a step is running right now. */
type Thread = { waits?: string; key?: string; busy: boolean; over: boolean; begun: boolean; fails: number };
const threads = new Map<string, Thread>();
/** The place of each workflow in the trace of its job, so that Future AGI shows one job as one trace. The app says which, and only when tracing is on. */
const parents = new Map<string, any>();

/**
 * Where was this workflow when we stopped? This only reads what was saved. Running a waiting workflow again to find out would be wrong:
 * Omega takes the input of that run as the answer to the question it waits on, and an officer's approval must never come from a restart.
 */
async function recall(name: string): Promise<Thread> {
  const known = threads.get(name);
  if (known) return known;
  const t: Thread = { busy: false, over: false, begun: false, fails: 0 };
  const saved: any = await people.getWorkflowState(name, { checkpointer });
  if (saved) {
    if (saved.status === "waiting") await letGo(checkpointer.store, saved.runId);
    const w = saved.status === "waiting" ? saved.state.steps.at(-1)?.waiting : undefined;
    if (w) Object.assign(t, { begun: true, waits: w.nodeId, key: w.resumeKey ?? w.approvalId });
    t.over = saved.status === "succeeded";
  }
  threads.set(name, t);
  return t;
}

/** Go on with one workflow: from its last saved step, with an answer to what it was waiting for. */
function go(app: any, name: string, workflow: any, input: any, answer?: any): void {
  const t = threads.get(name)!;
  if (t.busy || t.over || (t.waits && answer === undefined)) return;
  t.busy = true;
  const answered = answer === undefined || !t.key ? {} : { metadata: t.waits === "officer" && name.startsWith("job") ? { workflowApprovals: { [t.key]: answer } } : { workflowResumes: { [t.key]: answer } } };
  app.runWorkflow(workflow, input, { threadId: name, checkpointer, maxSupersteps: 2000, ...answered, ...(parents.get(name) ? { traceParent: parents.get(name) } : {}) }).then((run: any) => {
    const w = run.output?.waiting;
    t.begun = true;
    t.waits = w?.nodeId;
    t.key = w?.resumeKey ?? w?.approvalId;
    t.over = run.status === "succeeded";
    t.fails = run.status === "failed" ? t.fails + 1 : 0;
    if (run.status === "failed") say(`${name} failed: ${run.error ?? JSON.stringify(run.output)?.slice(0, 300)}`);
  }, (e: Error) => { t.fails++; say(`${name}: ${e.message}`); }).finally(async () => {
    if (t.fails) await wait(Math.min(30_000, 500 * 2 ** t.fails));
    t.busy = false;
  });
}

async function look_around(): Promise<void> {
  const now = await ask("open");
  if (now.model && !warm && !now.jobs.length && now.line_free) {           // the model is slow the first time it sees its instructions, so show them to it before the officer needs it
    warm = true;
    createOmega({ trace: quiet, autoTracing: false, providers: [gemma(now.model)] } as any).runWorkflow(readOnce({ wants: ["yes", "no"] }), { ask: "Check everyone" }).catch(() => {});
  }
  for (const j of now.jobs) {
    const name = `job:${j.job}`, t = await recall(name), input = { job: j.job };
    parents.set(name, j.parent);
    if (t.busy) continue;
    if (!jobs.has(j.job) || (t.fails && jobs.get(j.job).reads)) {
      const seen = await ask("job", input);
      if (t.fails) { say("The second reader did not answer. The word list goes on alone."); seen.model = ""; }
      readers ??= createOmega({ tools, trace: quiet, ...(seen.model ? { providers: [gemma(seen.model)] } : {}) });
      jobs.set(j.job, { flow: oneJob(seen), reads: !!seen.model });
    }
    const job = jobs.get(j.job).flow;
    if (t.over) { threads.set(name, { busy: false, over: false, begun: false, fails: 0 }); say(`${name} ended, but the job is still open. Once more.`); go(readers, name, job, input); }
    else if (!t.waits) go(readers, name, job, input);
    else if (t.waits === "officer" && j.status === "running") go(readers, name, job, input, true);
    else if (t.waits === "everybody" && j.all_seen) go(readers, name, job, input, "seen");
  }
  if (now.look) {
    const name = `call:${now.look}`, t = await recall(name), input = { call: now.look };
    parents.set(name, now.look_parent);
    if (!t.busy && (noChecker || t.fails > 4)) {                            // half a minute of trying. The job must not hang on a doubt
      if (!noChecker) say("The checker does not answer. Calls are not read a second time from here on.");
      noChecker = true;
      await ask("second-look", { ...input, reading: "" });
    } else if (!t.busy) {
      const seen = checkers ? undefined : await ask("call", input);
      checkers ??= createOmega({ tools, trace: quiet, providers: [gemma(seen.model)] });
      flow ??= oneCall(seen);
      if (t.over) threads.set(name, { busy: false, over: false, begun: false, fails: 0 });
      go(checkers, name, flow, input);
    }
  }
  let line = now.line_free, moving = !now.line_free || !!now.look;
  for (const c of now.cases) {
    const name = `case:${c.case}`, t = await recall(name), input = { case: c.case };
    parents.set(name, c.parent);
    const finished = ["ready", "visit", "decided"].includes(c.status);
    if (t.busy) { moving = true; if (t.waits === "turn") line = false; continue; }
    if (t.over) continue;
    if (!t.waits) { go(people, name, onePerson, input); moving = true; }
    else if (t.waits === "turn") {
      if (finished) go(people, name, onePerson, input, "not needed");
      else if (c.may_call && c.status === "open" && c.answered && line) { go(people, name, onePerson, input, "now"); line = false; moving = true; }
    } else if (t.waits === "talk") {
      if (!now.talking.includes(c.case)) { go(people, name, onePerson, input, "over"); moving = true; }
    } else if (t.waits === "officer" && (c.status === "decided" || !finished)) go(people, name, onePerson, input, c.status);
  }
  if (!moving && now.jobs.some((j: any) => j.status === "running" && !j.all_seen)) await ask("clock");
}

const jobs = new Map<number, any>();
say(`Omega is at work for ${APP}.`);
for (;;) { await look_around(); await wait(Number(process.env.STILLHERE_LOOK_MS ?? 300)); }
