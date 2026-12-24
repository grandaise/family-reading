// 공개돼도 되는 연결 주소들이고, 기록 접근은 firestore.rules 가 막는다.
// config: Firebase 콘솔 → 프로젝트 설정 → 내 앱의 firebaseConfig
export const config = {
  apiKey: "AIzaSyCqNQQ8yxgsNDOHa4yTjE6-tBfNR410dmE",
  authDomain: "family-reading-d98e7.firebaseapp.com",
  projectId: "family-reading-d98e7",
  storageBucket: "family-reading-d98e7.firebasestorage.app",
  messagingSenderId: "203510536804",
  appId: "1:203510536804:web:d4fd384c8580a76a381d71",
};
// googleClientId: Google Cloud 콘솔 → 사용자 인증 정보의 웹 클라이언트 ID (승인된 자바스크립트 원본에 사이트 주소가 있어야 함).
// 팀 WBS 프로젝트의 ID라서, 이 Firebase 프로젝트의 Google 로그인 설정에 외부 클라이언트 ID로 허용돼 있어야 한다
export const googleClientId = "57837542302-bjvrepne6uqs16te9tajq0fm4iehh800.apps.googleusercontent.com";
// calendarClientId: 목표일을 캘린더에 넣을 때만 쓴다. 이 Firebase 프로젝트의 웹 클라이언트라서 팀 WBS 설정과는 관계없다.
// 이 프로젝트에서 Google Calendar API를 켜고, 이 클라이언트의 승인된 자바스크립트 원본에 사이트 주소를 넣어야 한다
export const calendarClientId = "203510536804-9c8a0aalqat25d0r3an2d4ansf5r3sf3.apps.googleusercontent.com";
