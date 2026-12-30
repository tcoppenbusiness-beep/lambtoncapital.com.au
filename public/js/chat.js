/* Lambton Capital website chat. Loaded by form.js.
   Live since 30 Dec 2026. To switch it off, set LIVE_ON_PRODUCTION to false here and in functions/api/chat.js. */
(function(){
  "use strict";
  var LIVE_ON_PRODUCTION = true;
  var host = location.hostname;
  var staging = host === "localhost" || host === "127.0.0.1" || /\.lambtoncapital-com-au\.pages\.dev$/.test(host);
  var cfg = window.LC_CHAT;
  if (!cfg || !(staging || (LIVE_ON_PRODUCTION && host === "lambtoncapital.com.au")) || document.getElementById("lcChat")) return;

  var KEY = "lc_chat_v1", MAX_TURNS = 15;
  var HELLO = "Hi, I'm Lambton Capital's AI assistant. Ask me about our fees, how we work or the types of commercial finance we cover. I can't assess your deal or quote rates, but I can pass your details to Thomas, our founder.";
  var STARTERS = ["What do you charge?", "What types of finance do you cover?", "How does the process work?", "Can someone contact me?"];
  var msgs = [], busy = false, sent = false, panel, log, input, sendBtn, launch;

  try { var saved = JSON.parse(sessionStorage.getItem(KEY) || "{}"); msgs = saved.msgs || []; sent = !!saved.sent; } catch(e){}
  function save(){ try { sessionStorage.setItem(KEY, JSON.stringify({ msgs: msgs, sent: sent })); } catch(e){} }

  function el(tag, attrs, kids){
    var n = document.createElement(tag), k;
    for (k in attrs || {}) { if (k === "text") n.textContent = attrs[k]; else n.setAttribute(k, attrs[k]); }
    (kids || []).forEach(function(c){ n.appendChild(c); });
    return n;
  }

  /* Text only, plus links to our own pages. Never innerHTML. */
  function inline(parent, text){
    var re = /\[([^\]]+)\]\((\/[a-z0-9\-\/#]*)\)/g, last = 0, m;
    while ((m = re.exec(text))){
      parent.appendChild(document.createTextNode(text.slice(last, m.index)));
      parent.appendChild(el("a", { href: m[2], text: m[1] }));
      last = m.index + m[0].length;
    }
    parent.appendChild(document.createTextNode(text.slice(last)));
  }
  function bubble(role, text){
    var b = el("div", { class: "lcc-msg lcc-" + role }), list = null;
    b.appendChild(el("span", { class: "visually-hidden", text: role === "user" ? "You: " : "Assistant: " }));
    text.split(/\n+/).forEach(function(line){
      line = line.trim(); if (!line) return;
      if (/^[-•] /.test(line)){
        if (!list){ list = el("ul"); b.appendChild(list); }
        var li = el("li"); inline(li, line.slice(2)); list.appendChild(li);
      } else { list = null; var p = el("p"); inline(p, line); b.appendChild(p); }
    });
    log.appendChild(b);
    return b;
  }
  function show(node){ log.scrollTop = Math.max(0, node.offsetTop - log.offsetTop - 12); }

  function build(){
    var css = el("style", { text: [
      ".lcc-launch{position:fixed;right:20px;bottom:20px;z-index:510;height:52px;padding:0 20px 0 16px;border:1px solid rgba(255,255,255,.45);border-radius:26px;background:var(--harbour);color:#fff;font:600 16px/1 var(--sans);display:inline-flex;align-items:center;gap:10px;cursor:pointer;box-shadow:0 6px 20px rgba(15,42,56,.28)}",
      ".lcc-launch:hover{background:var(--harbour-2)}.lcc-launch[hidden],.lcc[hidden]{display:none}",
      ".lcc{position:fixed;right:20px;bottom:20px;z-index:520;width:384px;height:min(620px,calc(100vh - 40px));background:var(--surface);border:1px solid var(--rule);border-radius:12px;box-shadow:0 16px 48px rgba(15,42,56,.26);display:flex;flex-direction:column;overflow:hidden;font-size:16px;line-height:1.5}",
      ".lcc-head{background:var(--harbour);color:#fff;padding:12px 8px 12px 16px;display:flex;align-items:center;justify-content:space-between}",
      ".lcc-head h2{font:600 18px/1.3 var(--serif);margin:0;color:#fff}.lcc-head p{margin:2px 0 0;font-size:14px;color:var(--footer-ink-2)}",
      ".lcc-x{width:44px;height:44px;border:0;background:none;color:#fff;cursor:pointer;border-radius:6px}.lcc-x:focus-visible{outline-color:#fff}",
      ".lcc-log{flex:1;overflow-y:auto;padding:16px;background:var(--ground);display:flex;flex-direction:column;gap:12px;overscroll-behavior:contain}",
      ".lcc-msg{max-width:90%;padding:10px 14px;border-radius:10px;overflow-wrap:anywhere}.lcc-msg p{margin:0}.lcc-msg p+p,.lcc-msg ul+p,.lcc-msg p+ul{margin-top:8px}.lcc-msg ul{margin:0;padding-left:20px}",
      ".lcc-assistant{align-self:flex-start;background:var(--surface);border:1px solid var(--rule)}.lcc-assistant a{text-decoration:underline}",
      ".lcc-user{align-self:flex-end;background:var(--harbour-2);color:#fff}",
      ".lcc-wait{color:var(--ink-2)}",
      ".lcc-chips{display:flex;flex-wrap:wrap;gap:8px}.lcc-chips button{min-height:44px;padding:8px 14px;border:1px solid var(--harbour-2);border-radius:22px;background:var(--surface);color:var(--harbour-2);font:500 15px/1.3 var(--sans);cursor:pointer}.lcc-chips button:hover{background:var(--surface-2)}",
      ".lcc-form{background:var(--surface);border:1px solid var(--rule);border-radius:10px;padding:16px;display:flex;flex-direction:column;gap:12px}.lcc-form h3{font:600 17px/1.3 var(--serif);margin:0}",
      ".lcc-form label{font-size:15px;font-weight:500;display:block;margin-bottom:4px}.lcc-form input:not([type=checkbox]),.lcc-form textarea,.lcc-form select,.lcc-ask textarea{width:100%;border:1px solid #8a969d;border-radius:6px;padding:10px 12px;font:400 16px/1.4 var(--sans);color:var(--ink);background:#fff}",
      ".lcc-form [aria-invalid=true]{border-color:var(--error)!important}.lcc-err{color:var(--error);font-size:14px;margin:4px 0 0}.lcc-err:empty{display:none}",
      ".lcc-tick{display:flex;gap:10px;align-items:flex-start}.lcc-tick input{width:22px;height:22px;flex:none;margin:1px 0 0}.lcc-tick label{font-weight:400;margin:0}.lcc-hp{position:absolute;left:-9999px}",
      ".lcc-note{font-size:14px;color:var(--ink-2);margin:0}",
      ".lcc-foot{border-top:1px solid var(--rule);padding:12px 16px;background:var(--surface)}.lcc-ask{display:flex;gap:8px;align-items:flex-end}.lcc-ask textarea{resize:none;height:48px;min-height:48px}.lcc-ask .btn{padding:0 16px}",
      ".lcc-foot .lcc-row{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:4px}.lcc-link{border:0;background:none;padding:0;min-height:44px;font:500 15px/1.3 var(--sans);color:var(--harbour-2);text-decoration:underline;cursor:pointer;white-space:nowrap}",
      "@media(max-width:767px){.lcc-launch{right:16px;bottom:calc(16px + env(safe-area-inset-bottom))}#stickyBar.visible~.lcc-launch{bottom:calc(120px + env(safe-area-inset-bottom))}}",
      "@media(max-width:520px){.lcc{left:0;right:0;bottom:0;width:auto;height:min(88vh,88dvh);border-radius:12px 12px 0 0;padding-bottom:env(safe-area-inset-bottom)}}",
      "@media print{.lcc,.lcc-launch{display:none}}"
    ].join("\n") });
    document.head.appendChild(css);

    launch = el("button", { type: "button", class: "lcc-launch", "aria-haspopup": "dialog", "aria-expanded": "false", "aria-controls": "lcChat" });
    launch.innerHTML = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true"><path d="M4 5h16v11H11l-5 4v-4H4z"/></svg>';
    launch.appendChild(el("span", { text: "Ask a question" }));
    launch.addEventListener("click", open);

    var x = el("button", { type: "button", class: "lcc-x", "aria-label": "Close chat" });
    x.innerHTML = '<svg width="20" height="20" viewBox="0 0 20 20" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 4l12 12M16 4L4 16"/></svg>';
    x.addEventListener("click", close);
    log = el("div", { class: "lcc-log", role: "log", "aria-live": "polite", tabindex: "0", "aria-label": "Conversation" });
    input = el("textarea", { id: "lccInput", rows: "1", maxlength: "800", placeholder: "Type your question" });
    sendBtn = el("button", { type: "submit", class: "btn btn-primary", text: "Send" });
    var ask = el("form", { class: "lcc-ask" }, [ el("label", { for: "lccInput", class: "visually-hidden", text: "Your question" }), input, sendBtn ]);
    ask.addEventListener("submit", function(e){ e.preventDefault(); send(input.value); });
    input.addEventListener("keydown", function(e){ if (e.key === "Enter" && !e.shiftKey && !e.isComposing){ e.preventDefault(); send(input.value); } });
    var details = el("button", { type: "button", class: "lcc-link", text: "Leave your details" });
    details.addEventListener("click", function(){ contactForm(true); });
    panel = el("div", { id: "lcChat", class: "lcc", role: "dialog", "aria-labelledby": "lccTitle", hidden: "" }, [
      el("div", { class: "lcc-head" }, [ el("div", {}, [ el("h2", { id: "lccTitle", text: "Ask Lambton Capital" }), el("p", { text: "AI assistant · general information only" }) ]), x ]),
      log,
      el("div", { class: "lcc-foot" }, [ ask, el("div", { class: "lcc-row" }, [ el("p", { class: "lcc-note", text: "AI can get things wrong." }), details ]) ])
    ]);
    panel.addEventListener("keydown", function(e){ if (e.key === "Escape") close(); });
    document.body.appendChild(launch); document.body.appendChild(panel);

    bubble("assistant", HELLO);
    if (!msgs.length) starters();
    msgs.forEach(function(m){ bubble(m.role, m.content); });
  }

  function starters(){
    var box = el("div", { class: "lcc-chips" });
    STARTERS.forEach(function(q){
      var b = el("button", { type: "button", text: q });
      b.addEventListener("click", function(){ if (q === "Can someone contact me?"){ box.remove(); contactForm(true); } else send(q); });
      box.appendChild(b);
    });
    log.appendChild(box);
  }

  function open(){
    panel.hidden = false; launch.hidden = true; launch.setAttribute("aria-expanded", "true");
    cfg.track("chat_open", { page_path: location.pathname });
    if (msgs.length) log.scrollTop = log.scrollHeight;
    input.focus();
  }
  function close(){ panel.hidden = true; launch.hidden = false; launch.setAttribute("aria-expanded", "false"); launch.focus(); }

  function send(text){
    text = (text || "").trim();
    if (!text || busy) return;
    var chips = log.querySelector(".lcc-chips"); if (chips) chips.remove();
    input.value = "";
    if (msgs.length >= MAX_TURNS * 2){
      show(bubble("assistant", "That's as far as I can go in one chat. Leave your details and Thomas will pick it up from here.")); contactForm(false); return;
    }
    bubble("user", text); busy = true; sendBtn.disabled = true;
    var wait = el("div", { class: "lcc-msg lcc-assistant lcc-wait", text: "Checking…" });
    log.appendChild(wait); log.scrollTop = log.scrollHeight;
    cfg.track("chat_message", { page_path: location.pathname, turn: msgs.length / 2 + 1 }); /* never the text */
    fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ messages: msgs.concat([{ role: "user", content: text }]) }) })
      .then(function(r){ return r.json().then(function(d){ if (!r.ok || !d.reply) throw new Error(d.error || "failed"); return d; }); })
      .then(function(d){
        msgs.push({ role: "user", content: text }, { role: "assistant", content: d.reply }); save();
        wait.remove(); var b = bubble("assistant", d.reply);
        if (d.contact && !sent) contactForm(false);
        show(b);
      })
      .catch(function(e){
        wait.remove();
        var note = e.message === "not_configured" ? "The assistant isn't connected yet." :
          e.message === "daily_limit" ? "I've answered all the questions I can today. Leave your details and we'll reply by email." :
          e.message === "busy" ? "That's a lot of questions in a short time. Try again in a few minutes, or leave your details." :
          "I couldn't get an answer just then. Try again, or leave your details and we'll reply by email.";
        show(bubble("assistant", note)); input.value = text;
      })
      .then(function(){ busy = false; sendBtn.disabled = false; });
  }

  function field(id, label, attrs, tag){
    var i = el(tag || "input", Object.assign({ id: id, "aria-describedby": id + "E" }, attrs));
    return { input: i, box: el("div", {}, [ el("label", { for: id, text: label }), i, el("p", { class: "lcc-err", id: id + "E" }) ]) };
  }
  function contactForm(focus){
    var old = document.getElementById("lccForm");
    if (old) old.remove();
    var chips = log.querySelector(".lcc-chips"); if (chips) chips.remove();
    var name = field("lccName", "Name", { autocomplete: "name", maxlength: "100" });
    var email = field("lccEmail", "Email", { type: "email", autocomplete: "email", maxlength: "150" });
    var phone = field("lccPhone", "Phone (optional)", { type: "tel", autocomplete: "tel", maxlength: "20" });
    var when = field("lccWhen", "When do you need it by? (optional)", {}, "select");
    ["Choose one", "Inside 3 weeks", "1 to 3 months", "Later or not sure"].forEach(function(t, i){ when.input.appendChild(el("option", { value: i ? t : "", text: t })); });
    var about = field("lccAbout", "What do you need finance for? (optional)", { rows: "3", maxlength: "1000", placeholder: "For example: buying a $1.8m warehouse, contract due 20 February" }, "textarea");
    var tick = el("input", { type: "checkbox", id: "lccOk", "aria-describedby": "lccOkE" });
    var hp = el("input", { class: "lcc-hp", tabindex: "-1", autocomplete: "off", "aria-hidden": "true", name: "botcheck" });
    var err = el("p", { class: "lcc-err", role: "alert" });
    var btn = el("button", { type: "submit", class: "btn btn-primary btn-block", text: "Send my details" });
    var note = el("p", { class: "lcc-note", text: (msgs.length ? "We'll include this chat so you don't have to repeat yourself. " : "") + "Don't include tax file numbers or bank details. " });
    note.appendChild(el("a", { href: "/privacy", text: "Privacy policy" }));
    var form = el("form", { id: "lccForm", class: "lcc-form", novalidate: "" }, [
      el("h3", { text: "Leave your details" }), name.box, email.box, phone.box, when.box, about.box,
      el("div", {}, [ el("div", { class: "lcc-tick" }, [ tick, el("label", { for: "lccOk", text: "I agree to be contacted about this enquiry" }) ]), el("p", { class: "lcc-err", id: "lccOkE" }) ]),
      hp, note, btn, err ]);
    form.addEventListener("submit", function(e){
      e.preventDefault(); if (btn.disabled) return;
      var bad = null;
      function check(i, ok, msg){ document.getElementById(i.id + "E").textContent = ok ? "" : msg; i.setAttribute("aria-invalid", ok ? "false" : "true"); if (!ok && !bad) bad = i; }
      var digits = phone.input.value.replace(/\D/g, "");
      check(name.input, name.input.value.trim(), "Enter your name.");
      check(email.input, /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.input.value.trim()), "Enter an email we can reply to.");
      var urgent = when.input.value === "Inside 3 weeks";
      if (urgent && !digits) check(phone.input, false, "Add a phone number so we can call you back in time.");
      else check(phone.input, !digits || (digits.length >= 6 && digits.length <= 15), "Check this number, or leave it blank.");
      check(tick, tick.checked, "Please tick this box to continue.");
      if (bad){ bad.focus(); return; }
      if (hp.value) return;
      btn.disabled = true; btn.textContent = "Sending…"; err.textContent = "";
      var q = new URLSearchParams(location.search);
      fetch(cfg.endpoint, { method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json" }, body: JSON.stringify({
        access_key: cfg.key,
        subject: (staging ? "[STAGING TEST] " : "") + "[CHAT] Website chat enquiry · " + name.input.value.trim() + (urgent ? " · URGENT" : ""),
        from_name: name.input.value.trim(), name: name.input.value.trim(), email: email.input.value.trim(),
        phone: phone.input.value.trim() || "Not given", needed_by: when.input.value || "Not given", finance_need: about.input.value.trim() || "Not given",
        consent: "Yes", page_path: location.pathname, utm_source: q.get("utm_source") || "", utm_campaign: q.get("utm_campaign") || "", gclid: q.get("gclid") || "",
        timestamp: new Date().toISOString(),
        chat: msgs.length ? msgs.map(function(m){ return (m.role === "user" ? "VISITOR: " : "ASSISTANT: ") + m.content; }).join("\n\n") : "No questions asked before the form"
      }) }).then(function(r){ return r.json().then(function(d){ if (!r.ok || d.success === false) throw new Error("send"); }); }).then(function(){
        sent = true; save(); form.remove();
        cfg.track("generate_lead", { form_name: "chat", page_path: location.pathname });
        show(bubble("assistant", urgent ? "Thanks, your details are with Thomas. We'll call you back the same business day if this reached us before 3pm Sydney time, or the next business morning if it came in later. Our lender panel is still being confirmed, so on that call we'll tell you plainly whether we can act in time." : "Thanks, your details are with Thomas. You'll get a written reply within two business days. Our lender panel is still being confirmed, and early enquiries are contacted first."));
        input.focus();
      }).catch(function(){ btn.disabled = false; btn.textContent = "Send my details"; err.textContent = "That didn't send. Please try again, or use the form on our contact page."; });
    });
    log.appendChild(form); cfg.track("chat_contact_form", { page_path: location.pathname });
    if (focus){ show(form); name.input.focus({ preventScroll: true }); }
  }

  build();
})();
