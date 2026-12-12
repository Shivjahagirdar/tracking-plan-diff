import { analytics } from "./analytics";
export function onStart(source: string) {
  analytics.track("signup_started", { source, plan: "pro", experiment: "b" });
}
export function onDone() {
  analytics.track('signup_completed', { plan: "pro" });
  analytics.track("Signup Completed", { plan: "pro" });
}
