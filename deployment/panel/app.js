const $ = (id) => document.getElementById(id),
  esc = (x) =>
    String(x ?? "").replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    ),
  pretty = (x) => x.toLocaleString("en-US"),
  mb = (x) => (x / 1048576).toFixed(2) + " MB";
const paths = [
  "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  "M4 5a15 15 0 0 1 15 15M4 11a9 9 0 0 1 9 9M6 19a1 1 0 1 1-2 0 1 1 0 1 1 2 0",
  "M4 3h16v18H4z M8 7h8M8 12h8M8 17h5",
  "M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0V18a8 3 0 0 0 16 0V6 M4 12a8 3 0 0 0 16 0",
  "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l4 2",
  "M20 9a8 8 0 1 0 0 7M20 4v6h-6",
  "M6 4l13 8-13 8z",
  "M4 12l5 5L20 6",
  "M12 4v16M4 12h16",
];
const icon = (i) =>
  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="' +
  paths[i] +
  '"/></svg>';
let D,
  F,
  tab = 0,
  pg = 0,
  slice = [],
  timer,
  watch = false;
const names = [
    "运行概览",
    "信息源",
    "资讯库",
    "存储管理",
    "采集调度",
    "每日简报",
  ],
  colors = ["#2865e9", "#39b5a1", "#94a4cf", "#edaf52", "#765dd5", "#8894a2"];
function notice(s) {
  clearTimeout(timer);
  $("toast").textContent = s;
  $("toast").hidden = false;
  timer = setTimeout(() => ($("toast").hidden = true), 4200);
}
async function api(cmd, arg = {}) {
  let res = await fetch("/api", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Panel": document.querySelector("meta[name=panel-token]").content,
    },
    body: JSON.stringify({ cmd, ...arg }),
  });
  if (cmd == "xlsx" && res.ok) return res.blob();
  let d = await res.json();
  if (d.error) throw Error(d.error);
  return d;
}
window.onunhandledrejection = (e) => {
  notice(e.reason.message);
  if (!D) $("page").textContent = e.reason.message;
};
async function act(cmd, arg = {}, reload = true) {
  let r = await api(cmd, arg);
  notice(r.msg);
  if (reload) await load();
}
async function load() {
  D = await api("state");
  F = Object.fromEntries(D.feeds.map((x) => [x.id, x]));
  go(tab);
  if (D.job[1] && !watch) poll();
}
async function poll() {
  watch = true;
  let p = await api("progress");
  $("busy").innerHTML = p.job[1]
    ? '<div class="strip">正在采集 · ' +
      esc(p.log.trim().split("\n").pop()) +
      "</div>"
    : "";
  if (p.job[1]) setTimeout(poll, 3000);
  else {
    watch = false;
    if (tab !== 5) await load();
  }
}
async function collect() {
  await act("run", {}, false);
  setTimeout(poll, 650);
}
const btn = (label, js, cls = "") =>
    '<button class="' + cls + '" onclick="' + js + '">' + label + "</button>",
  link = (label, js) => btn(label, js, "link"),
  openFile = (id) => act("open", { id }, false);
const badge = (s, c = "") =>
    '<span class="badge ' + c + '">' + esc(s) + "</span>",
  opts = (xs) => xs.map((x) => "<option>" + esc(x) + "</option>").join(""),
  table = (heads, rows) =>
    '<div class="scroll"><table><thead><tr>' +
    heads.map((h) => "<th>" + h + "</th>").join("") +
    "</tr></thead><tbody>" +
    rows.join("") +
    "</tbody></table></div>" +
    (!rows.length ? '<div class="empty">暂无符合条件的记录</div>' : "");
const card = (name, n, h, i) =>
  '<div class="box"><div class="bar"><span class="mut">' +
  name +
  '</span><span class="tile">' +
  icon(i) +
  '</span></div><div class="num">' +
  n +
  "</div><small>" +
  h +
  "</small></div>";
function go(i) {
  tab = i;
  pg = 0;
  $("nav").innerHTML =
    '<div class="logo"><svg viewBox="0 0 36 36" fill="none" stroke="#77aeff" stroke-width="2"><circle cx="18" cy="18" r="15"/><circle cx="18" cy="18" r="9" stroke-opacity=".6"/><path d="M18 18L30 6" stroke="white"/><circle cx="18" cy="18" r="3" fill="white" stroke="none"/><circle cx="9" cy="24" r="2.5" fill="#5bdac4" stroke="none"/></svg>TrendRadar</div><div class="cap">本地工作区</div>' +
    names
      .map((s, j) =>
        btn(icon(j === 5 ? 2 : j) + s, "go(" + j + ")", i == j ? "on" : ""),
      )
      .join("") +
    '<div class="end"><i class="dot"></i>本地数据库已连接<br><br>TrendRadar　6.12.0<br><button style="padding:9px 0;font-size:12px" onclick="stopPanel()">停止管理台</button></div>';
  $("head").innerHTML =
    "<div><h1>" +
    names[i] +
    "</h1><p>" +
    [
      "上次采集完成于 " + (D.runs[0]?.time || "—"),
      "管理 RSS 订阅和专用网页采集栏目",
      "检索标题与摘要，按原文链接去重",
      "本地 SQLite 数据库与 HTML 报告",
      "按 Mac 本地时间运行 · 登录后生效",
      (D.brief.enabled ? "每日 " + D.brief.time + " 开始生成" : "已暂停") +
        " · " +
        D.brief.recipients.length +
        " 个收件地址",
    ][i] +
    '</p></div><div class="row">' +
    btn(icon(5) + "刷新", "load()") +
    (i == 5
      ? btn("保存全部设置", "saveBrief(this)", "primary")
      : i == 1
        ? btn(icon(8) + "添加订阅", "edit(-1)", "primary")
        : i == 3
          ? btn("新建备份", "act(\'backup\')", "primary")
          : btn(icon(6) + "立即采集", "collect()", "primary")) +
    "</div>";
  [home, sources, news, storage, jobs, dailyBrief][i]();
  window.scrollTo(0, 0);
}
function history(n) {
  return table(
    ["采集完成时间", "结果", "成功 / 总栏目", "抓取条数", "异常记录"],
    D.runs
      .slice(0, n)
      .map(
        (r) =>
          "<tr><td>" +
          r.time +
          "</td><td>" +
          (r.errors.length ? badge("有异常", "bad") : badge("成功", "good")) +
          "</td><td>" +
          r.ok +
          " / " +
          (r.ok + r.errors.length) +
          "</td><td>" +
          r.n +
          '</td><td style="white-space:normal">' +
          esc(r.errors.join("；") || "—") +
          "</td></tr>",
      ),
  );
}
function home() {
  let r = D.runs[0],
    a = D.runs.slice(0, 8).reverse(),
    max = Math.max(...a.map((x) => x.n), 1),
    total = D.feeds.length,
    active = D.feeds.filter((f) => f.active).length,
    groups = [...new Set(D.feeds.map((f) => f.group))],
    acc = 0,
    legend = [],
    pie = [];
  groups.forEach((g, i) => {
    let n = D.feeds.filter((f) => f.group == g).length,
      c = colors[i % 6];
    pie.push(c + " " + acc + "% " + (acc += (100 * n) / total) + "%");
    legend.push(
      '<div class="bar"><span><i class="dot" style="background:' +
        c +
        '"></i>' +
        esc(g) +
        "</span><b>" +
        n +
        "</b></div>",
    );
  });
  $("page").innerHTML =
    '<div class="grid four">' +
    card(
      "启用信息源",
      active + " <span>/ " + total + "</span>",
      "已停用 " + (total - active) + " 个栏目",
      1,
    ) +
    card(
      "上次抓取",
      pretty(r?.n || 0),
      "成功 " + (r?.ok || 0) + " · 失败 " + (r?.errors.length || 0),
      7,
    ) +
    card(
      "库内资讯",
      pretty(D.items.length),
      "已收藏 " + D.stars.length + " 条",
      2,
    ) +
    card(
      "输出占用",
      mb(D.sizes[2]).replace(" MB", " <span>MB</span>"),
      D.retention ? "保留 " + D.retention + " 天" : "永久保留",
      3,
    ) +
    '</div><div class="grid two"><div class="box"><div class="bar"><h2>采集量趋势</h2><small>最近 ' +
    a.length +
    ' 次 · 条</small></div><div class="chart">' +
    a
      .map(
        (x) =>
          '<div class="col" title="' +
          x.time +
          '">' +
          x.n +
          '<b style="height:' +
          Math.max(2, (x.n / max) * 141) +
          'px"></b><small>' +
          x.time.slice(11, 16) +
          "</small></div>",
      )
      .join("") +
    '</div></div><div class="box"><div class="bar"><h2>信息源分布</h2>' +
    link("管理来源 →", "go(1)") +
    '</div><div class="legend"><div class="ring" style="background:conic-gradient(' +
    pie.join(",") +
    ')"><div class="hole"><b style="font-size:29px">' +
    total +
    "</b><small>全部栏目</small></div></div><div>" +
    legend.join("") +
    '</div></div></div></div><section class="box"><div class="bar"><div class="row">' +
    icon(4) +
    "<b>" +
    (D.job[0] ? "每日 " + D.times.join("  ·  ") : "调度未加载") +
    "</b>" +
    link("调整时间", "go(4)") +
    "</div>" +
    btn("打开最新报告", "openFile('report')") +
    '</div></section><section class="box"><div class="bar"><h2>最近采集</h2>' +
    link("全部记录 →", "go(4)") +
    '</div><div class="sp">' +
    history(5) +
    "</div></section>";
}
const groups = () => [...new Set(D.feeds.map((f) => f.group).concat("其他"))];
async function stopPanel() {
  if (confirm("停止本地管理台？不影响定时采集和 MCP。")) {
    await api("stop");
    document.body.innerHTML =
      "<main><h2>管理台已停止</h2><p>可关闭本页。双击管理台启动文件即可重新打开。</p></main>";
  }
}
function sources() {
  $("page").innerHTML =
    '<div class="box"><div class="row"><input type="search" id="q" placeholder="搜索来源名称或网址" oninput="list()"><select id="group" onchange="list()"><option value="">全部分类</option>' +
    opts(groups()) +
    '</select><select id="status" onchange="list()"><option value="">全部状态</option><option value="success">正常</option><option value="failed">异常</option><option value="off">已停用</option></select><small class="push" id="count"></small></div><div class="sp" id="list"></div><p>库内数按链接去重并归给首次匹配的来源。连接测试只读取样本，不入库。</p></div>';
  list();
}
function list() {
  let rows = [];
  D.feeds.forEach((f, i) => {
    let s = f.active ? f.last[0] : "off";
    if (
      !(f.name + f.url).toLowerCase().includes($("q").value.toLowerCase()) ||
      ($("group").value && $("group").value != f.group) ||
      ($("status").value && $("status").value != s)
    )
      return;
    rows.push(
      "<tr><td><b>" +
        esc(f.name) +
        "</b><br><small>" +
        esc(f.group) +
        " · " +
        (f.custom ? "网页" : "RSS") +
        "</small></td><td>" +
        {
          success: badge("正常", "good"),
          unknown: badge("待采集", "plain"),
          off: badge("已停用", "plain"),
          failed: badge("异常", "bad"),
        }[s] +
        "</td><td>" +
        esc(f.last[1]?.slice(5, 16) || "—") +
        "</td><td>" +
        link(f.count + " 条", "newsFrom(" + i + ")") +
        "</td><td>" +
        link("测试", "testFeed(" + i + ",this)") +
        link("编辑", "edit(" + i + ")") +
        link(f.active ? "停用" : "启用", "updateFeed(" + i + ")") +
        btn("删除", "del(" + i + ")", "link warn") +
        "</td></tr>",
    );
  });
  $("count").textContent = rows.length + " 个栏目";
  $("list").innerHTML = table(
    ["信息源", "状态", "最近采集", "库内数", "操作"],
    rows,
  );
}
async function testFeed(i, b) {
  b.disabled = true;
  b.textContent = "测试中";
  try {
    await act("test", { id: D.feeds[i].id }, false);
  } finally {
    b.disabled = false;
    b.textContent = "测试";
  }
}
function updateFeed(i) {
  act("toggle", { id: D.feeds[i].id });
}
function del(i) {
  let f = D.feeds[i];
  if (
    confirm(
      "删除来源「" +
        f.name +
        "」？历史记录保留。" +
        (f.custom
          ? "专用网页适配器无法通过 RSS 表单重新添加，建议优先停用。"
          : ""),
    )
  )
    act("delete", { id: f.id });
}
function edit(i) {
  let f = D.feeds[i] || { id: "", group: "其他" };
  $("modal").innerHTML =
    '<form id="form"><h2>' +
    (i < 0 ? "添加 RSS 订阅" : "编辑信息源") +
    '</h2><label>名称<input required maxlength="65" id="fn" value="' +
    esc(f.name) +
    '"></label><label>分类<select id="fg">' +
    opts(groups()) +
    '</select></label><label>来源网址<input type="url" required id="fu" placeholder="https://…" value="' +
    esc(f.url) +
    '" ' +
    (f.custom ? "readonly" : "") +
    "></label><p>" +
    (f.custom
      ? "专用采集页面的地址由适配器固定。"
      : "保存新地址时会测试公开 HTTPS 订阅，下一次采集入库。") +
    '</p><div class="row sp"><small id="err" class="warn"></small><button class="push" type="button" onclick="$(\'modal\').close()">取消</button><button class="primary" id="submit">保存</button></div></form>';
  $("fg").value = f.group;
  $("modal").showModal();
  $("form").onsubmit = async (e) => {
    e.preventDefault();
    $("submit").disabled = true;
    try {
      await act("feed", {
        id: f.id,
        name: $("fn").value,
        url: $("fu").value,
        group: $("fg").value,
      });
      $("modal").close();
    } catch (e) {
      $("err").textContent = e.message;
    } finally {
      $("submit").disabled = false;
    }
  };
}
function newsFrom(i) {
  go(2);
  $("source").value = D.feeds[i].id;
  filter();
}
function news() {
  $("page").innerHTML =
    '<div class="box"><div class="row"><input type="search" id="q" placeholder="搜索标题、摘要或行业关键词" oninput="filter()"><select id="source" onchange="filter()"><option value="">全部来源</option>' +
    D.feeds
      .map(
        (f) => '<option value="' + esc(f.id) + '">' + esc(f.name) + "</option>",
      )
      .join("") +
    '</select><select id="group" onchange="filter()"><option value="">全部分类</option>' +
    opts(groups()) +
    '</select><label style="margin:0"><input style="display:inline;width:auto" type="checkbox" id="fav" onchange="filter()"> 只看收藏</label></div><div class="row tools"><small>发布日期</small><input type="date" id="from" onchange="filter()"> 至 <input type="date" id="to" onchange="filter()"><span class="push"></span>' +
    link("导出 Excel", "downloadList('xlsx')") +
    link("Markdown", "downloadList('md')") +
    '</div><div class="bar" id="pages"></div><div class="sp" id="articles"></div></div>';
  filter();
}
function filter(p = 0) {
  pg = p;
  let q = $("q").value.toLowerCase(),
    src = $("source").value,
    g = $("group").value,
    l = $("from").value,
    h = $("to").value;
  slice = D.items
    .filter(
      ([k, t, u, d, s]) =>
        (!src || src == k) &&
        (!g || F[k]?.group == g) &&
        (!$("fav").checked || D.stars.includes(u)) &&
        (!l || d >= l) &&
        (!h || (d && d <= h)) &&
        (t + " " + s).toLowerCase().includes(q),
    )
    .sort((a, b) => b[3].localeCompare(a[3]));
  if (pg && slice.length <= pg * 20) return filter(pg - 1);
  $("pages").innerHTML =
    "<small>共 " +
    slice.length +
    " 条 · 第 " +
    (pg + 1) +
    " / " +
    Math.max(1, Math.ceil(slice.length / 20)) +
    " 页</small><div>" +
    (pg ? link("← 上一页", "filter(pg-1)") : "") +
    ((pg + 1) * 20 < slice.length ? link("下一页 →", "filter(pg+1)") : "") +
    "</div>";
  $("articles").innerHTML =
    slice
      .slice(pg * 20, pg * 20 + 20)
      .map(
        ([k, t, u, d, s, n], j) =>
          '<div class="article"><div>' +
          badge(F[k]?.name || n) +
          "　<small>" +
          esc(d || "日期未知") +
          '</small><a target="_blank" rel="noopener noreferrer" href="' +
          (/^https?:\/\//i.test(u) ? esc(u) : "#") +
          '">' +
          esc(t) +
          " ↗</a><p>" +
          esc(s || "仅收录标题与原文链接") +
          "</p></div>" +
          btn(
            D.stars.includes(u) ? "★ 已收藏" : "☆ 收藏",
            "star(" + (pg * 20 + j) + ")",
            "link push",
          ) +
          "</div>",
      )
      .join("") || '<div class="empty">没有匹配的资讯</div>';
}
async function star(i) {
  let u = slice[i][2];
  await api("star", { url: u });
  D.stars = D.stars.includes(u)
    ? D.stars.filter((x) => x != u)
    : D.stars.concat(u);
  filter(pg);
}
async function downloadList(ext) {
  if (!slice.length) return notice("没有可导出的资讯");
  let rows = slice.map(([k, t, u, d, s, n]) => [d, F[k]?.name || n, t, s, u]);
  let b =
    ext == "xlsx"
      ? await api("xlsx", { rows })
      : new Blob(
          [
            rows
              .map(
                ([d, n, t, s, u]) =>
                  "## " +
                  t.replace(/[<>]/g, "") +
                  "\n\n" +
                  d +
                  " · " +
                  n +
                  "\n\n" +
                  s.replace(/[<>]/g, "") +
                  "\n\n" +
                  u +
                  "\n",
              )
              .join("\n"),
          ],
          { type: "text/markdown" },
        );
  let a = document.createElement("a");
  a.href = URL.createObjectURL(b);
  a.download = "TrendRadar." + ext;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
function storage() {
  let [d, h, t, b] = D.sizes;
  $("page").innerHTML =
    '<div class="grid two"><div class="box"><div class="bar"><h2>输出文件</h2><b>' +
    mb(t) +
    "</b></div>" +
    [d, h, t - d - h]
      .map(
        (n, i) =>
          '<div class="bar sp">' +
          ["数据库", "历史报告", "其他输出"][i] +
          "<small>" +
          mb(n) +
          '</small></div><div class="track"><div style="width:' +
          (100 * n) / (t || 1) +
          '%"></div></div>',
      )
      .join("") +
    link("打开数据库目录", "openFile('db')") +
    '</div><div class="box"><h2>自动保留期限</h2><p>数据库和历史报告共用，下一次采集时执行。0 表示永久保留。</p><div class="row sp"><input id="days" type="number" style="width:110px" value="' +
    D.retention +
    '" min="0" max="3650"> 天 ' +
    btn("保存", "retain()") +
    '</div><h2 class="sp">按采集日清理数据库</h2><div class="row sp"><input id="before" type="date">' +
    btn("清理此前数据", "clean()", "warn") +
    '</div></div></div><section class="box"><div class="bar"><h2>本机备份 · ' +
    mb(b) +
    "</h2>" +
    link("打开备份目录", "openFile('backup')") +
    "</div><p>备份日库、收藏、来源分组和配置。恢复只覆盖同日期日库，先自动备份当前数据。备份随软件一起卸载。</p>" +
    D.backups
      .map(
        (k, i) =>
          '<div class="bar sp">' +
          esc(k) +
          link("恢复日库", "recover(" + i + ")") +
          "</div>",
      )
      .join("") +
    '</section><div class="box"><h2>每日存储</h2><div class="sp">' +
    table(
      ["采集日", "记录数（含跨源重复）", "数据库体积"],
      D.days.map(
        (a) =>
          "<tr><td>" +
          a[0] +
          "</td><td>" +
          a[1] +
          "</td><td>" +
          mb(a[2]) +
          "</td></tr>",
      ),
    ) +
    "</div></div>";
}
function recover(i) {
  if (confirm("将覆盖同日期日库，保留其他日期与现有设置。确认恢复？"))
    act("restore", { id: D.backups[i] });
}
function retain() {
  let n = $("days").value;
  if (!/^\d+$/.test(n)) return notice("请填写整数天数");
  if (
    confirm(
      "将保留期改为 " + n + " 天？缩短保留期会在下次采集时删除过期数据和报告。",
    )
  )
    act("retention", { days: +n });
}
function clean() {
  let before = $("before").value,
    n = D.days.filter((d) => d[0] < before).length;
  if (!n) return notice("请选择有更早数据的日期");
  if (confirm("先备份，再清理 " + before + " 之前的 " + n + " 个日库？"))
    act("clean", { before });
}
function addTime(t = "12:00") {
  $("times").insertAdjacentHTML(
    "beforeend",
    '<div class="row"><input type="time" value="' +
      t +
      '">' +
      link("移除", "this.parentElement.remove()") +
      "</div>",
  );
}
let previewVersion = 0,
  previewTimer,
  briefTab = "reading",
  previewPart = "news";
function openBriefTab(t) {
  briefTab = t;
  document.querySelectorAll(".pane").forEach((n) => (n.hidden = n.id !== t));
  document
    .querySelectorAll(".editTabs button")
    .forEach((n) => n.classList.toggle("primary", n.dataset.tab === t));
  showPart(t === "outlook" ? "trend" : "news");
}
function showPart(t) {
  previewPart = t;
  const el = $("sampleNews").querySelector(".trendItem"),
    box = $("phone");
  box.scrollTop =
    t === "trend" && el
      ? box.scrollTop +
        el.getBoundingClientRect().top -
        box.getBoundingClientRect().top -
        75
      : 0;
}
function promptExample() {
  const q = $("br-question");
  const examples = {
    产业链:
      "站在国内核心零部件供应商的角度，分析谁可能先拿到订单、谁承担改造成本。区分试点需求和可持续复购，结合具体政策和量产事实，说明订单传导需要满足什么条件。",
    政策落地:
      "从国内制造企业负责人角度分析。说明文件实际约束谁、企业需要调整什么、还缺哪些配套细则。不要把政策目标写成既成事实。",
    技术路线:
      "从工程负责人角度判断。说明现有方案的主要瓶颈、新方案解决的环节，以及从实验验证到规模化还要跨过的门槛。",
    市场供需:
      "从产业研究员角度，分析新增需求是否可持续，区分签约和实际交付，说明怎样从库存和订单验证。",
  };
  if (q.value.trim() && !confirm("用当前视角的示例替换输入框中的内容？"))
    return;
  q.value = examples[$("br-lens").value];
  refreshExample();
}
function addWord(k = "", n = 4, focus = true) {
  const row = document.createElement("div");
  row.className = "keyword";
  row.innerHTML =
    '<input aria-label="关键词" maxlength="48" placeholder="如 国产替代" value="' +
    esc(k) +
    '"><input aria-label="推荐强度" type="range" min="1" max="5" value="' +
    n +
    '"><b>' +
    n +
    "</b>" +
    link("移除", "this.parentNode.remove();refreshExample()");
  $("weights").append(row);
  if (focus) row.firstChild.focus();
}
function draft() {
  let v = {};
  for (let e of document.querySelectorAll(".brief [id^=br-]"))
    v[e.id.slice(3)] = e.type === "checkbox" ? e.checked : e.value;
  v.topics = [...document.querySelectorAll(".topics input:checked")].map(
    (x) => x.value,
  );
  v.weights = Object.fromEntries(
    [...$("weights").children]
      .map((row) => [row.children[0].value.trim(), +row.children[1].value])
      .filter(([k]) => k),
  );
  v.events = Object.fromEntries(
    [...document.querySelectorAll("[data-event]")].map((e) => [
      e.dataset.event,
      +e.value,
    ]),
  );
  return v;
}
function refreshExample(e) {
  if (e?.target.type === "range")
    e.target.nextElementSibling.textContent = e.target.value;
  if (e?.target.id === "br-count" && +$("br-count").value >= 1) {
    $("br-minimum").max = $("br-count").value;
    const m = $("br-minimum");
    m.dataset.preferred ??= m.value;
    m.value = Math.min(+m.dataset.preferred, +$("br-count").value);
  }
  if (e?.target.id === "br-minimum")
    e.target.dataset.preferred = e.target.value;
  const v = draft(),
    id = ++previewVersion;
  $("trendFields").disabled = !v.trend;
  $("pvTrend").disabled = !v.trend;
  $("countHint").textContent =
    "可输入 1–30 条。合格内容不足 " + v.minimum + " 条时暂停投递并提醒。";
  $("sampleCount").textContent = "目标 " + v.count + " 条 · " + v.depth;
  clearTimeout(previewTimer);
  previewTimer = setTimeout(async () => {
    try {
      delete v.time;
      const r = await api("sample", { settings: v });
      if (id !== previewVersion || !$("phone")) return;
      $("sampleNews").innerHTML = r.body;
      $("promptView").textContent = r.prompt || "";
      if (previewPart === "trend") showPart("trend");
      $("sampleNote").textContent =
        "本地历史样例 · 展示 " + (r.n || 0) + " 条 · 不调用 AI";
    } catch (err) {
      if (id === previewVersion && $("sampleNote"))
        $("sampleNote").textContent = err.message;
    }
  }, 180);
}
function dailyBrief() {
  const v = D.brief;
  const field = (label, key, choices) =>
    "<label>" +
    label +
    '<select id="br-' +
    key +
    '">' +
    opts(choices) +
    "</select></label>";
  const tick = (key, label) =>
    '<label class="btick"><input type="checkbox" id="br-' +
    key +
    '" ' +
    (v[key] ? "checked" : "") +
    ">" +
    label +
    "</label>";
  const area = (key, label, hint) =>
    "<label>" +
    label +
    '<textarea maxlength="800" rows="' +
    (key == "focus" ? 5 : 2) +
    '" placeholder="' +
    esc(hint) +
    '" id="br-' +
    key +
    '">' +
    esc(v[key]) +
    "</textarea></label>";
  $("page").innerHTML = `
 <section class="box" style="margin-bottom:16px"><div class="bar" style="flex-wrap:wrap;gap:12px"><div><b>今日简报 · ${esc(D.todayIssue.day)}</b><p>${todayStatus()}</p></div><div class="row">${recipientChoice(D.todayIssue, "today")}<button class="primary" id="retryToday" onclick="resendIssue('today',this)" ${!D.brief.configured || !D.todayIssue.targets.length || D.todayIssue.pending || sendingIssue ? "disabled" : ""}>重新发送今日简报</button></div></div><div role="status" id="todayProgress"></div></section>
 <div class="brief"><div>
 <div class="editTabs">${[
   ["reading", "阅读设置"],
   ["outlook", "趋势判断"],
   ["personal", "推荐偏好"],
   ["delivery", "时间与投递"],
 ]
   .map(
     ([t, label]) =>
       '<button data-tab="' +
       t +
       '" onclick="openBriefTab(this.dataset.tab)">' +
       label +
       "</button>",
   )
   .join("")}</div>
 <section class="box pane" id="reading"><h2>阅读设置</h2>
 <div class="brpairs"><label>目标条数<input type="number" inputmode="numeric" id="br-count" min="1" max="30" required value="${v.count}"></label>
 <label>最低发送条数<input type="number" id="br-minimum" min="1" max="${v.count}" value="${v.minimum}" required></label></div>
 <p id="countHint"></p>
 ${field("内容详略", "depth", ["速读", "标准", "深度"])}
 <div class="brpairs">${tick("tiers", "同类新闻放在一起")}${tick("reasons", "推荐依据")}${tick("impact", "产业影响")}${tick("quote", "原文摘录")}${tick("image", "现场配图")}</div>
 <p>同一事件只保留一个位置，另附相关报道。按行业集中阅读，组内重要新闻优先。关闭分组后按综合排名展示，仍会去重。</p></section>
 <section class="box pane" id="outlook" hidden><div class="bar"><h2>趋势判断</h2>${tick("trend", "精选分析")}</div>
 <p>重点洞察跟在重要新闻后，每期最多 5 条，须有其他来源补充。行业研判放在分组末尾，每期最多 3 组，须关联同组至少两件事。没有新结论就略过。</p>
 <fieldset id="trendFields" style="border:0;padding:0;margin:0;min-width:0">
 <div class="brpairs">${field("观察周期", "horizon", ["未来一季度", "未来一年", "未来三年"])}${field("分析视角", "lens", ["产业链", "政策落地", "技术路线", "市场供需"])}
 ${field("分析深度", "analysis", ["简明", "深入"])}</div>
 <p>简明版每段最多 80 字，深入版最多 150 字。关闭同类新闻分组时只显示重点洞察。</p>
 ${area("question", "自定义分析指令（Prompt，选填）", "例如：人形机器人标准会先影响哪些零部件供应商？")}
 <p>可写关注对象、想验证的假设和分析方法。最多 1200 字，正式生成时发给 DeepSeek，请勿填写敏感信息。手机预览只演示版式。</p>
 <div class="row">${link("填入当前视角示例", "promptExample()")}</div>
 <details style="margin-top:12px"><summary style="cursor:pointer">查看组合后的分析指令</summary><div id="promptView" style="white-space:pre-wrap;overflow-wrap:anywhere;padding:12px;font-size:13px;line-height:1.8;background:#f4f7fa"></div></details>
 </fieldset></section>
<section class="box pane" id="personal" hidden><h2>推荐偏好</h2><p>点击选择重点方向，可多选。留空时按综合价值排序。</p>
 <div class="topics">${v.choices.map((t) => '<label><input type="checkbox" value="' + esc(t) + '" ' + (v.topics.includes(t) ? "checked" : "") + ">" + esc(t) + "</label>").join("")}</div>
 <div class="brpairs">${field("地区侧重", "region", ["国内优先", "国内外均衡", "海外优先"])}${field("来源偏好", "source", ["综合", "官方优先", "科研优先"])}</div>
 <div class="bar sp"><b>关键词强度</b>${link("＋ 添加关键词", "addWord()")}</div>
 <p>从 1 到 5 逐级增强。标题命中高于摘要，多词命中取最强一项。要屏蔽请使用下方过滤框。</p><div id="weights"></div>
 <h2 class="sp">事件偏好</h2>
 ${Object.entries(v.events)
   .map(
     ([k, n]) =>
       '<div class="eventWeight"><span>' +
       esc(k) +
       '</span><input type="range" min="1" max="5" aria-label="' +
       esc(k) +
       '" data-event="' +
       esc(k) +
       '" value="' +
       n +
       '"><b>' +
       n +
       "</b></div>",
   )
   .join("")}
 <p>排序综合事件重要性 30%、个人偏好 25%、产业影响 20%、来源质量 15%、信息增量 10%。</p>
 ${area("exclude", "过滤标题中的关键词 · 逗号分隔", "招聘，股价")}
 ${area("focus", "给 DeepSeek 的补充要求", "描述你想深入了解的事件、公司或技术")}
 <p>选中的方向会提高候选排序。地区和来源偏好用于 AI 选题。补充要求会发给 DeepSeek，请勿填写私人信息。</p></section>
 <section class="box pane" id="delivery" hidden><div class="bar"><h2>时间与投递</h2>${badge(!v.loaded ? "调度未加载" : v.enabled ? "已开启" : "已暂停", !v.loaded ? "bad" : v.enabled ? "good" : "plain")}</div>
 <div class="brpairs"><label>每天开始生成<input type="time" id="br-time" required value="${esc(v.time)}"></label><div style="align-self:center">${tick("enabled", "自动生成并投递")}</div></div>
 <p>按 Mac 本地时间。最近 30 分钟没有新采集时先刷新，完成后发信。当天已投递则不重复发送。</p><p>智能唤醒 · ${D.wake?.enabled ? "已开启，插电时提前 " + D.wake.lead + " 分钟" : "未开启"}　${link("管理唤醒计划", "go(4)")}</p>
 <div class="bar sp"><b>收件邮箱</b>${link("＋ 添加邮箱", "addAddress()")}</div><div id="addresses"></div>
 <p>每人单独收到相同内容，其他收件人不可见。保存后从下一期生效。</p></section>
 <div class="row">${btn("保存全部设置", "saveBrief(this)", "primary")}${link("重置未保存的修改", "dailyBrief()")}</div><p id="result" class="warn"></p></div> <div class="preview"><div class="bar"><b>手机预览</b><div class="row"><button id="pvNews" onclick="showPart('news')">回到顶部</button><button id="pvTrend" onclick="showPart('trend')">定位趋势</button></div></div>
 <div id="phone"><div style="border-top:4px solid #143646;padding:12px 0"><strong style="font:900 26px 'Songti SC',serif">每日简报</strong><div id="sampleCount"></div></div>
 <div id="sampleNews"></div></div>
 <small id="sampleNote">正在读取本地示例…</small><br><small>取自已发简报，首次投递后可预览。更改分析指令不会重新生成历史内容。</small></div></div>
 <section class="box"><div class="bar"><h2>简报运行日志</h2><small>最近 80 条 · 顶部刷新查看</small></div>
 <p>单条失败最多重写两次，至少 ${v.minimum} 条合格才发送。整期失败或部分投递异常时尝试通知本机及发件邮箱。</p>
 <div style="max-height:260px;overflow:auto">${D.events.map((e) => '<div style="padding:9px 0;border-top:1px solid #e6ebef;overflow-wrap:anywhere">' + badge(e.level, e.level === "失败" ? "bad" : e.level === "完成" ? "good" : "plain") + "　" + esc(e.at.replace("T", " ")) + " · " + esc(e.stage) + "　" + esc(e.message) + "</div>").join("") || "<p>暂无运行记录</p>"}</div></section>
 <div class="box"><h2>近 30 期</h2>${D.issues.map(([day, at, title, states, info], i) => '<div class="bar sp"><div>' + esc(title) + "<p>" + esc(day + (at ? " · 最近提交 " + at.replace("T", " ") : "")) + " · " + (states.length ? "已提交 " + states.filter((x) => x === "accepted").length + " / " + states.length : at ? "已提交" : "尚无发送记录") + "</p></div>" + '<div class="row">' + link("查看简报", "showIssue(" + i + ")") + (info.pending ? badge("待核对", "bad") : recipientChoice(info, i) + btn(info.partial ? "补发未成功地址" : "重发", "resendIssue(" + i + ",this)")) + "</div>" + "</div>").join("") || "<p>暂无简报</p>"}</div>`;
  for (let key of [
    "analysis",
    "horizon",
    "lens",
    "count",
    "region",
    "source",
    "depth",
  ])
    if ($("br-" + key)) $("br-" + key).value = v[key];
  v.recipients.forEach((x) => addAddress(x));
  if (!v.recipients.length) addAddress();
  $("br-question").maxLength = 1200;
  $("br-question").rows = 5;
  for (let [k, n] of Object.entries(v.weights)) addWord(k, n, false);
  if (!Object.keys(v.weights).length) addWord("", 4, false);
  document.querySelector(".brief").oninput = (e) => {
    if (!e.target.closest("#delivery")) refreshExample(e);
  };
  openBriefTab(briefTab);
  refreshExample();
}
function addAddress(x = "") {
  const el = document.createElement("div");
  el.className = "addr";
  el.innerHTML =
    '<input type="email" autocomplete="off" aria-label="收件人" placeholder="name@example.com" value="' +
    esc(x) +
    '">' +
    btn("移除", "this.parentElement.remove()", "link warn");
  $("addresses").append(el);
  if (!x) el.firstChild.focus();
}
async function saveBrief(b) {
  let v = draft();
  const keywords = [...$("weights").children]
    .map((r) => r.firstChild.value.trim().toLowerCase())
    .filter(Boolean);
  if (new Set(keywords).size !== keywords.length)
    return notice("关键词重复，请检查推荐偏好");
  v.recipients = [
    ...new Set(
      [...document.querySelectorAll("#addresses input")]
        .map((x) => x.value.trim())
        .filter(Boolean),
    ),
  ];
  if (v.enabled && !v.recipients.length)
    return ($("result").textContent = "请至少保留一个收件人");
  if (!v.time) return ($("result").textContent = "请选择生成时间");
  if (
    v.enabled &&
    (!D.brief.enabled ||
      v.recipients.some((x) => !D.brief.recipients.includes(x))) &&
    !confirm(
      "从下一期开始，将每日简报逐封发送至以下地址。确认保存？\n\n" +
        v.recipients.join("\n"),
    )
  )
    return;
  b.disabled = true;
  try {
    await act("briefing", v);
  } catch (e) {
    notice(e.message);
    $("result").textContent = e.message;
  } finally {
    b.disabled = false;
  }
}
function recipientChoice(info, i) {
  if (info.targets.length < 2) return "";
  return (
    '<select style="max-width:190px" aria-label="重发收件人" id="target-' +
    i +
    '"><option value="all">全部待发地址（' +
    info.targets.length +
    "）</option>" +
    info.targets
      .map((a, j) => '<option value="' + j + '">' + esc(a) + "</option>")
      .join("") +
    "</select>"
  );
}
function todayStatus() {
  const t = D.todayIssue,
    fail = D.events.find((x) => x.at.startsWith(t.day) && x.level === "失败");
  if (!D.brief.configured || !t.targets.length)
    return "尚未完成邮件配置。请运行 manage.py mail 并在时间与投递中添加收件人。";
  if (t.pending) return "投递状态待核对，已暂时阻止重复发送";
  if (!t.ready)
    return (
      (fail
        ? esc(fail.stage + "失败 · " + fail.message) + "。"
        : "今日尚未成稿。") + "确认后将按已保存设置重新生成并发送。"
    );
  if (t.partial) return "仅补发尚未成功的收件地址。";
  return t.sent
    ? "今日已提交，再次发送将复用原稿。"
    : "已有预览稿，可直接投递。";
}
let sendingIssue = false;
async function resendIssue(i, b) {
  if (sendingIssue) return;
  const [day, at, , , info] =
    i === "today"
      ? [D.todayIssue.day, D.todayIssue.sent, null, null, D.todayIssue]
      : D.issues[i];
  const choice = $("target-" + i)?.value || "all";
  const targets =
    choice === "all" ? info.targets : [info.targets[Number(choice)]];
  if (
    !confirm(
      "确认" +
        (!info.ready
          ? "按已保存设置重新生成并发送"
          : info.partial
            ? "补发未成功地址"
            : at
              ? "再次发送"
              : "发送预览稿") +
        "？\n" +
        day +
        " 每日简报\n" +
        targets.join("\n") +
        "\n每个邮箱单独投递。",
    )
  )
    return;
  sendingIssue = true;
  b.disabled = true;
  b.textContent = info.ready ? "发送中…" : "正在重新生成…";
  $("retryToday").disabled = true;
  $("todayProgress").textContent = info.ready
    ? "正在提交邮件，请勿重复点击。"
    : "正在更新资讯、生成并校验简报，可能需要几分钟。";
  try {
    const r = await api("resend", { id: day, token: info.token, choice });
    notice(r.msg);
  } catch (e) {
    alert(e.message + "。请先查看运行日志，核对后再操作。");
  } finally {
    sendingIssue = false;
    await load();
  }
}
function showIssue(i) {
  act("issue", { id: D.issues[i][0] }, false);
}
function wakeCard() {
  const w = D.wake;
  if (!w || !w.installed)
    return '<section class="box"><h2>智能唤醒</h2><p>暂时无法读取唤醒服务，请检查安装。</p></section>';
  const status = !w.active
    ? "服务未运行"
    : !w.enabled
      ? "已关闭"
      : !w.matched
        ? "需重新保存"
        : !w.ac
          ? "电池供电 · 暂停唤醒"
          : w.events.length === w.times.length
            ? "已登记"
            : "等待系统登记";
  return `<section class="box"><div class="bar"><h2>智能唤醒</h2>${badge(status, status === "已登记" ? "good" : "plain")}</div>
 <p>仅在接通电源时提前唤醒 Mac。时间随采集和简报设置同步，任务结束后允许正常休眠。</p>
 <div class="row sp"><label style="display:flex;align-items:center;gap:6px"><input style="width:auto" id="wake-on" type="checkbox" ${w.enabled ? "checked" : ""}>启用智能唤醒</label>
 <label>提前 <select id="wake-min">${Array.from({ length: 15 }, (_, i) => "<option " + (i + 1 === w.lead ? "selected" : "") + ">" + (i + 1) + "</option>").join("")}</select> 分钟</label>
 ${btn("保存唤醒设置", "saveWake(this)", "primary")}</div>
 <div class="sp"><b>每日唤醒时间</b>　${w.enabled ? w.times.join("　") : "已暂停"}</div>
 <p>系统已登记　${w.events.map(esc).join(" · ") || "暂无"}　${link("刷新状态", "load()")}</p>
 <p>同步约需 20 秒。请保持登录、接通电源并打开屏盖。锁屏不影响调度，关机时不会自动开机。</p></section>`;
}
async function saveWake(b) {
  b.disabled = true;
  try {
    await act("wake", {
      enabled: $("wake-on").checked,
      lead: Number($("wake-min").value),
    });
  } catch (e) {
    notice(e.message);
  } finally {
    b.disabled = false;
  }
}
function jobs() {
  $("page").innerHTML =
    '<section class="box"><div class="bar"><h2>每日采集时间</h2>' +
    badge(D.job[0] ? "已加载" : "未加载", D.job[0] ? "good" : "bad") +
    '</div><div class="row sp" id="times"></div><div class="row sp">' +
    btn("＋ 添加时间", "addTime()") +
    btn("保存调度", "saveTimes()", "primary") +
    "</div><p>使用 macOS 启动代理。关闭管理台后仍可运行。时间按本机时区计算。</p></section>" +
    wakeCard() +
    '<div class="box"><div class="bar"><h2>采集记录</h2>' +
    link("查看运行日志", "openFile('log')") +
    '</div><div class="sp">' +
    history(D.runs.length) +
    "</div></div>";
  D.times.forEach((t) => addTime(t));
}
function saveTimes() {
  const times = Array.from(
    $("times").querySelectorAll("input"),
    (e) => e.value,
  );
  if (confirm("保存为每天 " + times.join("、") + " 采集？"))
    act("schedule", { times });
}
if (location.hash === "#wake") tab = 4;
if (location.hash === "#daily") tab = 5;
load();
