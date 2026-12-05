import { api } from "./api.js";

export const ctx = {
  user: null,
  meta: null,
  timers: [],
};

export function every(ms, fn) {
  ctx.timers.push(setInterval(fn, ms));
}

export function clearTimers() {
  ctx.timers.forEach(clearInterval);
  ctx.timers = [];
}

export function go(hash) {
  if (location.hash === hash) window.dispatchEvent(new HashChangeEvent("hashchange"));
  else location.hash = hash;
}

export async function ensureMeta() {
  if (!ctx.meta) ctx.meta = await api("/meta");
  return ctx.meta;
}
