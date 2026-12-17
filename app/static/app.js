"use strict";
const byId = (id) => document.getElementById(id);
const page = byId("page"),
  card = byId("card"),
  detail = byId("detail");
const pause = byId("pause"),
  state = byId("state");
const nav = [...document.querySelectorAll("nav a")];
let room,
  active,
  play,
  sequence = 0,
  group = 0;
const sections = el("select");
sections.setAttribute("aria-label", "Visit another section");
sections.id = "sections";
sections.hidden = true;
for (const a of nav) sections.add(new Option(a.textContent, a.hash));
sections.onchange = () => {
  location.hash = sections.value;
};
nav[0].parentNode.after(sections);

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function error() {
  const message = "Couldn’t complete that. Check the mini and try again.";
  if (card.open) {
    detail.querySelector("[role=alert]")?.remove();
    const warning = el("small", message);
    warning.role = "alert";
    detail.prepend(warning);
  } else byId("error").textContent = message;
}
function button(label, fn, cls) {
  const b = el("button", label, cls);
  b.type = "button";
  b.onclick = async () => {
    b.disabled = true;
    try {
      await fn();
    } catch {
      error();
    } finally {
      b.disabled = false;
    }
  };
  return b;
}
async function request(path, method = "GET", body) {
  const response = await fetch("/api/" + path, {
    method,
    cache: "no-store",
    credentials: "same-origin",
    redirect: "error",
    headers: { "Content-Type": "application/json", "X-Mia-Control": "owner" },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw Error(response.status);
  return response.json();
}
function date(seconds, full = false) {
  const d = new Date(seconds * 1000);
  const t = el(
    "time",
    d.toLocaleString(
      undefined,
      full
        ? {
            weekday: "long",
            month: "long",
            day: "numeric",
            hour: "numeric",
            minute: "2-digit",
          }
        : { month: "short", day: "numeric", year: "numeric" },
    ),
  );
  t.dateTime = d.toISOString();
  return t;
}
function show(title, ...contents) {
  byId("heading").textContent = title;
  detail.replaceChildren(...contents);
  if (!card.open) card.showModal();
  card.scrollTop = 0;
}
byId("close").onclick = () => card.close();
card.onclick = (e) => {
  const r = card.getBoundingClientRect();
  if (
    e.target === card &&
    (e.clientX < r.left ||
      e.clientX > r.right ||
      e.clientY < r.top ||
      e.clientY > r.bottom)
  )
    card.close();
};
card.onclose = () => {
  play?.pause();
  detail.replaceChildren();
};
function row(title, stamp, select) {
  const r = button("", select, "row");
  r.append(el("span", title), stamp, el("span", "›", "arrow"));
  page.append(r);
}
function empty(text) {
  page.append(el("p", text, "empty"));
}
function diary() {
  if (!room.diary.length) return empty("No diary entries yet.");
  for (const entry of room.diary) {
    const letter = el("article", null, "letter");
    letter.append(el("p", entry.text), date(entry.created_at, true));
    page.append(letter);
  }
}
function field(name, value, type = "textarea") {
  const control = el(type);
  control.value = value || "";
  control.required = true;
  const label = el("label", name);
  label.append(control);
  return { control, label };
}
async function done() {
  card.close();
  await load();
}
function link(label, url) {
  const a = el("a", label);
  if (url && new URL(url).protocol === "https:") {
    a.href = url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
  }
  return a;
}
function voice(n) {
  const feedback = (action, text) =>
    request("notes/" + n.id + "/feedback", "POST", { action, text });
  play = new Audio("/api/notes/" + encodeURIComponent(n.id) + "/audio");
  play.controls = true;
  play.onplaying = () => {
    play.onplaying = null;
    feedback("played").catch(error);
  };
  play.onerror = () => {
    if (card.open)
      detail.prepend(el("small", "Audio unavailable. The text is below."));
  };
  const reply = field("Reply to this note", n.reply);
  reply.control.maxLength = 1200;
  const responses = el("div", null, "stack");
  if (n.feedback === "spoken")
    responses.append(el("small", "Answered by voice"));
  else if (n.reply)
    responses.append(el("small", "Your reply"), el("p", n.reply));
  else
    responses.append(
      reply.label,
      button("Save reply", async () => {
        if (!reply.control.reportValidity()) return;
        await feedback("typed", reply.control.value);
        await done();
      }),
      button("Dismiss note", async () => {
        await feedback("dismissed");
        await done();
      }),
    );
  show(n.source, date(n.created, true), play, el("p", n.text), responses);
  if (n.link) detail.append(link("Open source", n.link));
  play.play().catch(() => {});
}
function notes() {
  if (!room.notes.length) return empty("No voice notes yet.");
  for (const n of room.notes)
    row("▷　" + n.summary, el("small", Math.round(n.seconds) + " sec"), () =>
      voice(n),
    );
}
function edit(m) {
  const form = el("form", null, "stack");
  const fact = field("Memory", m?.fact);
  const affect = field("How it felt for both of us", m?.affect);
  const category = field("Topic", m?.category || "general", "input");
  const layer = field("Collection", null, "select");
  for (const l of ["core", "long", "episodic"])
    layer.control.add(new Option(l, l));
  layer.control.value = m?.layer || "long";
  layer.control.disabled = !!m;
  affect.control.required = false;
  const path = "memories" + (m ? "/" + m.id : "");
  const save = el("button", "Save memory");
  form.append(fact.label, affect.label, category.label, layer.label, save);
  form.onsubmit = async (e) => {
    e.preventDefault();
    save.disabled = true;
    try {
      await request(path, m ? "PUT" : "POST", {
        fact: fact.control.value,
        affect: affect.control.value,
        category: category.control.value,
        layer: layer.control.value,
      });
      await done();
    } catch {
      error();
    } finally {
      save.disabled = false;
    }
  };
  if (m)
    form.append(
      button("Delete memory", async () => {
        if (
          confirm(
            "Remove from active memory? Earlier versions remain in private Git history.",
          )
        ) {
          await request(path, "DELETE");
          await done();
        }
      }),
    );
  show(m ? "Edit memory" : "New memory", form);
}
function memory() {
  const tools = el("div", null, "controls");
  const download = el("a", "Export Markdown");
  download.href = "/api/memories/export";
  download.download = "mia-memory.zip";
  tools.append(
    button("Add memory", () => edit()),
    download,
  );
  page.append(tools);
  if (!room.memory.length) return empty("No shared memories yet.");
  for (const m of room.memory)
    row(m.fact.slice(0, 115), el("small", m.layer + " · " + m.category), () =>
      edit(m),
    );
}
function day() {
  for (const proposal of room.proposals || [])
    row(proposal.title, el("small", "Issue draft"), () => {
      show(
        proposal.repository,
        el("p", proposal.title),
        el("small", "Ready for review. Nothing published."),
      );
    });
  for (const c of room.cards.slice().reverse())
    row(c.title, date(c.created), () => {
      show("Saved for you", el("p", c.title));
      if (c.url) detail.append(link("Open link", c.url));
    });
  for (const d of room.week
    .slice()
    .reverse()
    .filter((d) => d.observed)) {
    row(
      d.date,
      el(
        "small",
        d.notes === 0
          ? "No notes"
          : d.spoken +
              " spoken · " +
              d.dismissed +
              " dismissed · " +
              d.unanswered +
              " unanswered",
      ),
      async () => {
        const entries = await request("room/day/" + d.date);
        const list = el("div", null, "stack");
        if (!entries.length) list.append(el("p", "No decisions recorded."));
        for (const entry of entries.slice().reverse()) {
          const block = el("article");
          block.append(
            date(entry.time, true),
            el(
              "p",
              [
                entry.source,
                entry.decision,
                entry.tool,
                entry.reason,
                entry.outcome,
              ]
                .filter(Boolean)
                .join(" · "),
            ),
          );
          list.append(block);
        }
        show(d.date, list);
      },
    );
  }
}
function archive() {
  if (!room.archive.length) return empty("No conversations archived yet.");
  for (const item of room.archive)
    row(item.title, date(item.updated_at), async () => {
      const record = await request(
        "conversations/" + encodeURIComponent(item.id),
      );
      const paper = el("article");
      for (const entry of record.messages) {
        if (!["user", "assistant"].includes(entry.role)) continue;
        paper.append(
          el("small", entry.role === "user" ? "You" : "Mia"),
          el("p", entry.content),
        );
      }
      show(item.title, paper);
    });
}
function render() {
  if (!room) return;
  const selected = nav.find((a) => a.hash === location.hash) || nav[0];
  for (const a of nav) a.removeAttribute("aria-current");
  selected.setAttribute("aria-current", "page");
  if (active !== selected.hash.slice(1)) group = 0;
  active = selected.hash.slice(1);
  sections.hidden = active === "diary";
  sections.value = selected.hash;
  nav[0].parentNode.hidden = !sections.hidden;
  page.setAttribute("aria-label", selected.textContent);
  page.replaceChildren();
  if (active !== "diary") page.append(el("h2", selected.textContent));
  ({ diary, notes, memory, day, archive })[active]();
  const rows = [...page.querySelectorAll(".row")];
  const count = active === "memory" ? 2 : 3;
  group = Math.min(group, Math.max(0, Math.ceil(rows.length / count) - 1));
  rows.forEach((row, i) => {
    row.hidden = Math.floor(i / count) !== group;
  });
  if (rows.length > count) {
    const picker = el("select");
    picker.setAttribute("aria-label", "Browse entries");
    for (let i = 0; i < rows.length; i += count)
      picker.add(
        new Option(
          i + 1 + "–" + Math.min(rows.length, i + count) + " of " + rows.length,
          String(i / count),
        ),
      );
    picker.value = String(group);
    picker.onchange = () => {
      group = Number(picker.value);
      render();
      page.querySelector(".row:not([hidden])")?.focus();
    };
    page.append(picker);
  }
}
function status(data) {
  const offline =
    !data ||
    data.ready === false ||
    (data.models &&
      (!data.models.tts || !(data.models.asr || data.models.asr_fast)));
  document.documentElement.dataset.state = offline
    ? "offline"
    : data.quiet
      ? "sleep"
      : "rest";
  state.textContent = offline
    ? "Mini unavailable"
    : data.quiet
      ? "Asleep"
      : data.paused
        ? "Actions paused"
        : "Here";
  pause.disabled = !data;
  pause.dataset.paused = String(!!data?.paused);
  pause.textContent = data?.paused ? "Resume actions" : "Pause actions";
}
async function load() {
  const mine = ++sequence;
  try {
    const data = await request("room");
    if (mine !== sequence) return;
    room = data;
    byId("error").textContent = "";
    status(room);
    render();
  } catch {
    if (mine === sequence) status(null);
  }
}
pause.onclick = async () => {
  pause.disabled = true;
  try {
    const result = await request("autonomy", "POST", {
      paused: pause.dataset.paused !== "true",
    });
    Object.assign(room, result);
    status(result);
    await load();
  } catch {
    error();
    pause.disabled = false;
  }
};
window.onhashchange = () => {
  card.close();
  render();
  window.scrollTo(0, 0);
  load();
};
document.onvisibilitychange = () => {
  if (!document.hidden && !card.open) load();
};
setInterval(async () => {
  if (document.hidden || card.open) return;
  try {
    const data = await request("health");
    if (
      !room ||
      room.note_id !== data.note_id ||
      document.documentElement.dataset.state === "offline"
    )
      return load();
    status(data);
  } catch {
    status(null);
  }
}, 15000);
load();
