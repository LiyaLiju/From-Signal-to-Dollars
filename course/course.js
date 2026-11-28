(() => {
  const lessons = window.LESSONS,
    media = window.COURSE_MEDIA;
  const find = (id) => document.getElementById(id);
  const key = "cs4973.checkpoint.8e2c621.study.v1";
  let saved = {};
  try {
    saved = JSON.parse(localStorage.getItem(key)) || {};
  } catch {}
  let index = 0,
    question = 0,
    film = false;
  const current = () => lessons[index];
  const solved = (id, q) => saved[id]?.[q] === true;
  const complete = (l) => l.quiz.every((_, i) => solved(l.id, i));
  function remember(id, q) {
    saved[id] = { ...saved[id], [q]: true };
    try {
      localStorage.setItem(key, JSON.stringify(saved));
    } catch {}
    navigation();
  }
  const number = (i) => String(i + 1).padStart(2, "0");
  function navigation() {
    find("navigation").innerHTML = lessons
      .map(
        (l, i) =>
          '<a href="#' +
          l.id +
          '" ' +
          (i === index ? 'aria-current="page"' : "") +
          '><span class="nav-no">' +
          number(i) +
          "</span>" +
          l.name +
          (complete(l)
            ? '<span class="done" aria-label="Completed">✓</span>'
            : "") +
          "</a>",
      )
      .join("");
    const n = lessons.filter(complete).length;
    find("progress").value = n;
    find("progress-text").textContent = n + " of 7 chapters completed";
  }
  function showQuiz() {
    const l = current(),
      q = l.quiz[question];
    const [prompt, choices, answer, why] = q;
    const done = solved(l.id, question);
    find("quiz").innerHTML =
      '<p class="qnum">Question ' +
      (question + 1) +
      " of " +
      l.quiz.length +
      '</p><p class="question">' +
      prompt +
      '</p><div class="answers">' +
      choices
        .map(
          (c, i) =>
            '<button type="button" data-answer="' +
            i +
            '" ' +
            (done ? "disabled" : "") +
            ' class="' +
            (done && i === answer ? "right" : "") +
            '">' +
            c +
            "</button>",
        )
        .join("") +
      '</div><p id="feedback"></p><div id="quiz-actions"></div>';
    function finish() {
      find("feedback").textContent = "Correct. " + why;
      find("quiz-actions").innerHTML =
        question + 1 < l.quiz.length
          ? '<button class="check-action" id="next-q">Next question →</button>'
          : '<p><strong>Chapter completed.</strong> <button class="small-button" id="review-q">Review answers</button></p>';
      if (find("next-q"))
        find("next-q").onclick = () => {
          question++;
          showQuiz();
        };
      if (find("review-q"))
        find("review-q").onclick = () => {
          question = 0;
          showQuiz();
        };
    }
    if (done) {
      finish();
      return;
    }
    find("quiz")
      .querySelectorAll("[data-answer]")
      .forEach(
        (b) =>
          (b.onclick = () => {
            if (+b.dataset.answer === answer) {
              remember(l.id, question);
              showQuiz();
              return;
            }
            b.classList.add("wrong");
            b.disabled = true;
            find("feedback").textContent = "Try again. " + why;
          }),
      );
  }
  function stopFilm() {
    const v = find("theater").querySelector("video");
    if (v) v.pause();
  }
  function showMode(watch) {
    film = watch;
    const l = current(),
      cues = media[l.id];
    find("watch").setAttribute("aria-pressed", String(watch));
    find("explore").setAttribute("aria-pressed", String(!watch));
    find("laboratory").hidden = watch;
    find("theater").hidden = !watch;
    if (!watch) {
      stopFilm();
      return;
    }
    if (find("theater").querySelector("video")) return;
    find("theater").innerHTML =
      '<video controls preload="metadata" playsinline aria-label="' +
      l.name +
      ' narrated lesson" poster="assets/' +
      l.id +
      '.jpg" src="assets/' +
      l.id +
      '.mp4"></video>' +
      '<details><summary>Read the film transcript</summary><div class="transcript">' +
      cues
        .map((c) => "<p><strong>" + c.title + ".</strong> " + c.text + "</p>")
        .join("") +
      "</div></details>";
    const vid = find("theater").querySelector("video");
    if (typeof VTTCue !== "undefined") {
      const track = vid.addTextTrack("captions", "English", "en");
      for (const c of cues) {
        // Keep captions to short phrases; distribute time by word count per cue.
        const words = c.text.split(/\s+/),
          groups = [];
        for (let i = 0; i < words.length; i += 9)
          groups.push(words.slice(i, i + 9));
        let at = 0;
        for (const g of groups) {
          const start = c.start + ((c.end - c.start) * at) / words.length;
          at += g.length;
          track.addCue(
            new VTTCue(
              start,
              c.start + ((c.end - c.start) * at) / words.length,
              g.join(" "),
            ),
          );
        }
      }
      track.mode = "hidden";
    }
  }
  function render() {
    const requested = location.hash.slice(1);
    index = Math.max(
      0,
      lessons.findIndex((l) => l.id === requested),
    );
    const l = current();
    stopFilm();
    find("theater").replaceChildren();
    find("menu").setAttribute("aria-expanded", "false");
    navigation();
    document.title = l.name + " · From Signal to Dollars";
    find("chapter-label").textContent =
      "Chapter " + number(index) + " / 07  ·  " + l.name;
    find("title").textContent = l.title;
    find("intro").textContent = l.intro;
    find("lab-title").textContent = l.lab;
    const seconds = Math.round(media[l.id].at(-1).end);
    find("watch").textContent =
      "▷ Watch film · " +
      Math.floor(seconds / 60) +
      ":" +
      String(seconds % 60).padStart(2, "0");
    find("try").innerHTML = "<strong>Try this.</strong> " + l.try;
    find("notes").innerHTML = l.notes
      .map(([h, p]) => "<article><h3>" + h + "</h3><p>" + p + "</p></article>")
      .join("");
    find("sources").innerHTML =
      '<span class="source-label">Project sources</span>' +
      l.links
        .map(
          ([name, path]) =>
            '<a href="../' +
            path +
            '" target="_blank" rel="noopener">' +
            name +
            " ↗</a>",
        )
        .join("");
    question = l.quiz.findIndex((_, q) => !solved(l.id, q));
    if (question < 0) question = 0;
    showQuiz();
    showMode(false);
    window.COURSE_LABS[l.id]();
    find("pager").innerHTML =
      (index
        ? '<a href="#' +
          lessons[index - 1].id +
          '">← ' +
          lessons[index - 1].name +
          "</a>"
        : "<span></span>") +
      (index + 1 < lessons.length
        ? '<a class="next-link" href="#' +
          lessons[index + 1].id +
          '">Next · ' +
          lessons[index + 1].name +
          " →</a>"
        : '<a class="next-link" href="#terminal">Return to first chapter</a>');
  }
  find("menu").onclick = () => {
    const b = find("menu");
    b.setAttribute(
      "aria-expanded",
      String(b.getAttribute("aria-expanded") !== "true"),
    );
  };
  find("explore").onclick = () => showMode(false);
  find("watch").onclick = () => showMode(true);
  window.addEventListener("hashchange", () => {
    if (location.hash === "#lesson") return;
    render();
    find("lesson").focus({ preventScroll: true });
    window.scrollTo(0, 0);
  });
  // Redraw plots at the new viewport width without resetting the learner's selection.
  let timer;
  window.addEventListener("resize", () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (film) return;
      const input = find("range") || find("choose");
      if (input)
        input.dispatchEvent(
          new Event(input.type === "range" ? "input" : "change"),
        );
    }, 120);
  });
  render();
})();
