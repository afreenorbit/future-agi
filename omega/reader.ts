/*
 * The agent that reads the officer's sentence a second time. It runs on the language model of this computer.
 *
 * It fills in a short form about the sentence, and may only choose among the answers on the form. It never picks people and it never sees the
 * list. ../stillhere/task.py makes the form, reads the sentence itself, and compares: where the two do not agree, the officer is asked.
 *
 *   node omega/reader.ts < sentences.jsonl        reads one {"words", "ask", "form", "model"} per line, for experiments/tasks.py
 */
import { agent, agentStep, chatCompletionsModel, createOmega, defineWorkflow, inputStep, outputStep, structuredOutput } from "@future-agi/omega-core";

export type Form = Record<string, string[]>;

const instructions = `A pension officer writes one instruction to an assistant. The assistant has a list of pensioners who were marked dead. It can look at their records and phone their families, for everybody or for a part of the list. It can do nothing else.
Fill in the form about the instruction. The instruction can be English, Hindi or Hinglish, with typing mistakes.`;

export const reader = (form: Form): any =>
  agent({
    id: "reader", name: "Second reader", model: "gemma", tools: [], temperature: 0, instructions,
    output: structuredOutput({ type: "object", additionalProperties: false, required: Object.keys(form), properties: Object.fromEntries(Object.entries(form).map(([k, v]) => [k, { type: "string", enum: v }])) } as any),
  } as any);

/** The reader has a place of its own in the model, so that the next caller does not have to wait. It answers at once, without thinking aloud first. */
const slot = Number(process.env.STILLHERE_READER_SLOT ?? 5);
const ownSlot = (key: string) => (url: any, init: any) => fetch(url, { ...init, headers: { ...init.headers, ...(key && { authorization: `Bearer ${key}` }) }, signal: AbortSignal.timeout(60_000), body: JSON.stringify({ ...JSON.parse(init.body), id_slot: slot, cache_prompt: true, max_tokens: 400, chat_template_kwargs: { enable_thinking: false } }) });
/** The app gives the address as http://127.0.0.1:port#key. Without the key the model answers nobody. */
export const gemma = (address: string): any => {
  const [at, key = ""] = address.split("#");
  return chatCompletionsModel({ id: "gemma", model: "gemma", baseUrl: `${at}/v1`, nativeStructuredOutput: true, fetch: ownSlot(key) } as any);
};
/** The officer's words may hold names, so Omega keeps no record of this agent here. Future AGI gets its steps, times and tokens, and none of the words. */
export const quiet: any = { record() {} };

/** One sentence, on its own. */
export const readOnce = (form: Form): any => defineWorkflow({ id: "read-once", name: "Read once", outputNodeId: "out", steps: [inputStep("in"), agentStep("read", reader(form), { input: "{{input.ask}}" }), outputStep("out", { input: "{{nodes.read.content}}" })] });

if (process.argv[1]?.endsWith("reader.ts")) {
  const lines = (await new Response(process.stdin as any).text()).split("\n").filter(Boolean).map((l) => JSON.parse(l));
  const app = createOmega({ trace: quiet, providers: [gemma(lines[0].model)] });
  for (const seen of lines) {
    const began = Date.now();
    const run: any = await app.runWorkflow(readOnce(seen.form), { ask: seen.ask }).catch((e: Error) => ({ error: e.message }));
    console.log(JSON.stringify({ words: seen.words, reading: run.output ?? null, error: run.error, ms: Date.now() - began }));
  }
}
