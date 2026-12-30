/*
 * The agent that reads a finished call once more. It did not take part in the call, and it is asked one thing: who was speaking?
 *
 * It picks one answer from a fixed list, and it can only add doubt. ../stillhere/second_look.py makes the list and says what a doubt changes.
 *
 *   node omega/checker.ts < calls.jsonl           reads one {"id", "ask", "form", "model"} per line, for experiments/second_look.py
 */
import { agent, agentStep, createOmega, defineWorkflow, inputStep, outputStep, structuredOutput } from "@future-agi/omega-core";
import { type Form, gemma, quiet } from "./reader.ts";

const instructions = `Below is a phone call. A computer assistant asked a family about a pensioner who was marked dead. The call may be in Hindi, English or another Indian language.
Read only what the PERSON says.`;

export const checker = (form: Form): any =>
  agent({
    id: "checker", name: "Checker", model: "gemma", tools: [], temperature: 0, instructions,
    output: structuredOutput({ type: "object", additionalProperties: false, required: Object.keys(form), properties: Object.fromEntries(Object.entries(form).map(([k, v]) => [k, { type: "string", enum: v }])) } as any),
  } as any);

if (process.argv[1]?.endsWith("checker.ts")) {
  const lines = (await new Response(process.stdin as any).text()).split("\n").filter(Boolean).map((l) => JSON.parse(l));
  const app = createOmega({ trace: quiet, providers: [gemma(lines[0].model)] });
  for (const call of lines) {
    const began = Date.now();
    const once: any = defineWorkflow({ id: "check-once", name: "Check once", outputNodeId: "out", steps: [inputStep("in"), agentStep("check", checker(call.form), { input: "{{input.ask}}" }), outputStep("out", { input: "{{nodes.check.content}}" })] });
    const run: any = await app.runWorkflow(once, { ask: call.ask }).catch((e: Error) => ({ error: e.message }));
    console.log(JSON.stringify({ id: call.id, reading: run.output ?? null, error: run.error, ms: Date.now() - began }));
  }
}
