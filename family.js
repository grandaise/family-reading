/* 구글 로그인과 가족 기록 (Firebase Authentication + Firestore).
   members/{이메일}: 등록된 가족 · requests/{이메일}: 등록 요청
   state/shelf: 읽음 표시·보유 · state/plan: 직접 바꾼 읽는 순서 · books/{책 번호}/posts: 독후 정리·대화
   누가 무엇을 할 수 있는지는 firestore.rules 가 정한다. */
import { config, googleClientId } from "./firebase-config.js";
import { initializeApp } from "https://www.gstatic.com/firebasejs/13.5.1/firebase-app.js";
import { getAuth, GoogleAuthProvider, onAuthStateChanged, signInWithCredential, signInWithPopup, signOut } from "https://www.gstatic.com/firebasejs/13.5.1/firebase-auth.js";
import {
  getFirestore, collection, doc, getDoc, setDoc, addDoc, updateDoc, deleteDoc, onSnapshot, query, orderBy, writeBatch, serverTimestamp,
} from "https://www.gstatic.com/firebasejs/13.5.1/firebase-firestore.js";

export const configured = !!config;
let auth, db, stops = [];
// status: loading(확인 중) · out(로그인 전) · guest(로그인했지만 미등록) · member(가족) · error(연결 실패)
const S = { status: "loading", email: "", name: "", admin: false, requested: false, members: {}, requests: {}, shelf: null, plan: null };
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
    Object.assign(S, { email: "", name: "", admin: false, requested: false, members: {}, requests: {}, shelf: null, plan: null });
    if (!user) { S.status = "out"; return notify(S, "auth"); }
    S.email = user.email.toLowerCase(); S.name = clean(user.displayName, S.email.split("@")[0]); S.status = "loading"; notify(S, "auth");
    const fail = e => { if (t !== turn) return; console.error(e); S.status = "error"; notify(S, "auth"); };
    // 관리자만 읽을 수 있는 문서로 관리자 여부를 확인한다 (문서가 없어도 읽기는 허용됨)
    try { await getDoc(ref("admin", "check")); S.admin = true; }
    catch (e) { if (e.code !== "permission-denied") return fail(e); }
    if (t !== turn) return;
    const on = (r, cb) => { const stop = onSnapshot(r, s => { if (t === turn) cb(s); }, fail); stops.push(stop); return stop; };
    const enter = () => {
      on(collection(db, "members"), s => {
        S.members = Object.fromEntries(s.docs.map(d => [d.id, d.data().name]));
        if (S.members[S.email]) S.name = S.members[S.email];
        notify(S, "members");
      });
      on(ref("state", "shelf"), s => { S.shelf = s.data() || {}; ready(); });
      on(ref("state", "plan"), s => { S.plan = s.data() || {}; ready(); });
      if (S.admin) on(collection(db, "requests"), s => { S.requests = Object.fromEntries(s.docs.map(d => [d.id, d.data().name])); notify(S, "members"); });
    };
    const ready = () => {
      if (!S.shelf || !S.plan) return;
      const first = S.status !== "member"; S.status = "member"; notify(S, first ? "auth" : "state");
    };
    let entered = false;
    on(ref("members", S.email), async s => { // 승인되면 새로고침 없이 바로 들어오고, 빠지면 바로 나간다
      if (s.exists() || S.admin) {
        if (S.admin && !s.exists() && !s.metadata.fromCache) setDoc(ref("members", S.email), { name: S.name, at: serverTimestamp() }).catch(fail);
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
export async function googleButton(box, fail) {
  if (!googleClientId) throw new Error("googleClientId 없음");
  gsi ||= new Promise((ok, no) => {
    const s = document.createElement("script"); s.src = "https://accounts.google.com/gsi/client"; s.async = true;
    s.onload = ok; s.onerror = () => { gsi = null; no(new Error("구글 로그인 버튼을 불러오지 못함")); }; document.head.append(s);
  });
  await gsi;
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

export const setStatus = (n, v) => setDoc(ref("state", "shelf"), { status: { [n]: v } }, { merge: true });
export const setOwned = map => setDoc(ref("state", "shelf"), { owned: map }, { merge: true });
export async function savePlan(dates, status) { // dates: {책 번호: {start, end, from}}
  const b = writeBatch(db);
  b.set(ref("state", "plan"), { dates, by: S.email, at: serverTimestamp() });
  if (Object.keys(status).length) b.set(ref("state", "shelf"), { status }, { merge: true });
  await b.commit();
}

const posts = n => collection(db, "books", String(n), "posts");
export const watchPosts = (n, cb, fail) => onSnapshot(query(posts(n), orderBy("at")), s =>
  cb(s.docs.map(d => { const v = d.data({ serverTimestamps: "estimate" }); return { id: d.id, ...v, at: v.at.toDate(), edited: !!v.edited }; })), fail);
export const addPost = (n, text) => addDoc(posts(n), { text, by: S.email, name: S.name.slice(0, 20), at: serverTimestamp() });
export const editPost = (n, id, text) => updateDoc(doc(posts(n), id), { text, edited: serverTimestamp() });
export const removePost = (n, id) => deleteDoc(doc(posts(n), id));
