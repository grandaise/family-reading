/* 구글 로그인과 가족 기록 (Firebase Authentication + Firestore).
   members/{이메일}: 등록된 가족(전체 목록은 관리자만 봄) · requests/{이메일}: 등록 요청
   state/shelf: 보유 · books/{책 번호}/posts: 독후 정리·대화
   library/{책 번호}: 가족이 등록한 책 · removed/{책 번호}: 목록에서 삭제한 책 · readers/{이메일}: 개인 독서 목록(본인이 공개해야 다른 가족이 봄, 관리자는 항상) · coverq/{책 번호}: 표지를 찾아야 하는 책 · keywords/{번호}: 추천받을 키워드(가족 공용)
   (state/plan 과 shelf.status 는 예전 3년 일정의 기록이라 쓰지 않는다)
   누가 무엇을 할 수 있는지는 firestore.rules 가 정한다. */
import { config, googleClientId } from "./firebase-config.js";
import { initializeApp } from "https://www.gstatic.com/firebasejs/13.5.1/firebase-app.js";
import { getAuth, GoogleAuthProvider, onAuthStateChanged, signInWithCredential, signInWithPopup, signOut } from "https://www.gstatic.com/firebasejs/13.5.1/firebase-auth.js";
import {
  getFirestore, collection, doc, getDoc, setDoc, addDoc, updateDoc, deleteDoc, onSnapshot, query, where, orderBy, writeBatch, serverTimestamp, deleteField,
} from "https://www.gstatic.com/firebasejs/13.5.1/firebase-firestore.js";

export const configured = !!config;
let auth, db, stops = [];
// status: loading(확인 중) · out(로그인 전) · guest(로그인했지만 미등록) · member(가족) · error(연결 실패)
const EMPTY = { shelf: null, library: null, removed: null, mine: null, others: null }; // null = 아직 못 받음
const S = { status: "loading", email: "", name: "", admin: false, requested: false, members: {}, requests: {}, needRules: false, ...EMPTY };
const ref = (...p) => doc(db, ...p);
const clean = (name, fallback) => ((name || "").trim() || fallback).slice(0, 20);

export function watch(notify) {
  if (!config) { S.status = "out"; notify(S, "auth"); return; }
  const app = initializeApp(config);
  auth = getAuth(app); auth.languageCode = "ko"; db = getFirestore(app);
  let turn = 0;
  const reset = () => { stops.forEach(f => f()); stops = []; };
  onAuthStateChanged(auth, async user => {
    const t = ++turn; reset();
    Object.assign(S, { email: "", name: "", admin: false, requested: false, members: {}, requests: {}, needRules: false, ...EMPTY });
    if (!user) { S.status = "out"; return notify(S, "auth"); }
    S.email = user.email.toLowerCase(); S.name = clean(user.displayName, S.email.split("@")[0]); S.status = "loading"; notify(S, "auth");
    const fail = e => { if (t !== turn) return; console.error(e); S.status = "error"; notify(S, "auth"); };
    // 관리자만 읽을 수 있는 문서로 관리자 여부를 확인한다 (문서가 없어도 읽기는 허용됨)
    try { await getDoc(ref("admin", "check")); S.admin = true; }
    catch (e) { if (e.code !== "permission-denied") return fail(e); }
    if (t !== turn) return;
    const on = (r, cb) => { const stop = onSnapshot(r, s => { if (t === turn) cb(s); }, fail); stops.push(stop); return stop; };
    const enter = () => {
      if (S.admin) on(collection(db, "members"), s => {
        S.members = Object.fromEntries(s.docs.map(d => [d.id, d.data().name]));
        if (S.members[S.email]) S.name = S.members[S.email];
        notify(S, "members");
      });
      on(ref("state", "shelf"), s => { S.shelf = s.data() || {}; ready(); });
      const table = (name, pick, from = collection(db, name), prepare) => {
        let last = 0;
        const stop = onSnapshot(from, async s => {
          const now = ++last, got = Object.fromEntries(s.docs.map(d => [d.id, pick(d.data())]));
          const use = prepare && await prepare(got);
          if (t !== turn || now !== last) return; // 기다리는 사이에 더 새로운 기록이 왔다
          if (use) use();
          S[name] = got; ready();
        }, e => {
          if (e.code !== "permission-denied" || t !== turn) return fail(e);
          S[name] = {}; S.needRules = true; ready(); // 새 보안 규칙을 게시하기 전이면 나머지 기능은 그대로 쓰게 한다
        });
        stops.push(stop);
      };
      table("library", d => d); table("removed", d => d);
      // 내 목록과, 본인이 공개한 다른 가족의 목록만 받는다 (나머지는 보안 규칙이 막는다). 관리자는 모두 받는다
      on(ref("readers", S.email), s => { S.mine = s.data() || {}; ready(); });
      const readers = collection(db, "readers");
      if (S.admin) table("others", d => d.books || {}, readers);
      else table("others", d => d.books || {}, query(readers, where("share", "==", true)), async got => {
        // 가족 전체 목록은 관리자만 읽으므로 공개한 사람의 이름만 하나씩 확인한다. 가족에서 빠진 사람은 이름이 없어서 보이지 않는다
        const names = await Promise.all(Object.keys(got).filter(m => m !== S.email).map(m =>
          getDoc(ref("members", m)).then(d => d.exists() && [m, d.data().name], e => { console.error(e); return false; })));
        return () => { S.members = { ...Object.fromEntries(names.filter(Boolean)), [S.email]: S.name }; };
      });
      if (S.admin) on(collection(db, "requests"), s => { S.requests = Object.fromEntries(s.docs.map(d => [d.id, d.data().name])); notify(S, "members"); });
    };
    const ready = () => {
      if (Object.keys(EMPTY).some(k => !S[k])) return;
      S.readers = { ...S.others, [S.email]: S.mine.books || {} }; S.share = !!S.mine.share;
      const first = S.status !== "member"; S.status = "member"; notify(S, first ? "auth" : "state");
    };
    let entered = false;
    on(ref("members", S.email), async s => { // 승인되면 새로고침 없이 바로 들어오고, 빠지면 바로 나간다
      if (s.exists() || S.admin) {
        if (S.admin && !s.exists() && !s.metadata.fromCache) setDoc(ref("members", S.email), { name: S.name, at: serverTimestamp() }).catch(fail);
        if (!S.admin) { S.name = s.data().name; S.members = { ...S.members, [S.email]: S.name }; if (entered) notify(S, "members"); }
        if (!entered) { entered = true; enter(); }
        return;
      }
      if (entered) return location.reload();
      try { S.requested = (await getDoc(ref("requests", S.email))).exists(); } catch (e) { return fail(e); }
      if (t === turn && !entered) { S.status = "guest"; notify(S, "auth"); }
    });
  });
}

// 구글이 직접 그려 주는 로그인 버튼. firebaseapp.com 중간 페이지를 거치지 않아 아이폰 Chrome 등의 "missing initial state" 오류를 피한다.
let gsi = null;
export function loadGsi() {
  return gsi ||= new Promise((ok, no) => {
    const s = document.createElement("script"); s.src = "https://accounts.google.com/gsi/client"; s.async = true;
    s.onload = ok; s.onerror = () => { gsi = null; no(new Error("구글 로그인 버튼을 불러오지 못함")); }; document.head.append(s);
  });
}
export async function googleButton(box, fail) {
  if (!googleClientId) throw new Error("googleClientId 없음");
  await loadGsi();
  google.accounts.id.initialize({
    client_id: googleClientId, ux_mode: "popup", auto_select: false,
    callback: r => signInWithCredential(auth, GoogleAuthProvider.credential(r.credential)).catch(fail),
  });
  google.accounts.id.renderButton(box, { type: "standard", theme: "outline", size: "large", shape: "pill", text: "signin_with", locale: "ko", width: Math.min(400, box.clientWidth) }); // 구글이 허용하는 최대 너비가 400
}
// 위 버튼을 쓸 수 없을 때의 예비 방법
export function login() {
  const p = new GoogleAuthProvider(); p.setCustomParameters({ prompt: "select_account" });
  return signInWithPopup(auth, p);
}
export const logout = () => signOut(auth);

export async function requestAccess(name) {
  await setDoc(ref("requests", S.email), { name: clean(name, S.name), at: serverTimestamp() });
  S.requested = true;
}
export async function approve(email, name) {
  const b = writeBatch(db);
  b.set(ref("members", email), { name: clean(name, email.split("@")[0]), at: serverTimestamp() }); b.delete(ref("requests", email));
  await b.commit();
}
export const addMember = (email, name) => approve(email.trim().toLowerCase(), name);
export const reject = email => deleteDoc(ref("requests", email));
export const rename = (email, name) => updateDoc(ref("members", email), { name: clean(name, email.split("@")[0]) });
export const removeMember = email => deleteDoc(ref("members", email));

export const setOwned = map => setDoc(ref("state", "shelf"), { owned: map }, { merge: true });
// 책 번호: 처음 목록은 GitHub 이슈 번호, 가족이 등록한 책은 등록한 시각(밀리초)
export async function addBook(data) {
  const n = Date.now();
  await setDoc(ref("library", String(n)), { ...data, by: S.email, name: S.name.slice(0, 20), at: serverTimestamp() });
  return n;
}
export async function editBook(n, data) {
  if (!S.library[n]) return setDoc(ref("library", String(n)), { ...data, by: S.email, name: S.name.slice(0, 20), at: serverTimestamp() });
  await updateDoc(ref("library", String(n)), { ...data, edited: serverTimestamp() });
  if (data.cover) deleteDoc(ref("coverq", String(n))).catch(e => console.error(e)); // 표지를 직접 넣었으면 더 찾지 않는다
}
// 표지 찾기 부탁 (scripts/fetch_covers.py --family 가 읽는다)
export const askCover = (n, { title, author, publisher }) => setDoc(ref("coverq", String(n)), { title, author, publisher });
export async function setCover(n, cover) { await updateDoc(ref("library", String(n)), { cover }); await deleteDoc(ref("coverq", String(n))); }
export async function removeBook(n, title) {
  await setDoc(ref("removed", String(n)), { title, by: S.email, at: serverTimestamp() });
  if (S.library[n]) deleteDoc(ref("coverq", String(n))).catch(e => console.error(e)); // 삭제한 책의 제목은 공개된 곳에 남기지 않는다
}
// 추천받을 키워드. 번호 = 넣은 시각(밀리초). scripts/fetch_keywords.py 가 읽어서 연관된 책을 찾는다
export const watchKeywords = (cb, fail) => onSnapshot(collection(db, "keywords"), s => cb(s.docs.map(d => ({ id: d.id, word: d.data().word }))), fail);
export async function addKeyword(word) { const n = String(Date.now()); await setDoc(ref("keywords", n), { word }); return n; }
export const removeKeyword = n => deleteDoc(ref("keywords", n));
export const restoreBook = n => deleteDoc(ref("removed", String(n)));
// st: want(읽고 싶어요) · reading(읽는 중) · done(다 읽음) · ""(목록에서 빼기)
// 캘린더에 넣은 일정이 남아 있으면(keep) 일정을 지울 수 있게 기록은 두고 목록에서만 뺀다. 목표일은 읽는 중일 때만 둔다
export const setMine = (n, st, keep) => setDoc(ref("readers", S.email), {
  books: { [n]: st || keep ? { st, at: Date.now(), ...(st !== "reading" && { goal: deleteField() }) } : deleteField() },
}, { merge: true });
export const setShare = on => setDoc(ref("readers", S.email), { share: on }, { merge: true });
// 읽는 중인 책의 목표일 (YYYY-MM-DD, 비우면 지움). synced: 캘린더에서 읽어 온 날짜
export const setGoal = (n, goal, synced) => setDoc(ref("readers", S.email), { books: { [n]: { goal: goal || deleteField(), ...(synced && { evGoal: goal }) } } }, { merge: true });
// 구글 캘린더 일정 (calendar.js)
export const setCal = (n, v) => setDoc(ref("readers", S.email), { books: { [n]: { ev: v?.ev || deleteField(), evGoal: v?.evGoal || deleteField() } } }, { merge: true });

const posts = n => collection(db, "books", String(n), "posts");
export const watchPosts = (n, cb, fail) => onSnapshot(query(posts(n), orderBy("at")), s =>
  cb(s.docs.map(d => { const v = d.data({ serverTimestamps: "estimate" }); return { id: d.id, ...v, at: v.at.toDate(), edited: !!v.edited }; })), fail);
export const addPost = (n, text) => addDoc(posts(n), { text, by: S.email, name: S.name.slice(0, 20), at: serverTimestamp() });
export const editPost = (n, id, text) => updateDoc(doc(posts(n), id), { text, edited: serverTimestamp() });
export const removePost = (n, id) => deleteDoc(doc(posts(n), id));
