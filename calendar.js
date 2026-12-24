/* 읽는 중인 책의 목표일을 본인 구글 캘린더(기본 캘린더)와 맞춘다.
   내 독서 기록(readers/{이메일}.books.{책 번호})에 goal(목표일)과 함께 ev(일정 ID), evGoal(마지막으로 캘린더와 맞춘 날짜)을 둔다.
   goal과 evGoal이 다르면 사이트에서 바꾼 것이라 캘린더에 쓰고, 같으면 캘린더의 날짜를 읽어 온다.
   허용 토큰은 한 시간짜리라 이 탭에만 두고, 끝나면 버튼을 누를 때 다시 받는다. */
import { calendarClientId } from "./firebase-config.js";
import { loadGsi, setGoal, setCal } from "./family.js";

const SCOPE = "https://www.googleapis.com/auth/calendar.events.owned"; // 본인 캘린더의 일정만
const API = "https://www.googleapis.com/calendar/v3/calendars/primary/events";
const KEY = "fr-cal-token";
let tok = null;
try { tok = JSON.parse(sessionStorage.getItem(KEY) || "null"); } catch (e) { }
const keep = t => { tok = t; try { t ? sessionStorage.setItem(KEY, JSON.stringify(t)) : sessionStorage.removeItem(KEY); } catch (e) { } };
const err = (code, message) => Object.assign(new Error(message || code), { code });

export const prepare = () => loadGsi(); // 허용 창은 누른 순간 바로 열어야 막히지 않으므로 미리 불러 둔다
export const hasToken = email => !!tok && tok.email === email && tok.until > Date.now();
export function token(email) { // 반드시 누른 순간에 바로 부른다 (앞에 await가 있으면 브라우저가 창을 막는다)
  if (hasToken(email)) return Promise.resolve();
  if (!window.google?.accounts?.oauth2) { prepare().catch(() => { }); return Promise.reject(err("not-ready")); }
  return new Promise((ok, no) => {
    google.accounts.oauth2.initTokenClient({
      client_id: calendarClientId, scope: SCOPE, login_hint: email, prompt: "", include_granted_scopes: false,
      callback: r => {
        if (r.error || !google.accounts.oauth2.hasGrantedAllScopes(r, SCOPE)) return no(err("denied", r.error));
        keep({ t: r.access_token, until: Date.now() + (r.expires_in - 60) * 1000, email }); ok();
      },
      error_callback: e => no(err(e.type || "unknown")),
    }).requestAccessToken();
  });
}

async function call(method, path = "", body) {
  if (!tok) throw err("expired");
  const r = await fetch(API + path, { method, headers: { Authorization: `Bearer ${tok.t}`, ...(body && { "Content-Type": "application/json" }) }, body: body && JSON.stringify(body) });
  if (r.status === 404 || r.status === 410) return null; // 캘린더에서 지운 일정
  if (r.status === 401) { keep(null); throw err("expired"); }
  if (!r.ok) {
    const e = (await r.json().catch(() => ({}))).error || {}, why = JSON.stringify(e);
    throw err(/accessNotConfigured|SERVICE_DISABLED/.test(why) ? "api-off" : `calendar-${r.status}`, e.message);
  }
  return r.status === 204 ? {} : r.json();
}

const plus = (d, n) => new Date(Date.parse(d) + n * 864e5).toISOString().slice(0, 10);
const today = () => new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10); // 한국 시간
// 종일 일정의 알림은 그날 0시부터 거꾸로 센다. 7일 전 아침 9시 = 7일 - 9시간. 일주일이 안 남았으면 하루 전 아침 9시
const when = goal => ({
  start: { date: goal, dateTime: null }, end: { date: plus(goal, 1), dateTime: null },
  reminders: { useDefault: false, overrides: [{ method: "popup", minutes: (goal > plus(today(), 7) ? 7 : 1) * 1440 - 540 }] },
});
const goalFrom = ev => ev.end.date ? plus(ev.end.date, -1) : ev.start.dateTime.slice(0, 10);

// 캘린더에 아직 반영하지 않은 것이 있는가. ev가 없는데 evGoal이 goal과 같으면 캘린더에서 직접 지운 일정이라 다시 넣지 않는다
export const pending = x => x.goal ? x.goal !== x.evGoal : !!x.ev;

async function syncOne(n, title, x, url) {
  if (x.ev && !x.goal) { await call("DELETE", `/${x.ev}`); return setCal(n, null); }
  if (!x.goal) return x.evGoal ? setCal(n, null) : null;
  if (pending(x)) {
    const ev = (x.ev && await call("PATCH", `/${x.ev}`, { ...when(x.goal), status: "confirmed" }))
      || await call("POST", "", { summary: `📖 ${title} 다 읽기`, description: `우리 가족 독서실에서 정한 목표일이에요.\n${url}`, transparency: "transparent", ...when(x.goal) });
    return setCal(n, { ev: ev.id, evGoal: x.goal });
  }
  if (!x.ev) return null;
  const ev = await call("GET", `/${x.ev}`);
  if (!ev || ev.status === "cancelled") return setCal(n, { ev: null, evGoal: x.goal });
  const goal = goalFrom(ev);
  if (goal === x.goal) return null;
  await setGoal(n, goal, true);
  return "moved";
}
let queue = Promise.resolve();
// items: [책 번호], read(n) → { title, url, x }. 겹쳐 불러도 차례로 처리해 같은 일정이 두 번 들어가지 않게 한다
export function sync(items, read) {
  const run = queue.then(async () => {
    let moved = 0;
    for (const n of items) { const { title, url, x } = read(n); if (await syncOne(n, title, x, url) === "moved") moved++; }
    return moved;
  });
  queue = run.catch(() => { });
  return run;
}
export async function unlink(items, read) {
  await queue;
  for (const n of items) { const { x } = read(n); if (x.ev) await call("DELETE", `/${x.ev}`); await setCal(n, null); }
  const t = tok && tok.t; keep(null);
  if (t) await new Promise(ok => { google.accounts.oauth2.revoke(t, ok); setTimeout(ok, 3000); });
}
