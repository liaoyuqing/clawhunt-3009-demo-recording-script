/* 会员空间 · 演示样片交互层：仅驱动静态 mock 数据的展示状态，不发任何网络请求 */
(function () {
  var $ = function (s) { return document.querySelector(s); };
  var $$ = function (s) { return Array.prototype.slice.call(document.querySelectorAll(s)); };

  var NAV = {
    "s-login": "会员空间", "s-login-ok": "会员空间", "s-hall": "资源大厅",
    "s-map": "资源地图", "s-event": "活动报名", "s-ticket": "电子票",
    "s-feed": "会员动态", "s-butler": "会员管家"
  };
  var TAB = {
    "s-hall": "tab-hall", "s-map": "tab-map", "s-event": "tab-event",
    "s-feed": "tab-feed", "s-butler": "tab-butler", "s-ticket": "tab-event"
  };

  function show(id) {
    $$(".screen").forEach(function (el) { el.classList.toggle("active", el.id === id); });
    var t = $(".nav-title");
    if (t) { t.textContent = NAV[id] || "会员空间"; }
    $$(".tab").forEach(function (el) { el.classList.remove("active"); });
    var tab = TAB[id];
    if (tab && $( "#" + tab)) { $("#" + tab).classList.add("active"); }
    var cur = $("#" + id);
    if (cur) { cur.scrollTop = 0; }
  }

  function setCaption(idx, text) {
    var i = $("#cap-idx"), t = $("#cap-text");
    if (i) { i.textContent = idx + " / 6"; }
    if (t) { t.textContent = text; }
  }

  var toastTimer = null;
  function toast(msg) {
    var el = $("#toast");
    if (!el) { return; }
    el.textContent = msg;
    el.classList.add("show");
    if (toastTimer) { clearTimeout(toastTimer); }
    toastTimer = setTimeout(function () { el.classList.remove("show"); }, 2200);
  }

  function openSheet(id) {
    var m = $("#mask");
    $$(".sheet").forEach(function (el) { el.classList.toggle("show", el.id === id); });
    if (m) { m.classList.add("show"); }
  }
  function closeSheet() {
    var m = $("#mask");
    if (m) { m.classList.remove("show"); }
    $$(".sheet").forEach(function (el) { el.classList.remove("show"); });
  }

  /* 镜头 1：登录与认证 */
  function bindLogin() {
    var code = $("#btn-code"), login = $("#btn-login"), enter = $("#btn-enter");
    if (code) {
      code.addEventListener("click", function () {
        code.disabled = true;
        code.textContent = "58s 后重发";
        setTimeout(function () {
          ["8", "4", "2", "1"].forEach(function (d, i) {
            var b = $("#cb-" + i);
            if (b) { b.textContent = d; b.classList.add("filled"); }
          });
        }, 900);
      });
    }
    if (login) {
      login.addEventListener("click", function () {
        login.textContent = "认证中…";
        login.disabled = true;
        setTimeout(function () { show("s-login-ok"); }, 1100);
      });
    }
    if (enter) { enter.addEventListener("click", function () { show("s-hall"); }); }
  }

  /* 镜头 2：资源大厅与发布供需 */
  function bindHall() {
    var chips = ["chip-all", "chip-room", "chip-dev", "chip-svc", "chip-ch", "chip-cnt"];
    var cat = { "chip-all": "", "chip-room": "room", "chip-dev": "dev", "chip-svc": "svc", "chip-ch": "ch", "chip-cnt": "cnt" };
    chips.forEach(function (id) {
      var el = $("#" + id);
      if (!el) { return; }
      el.addEventListener("click", function () {
        chips.forEach(function (o) { if ($("#" + o)) { $("#" + o).classList.remove("active"); } });
        el.classList.add("active");
        var want = cat[id];
        $$(".res-card").forEach(function (card) {
          card.style.display = (!want || card.getAttribute("data-cat") === want) ? "" : "none";
        });
      });
    });
    $$(".res-card").forEach(function (card) {
      card.addEventListener("click", function () { openSheet("sheet-res"); });
    });
    var fab = $("#fab-publish"), submit = $("#btn-submit-pub");
    if (fab) { fab.addEventListener("click", function () { openSheet("sheet-publish"); }); }
    if (submit) {
      submit.addEventListener("click", function () {
        closeSheet();
        toast("发布成功 · 已匹配 3 条资源");
        var r = $("#pub-result");
        if (r) { r.classList.add("show"); }
        var s = $("#s-hall");
        if (s) { s.scrollTop = s.scrollHeight; }
      });
    }
  }

  /* 镜头 3：资源地图 */
  var PINS = {
    "pin-1": ["青禾文创 · 多功能路演厅", "直线距离 180 米 · 滨江园区 A 座 2F", "可预约时段：12-19 09:00、12-20 14:00"],
    "pin-2": ["屿川精工 · 打样车间", "直线距离 320 米 · 步行 5 分钟 · 滨江园区 B 座 1F", "可预约时段：12-16 14:00、12-17 10:30、12-18 15:00"],
    "pin-3": ["星野会展 · 导播设备库", "直线距离 460 米 · 滨江园区 A 座 1F", "可预约时段：12-19 全天、12-21 全天"],
    "pin-4": ["木白空间 · 视觉工作室", "直线距离 1.1 公里 · 城西园区 C 座 5F", "可预约时段：12-17 15:00、12-22 10:00"],
    "pin-5": ["拾锦供应链 · 渠道中心", "直线距离 1.6 公里 · 城西园区 C 座 3F", "可预约时段：12-18 09:30、12-23 14:00"]
  };
  function bindMap() {
    Object.keys(PINS).forEach(function (id) {
      var el = $("#" + id);
      if (!el) { return; }
      el.addEventListener("click", function () {
        $$(".pin").forEach(function (p) { p.classList.remove("active"); });
        el.classList.add("active");
        var d = PINS[id], card = $("#map-card");
        if (card) {
          card.querySelector(".res-title").textContent = d[0];
          card.querySelector(".res-meta").textContent = d[1];
          card.querySelector(".res-desc").textContent = d[2];
          card.classList.add("show");
          var s = $("#s-map");
          if (s) { s.scrollTop = s.scrollHeight; }
        }
      });
    });
    var book = $("#btn-book");
    if (book) {
      book.addEventListener("click", function () {
        book.textContent = "已预约 12-16 14:00";
        book.disabled = true;
        toast("预约成功 · 已通知屿川精工");
      });
    }
  }

  /* 镜头 4：活动报名与电子票 */
  function bindEvent() {
    ["evt-1", "evt-2"].forEach(function (id) {
      var el = $("#" + id);
      if (el) { el.addEventListener("click", function () { openSheet("sheet-evt"); }); }
    });
    var signup = $("#btn-signup"), checkin = $("#btn-checkin");
    if (signup) {
      signup.addEventListener("click", function () {
        closeSheet();
        show("s-ticket");
        toast("报名成功 · 电子票已生成");
      });
    }
    if (checkin) {
      checkin.addEventListener("click", function () {
        var st = $("#tk-state");
        if (st) { st.textContent = "已核销 · 14:06"; st.style.color = "#2ba471"; }
        checkin.textContent = "已核销";
        checkin.disabled = true;
        toast("核销成功 · 欢迎入场");
      });
    }
  }

  /* 镜头 5：会员动态 */
  function bindFeed() {
    var like = $("#like-1");
    if (like) {
      like.addEventListener("click", function () {
        var liked = like.classList.toggle("liked");
        like.textContent = liked ? "赞 25" : "赞 24";
      });
    }
  }

  /* 镜头 6：管家对话 */
  var CHAT = [
    {
      input: "顺便看下我下周的活动",
      reply: "下周 2 场：12-18 会员开放日（已报名，席位 A-12）；12-20 设计驱动增长沙龙（可报名，剩余 5 席）。"
    },
    {
      input: "帮我约屿川精工周三下午对接",
      reply: "已向屿川精工发出对接邀请：周三 14:00，滨江园区 B 座 1F。对方确认后会推送提醒。"
    }
  ];
  var chatStep = 0;
  function bindButler() {
    var send = $("#btn-send");
    if (!send) { return; }
    send.addEventListener("click", function () {
      var s = $("#s-butler"), typing = $("#typing");
      var chat = $("#chat");
      if (chat && typing) { chat.appendChild(typing); }
      if (chatStep === 0) {
        var u1 = $("#u1"); if (u1) { u1.classList.remove("hidden"); }
        if (typing) { typing.classList.remove("hidden"); }
        if (chat) { chat.scrollTop = chat.scrollHeight; }
        setTimeout(function () {
          if (typing) { typing.classList.add("hidden"); }
          var b = $("#bot-1"); if (b) { b.classList.remove("hidden"); }
          var inp = $("#chat-input"); if (inp) { inp.textContent = CHAT[0].input; }
          if (chat) { chat.scrollTop = chat.scrollHeight; }
        }, 1500);
        chatStep = 1;
        return;
      }
      var node = chatStep === 1 ? "#u2" : "#u3";
      var bot = chatStep === 1 ? "#bot-2" : "#bot-3";
      var u = $(node); if (u) { u.classList.remove("hidden"); }
      if (typing) { typing.classList.remove("hidden"); }
      var nextText = chatStep === 1 ? CHAT[1].input : "继续和管家说…";
      if (chat) { chat.scrollTop = chat.scrollHeight; }
      setTimeout(function () {
        if (typing) { typing.classList.add("hidden"); }
        var b = $(bot); if (b) { b.classList.remove("hidden"); }
        var inp = $("#chat-input");
        if (inp) { inp.textContent = nextText; }
        if (chat) { chat.scrollTop = chat.scrollHeight; }
      }, 1400);
      chatStep = Math.min(chatStep + 1, 3);
    });
  }

  function boot() {
    $$(".tab").forEach(function (el) {
      el.addEventListener("click", function () { show(el.getAttribute("data-screen")); });
    });
    $$(".sheet-close").forEach(function (el) {
      el.addEventListener("click", closeSheet);
    });
    var mask = $("#mask");
    if (mask) { mask.addEventListener("click", function (e) { if (e.target === mask) { closeSheet(); } }); }
    bindLogin(); bindHall(); bindMap(); bindEvent(); bindFeed(); bindButler();
    var q = new URLSearchParams(location.search).get("screen");
    if (q) { show(q); }
  }

  window.APP = { show: show, setCaption: setCaption, toast: toast, openSheet: openSheet, closeSheet: closeSheet };
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
