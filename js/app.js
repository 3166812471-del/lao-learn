import { loadContent, wrongBook } from "./store.js";
import { requestPersist } from "./storage.js";
import { route, start, go } from "./router.js";
import { lettersHome, learnView, quizView, letterReviewView } from "./views/letters.js";
import { wordsHome, studyView, categoryView } from "./views/words.js";
import { wrongView } from "./views/wrong.js";
import { meView } from "./views/me.js";

const app = document.getElementById("app");
const view = document.getElementById("view");

route("#/letters", lettersHome, { tab: "letters" });
route("#/learn/:levelId", learnView);
route("#/quiz/:levelId", quizView);
route("#/lreview/:mode", letterReviewView);
route("#/words", wordsHome, { tab: "words" });
route("#/study/:mode", studyView);
route("#/catstudy/:cat", studyView);
route("#/cat/:id", categoryView, { tab: "words" });
route("#/wrong", wrongView, { tab: "wrong" });
route("#/me", meView, { tab: "me" });

// Any element with data-go navigates (works for content rendered later, too).
document.addEventListener("click", (e) => {
  const t = e.target.closest("[data-go]");
  if (t) { e.preventDefault(); go(t.dataset.go); }
});

function updateBadge() {
  const n = wrongBook("w").length + wrongBook("l").length;
  const b = document.querySelector('[data-tab="wrong"] .badge');
  if (!b) return;
  b.textContent = n > 99 ? "99+" : n;
  b.classList.toggle("hidden", !n);
}

await loadContent();
requestPersist();

start((viewFn, params, tab) => {
  document.querySelectorAll(".sheet, .scrim").forEach((n) => n.remove());
  const out = viewFn(params) || {};
  if (!out.el) return;
  app.classList.toggle("immersive", !!out.immersive);
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === tab));
  out.el.classList.add("view-enter");
  view.replaceChildren(out.el);
  scrollTo(0, 0);
  updateBadge();
});

if ("serviceWorker" in navigator && location.protocol !== "file:") {
  navigator.serviceWorker.register("sw.js").catch(() => {});
}
