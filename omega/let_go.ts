/*
 * Omega marks a workflow as its own while it goes on with it, so that two programs never do the same step. The mark holds for five minutes. If the
 * program is killed in that moment, the next one would have to wait for those five minutes, and one family with it.
 *
 * So when this process sees a workflow for the first time, any mark on it is from a process before this one, and it is taken off. An older process that
 * is still there cannot do harm: the app sends it away (../stillhere/jobs.py, may_work), and every step may be asked for twice.
 */
import { forceReleaseWorkflowRunClaim } from "@future-agi/omega-core";

export const letGo = (store: any, run: string): Promise<boolean> => forceReleaseWorkflowRunClaim(store, run);
