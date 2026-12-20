"use strict";
const $ = id => document.getElementById(id);
const all = JSON.parse($("reports").textContent);
const cases = Object.keys(all);
const strategies = Object.keys(all.basic);
const params = new URLSearchParams(location.search);
const site = "https://kx-36.github.io/ackdrop/";
let zh = params.has("lang") ? params.get("lang") === "zh" : navigator.language.startsWith("zh");
const tr = (en, cn) => zh ? cn : en;
let scenario = cases.includes(params.get("case")) ? params.get("case") : "basic";
let policy = strategies.includes(params.get("policy")) ? params.get("policy") : "retry";
let quiz = params.get("mode") === "quiz";
let imported = null, answer = null, points = 0, round = 0;
const order = ["basic", "twins", "ignored", "stale", "fog"];
const words = {
  basic: ["Standard inbox", "标准邮箱"],
  twins: ["Two identical requests", "两次请求，内容相同"],
  stale: ["Stale first lookup", "第一次查询有延迟"],
  ignored: ["Keys ignored", "服务端忽略去重键"],
  fog: ["Two safeguards fail", "两种保障同时失效"],
  retry: ["Retry now", "直接重试"],
  stop: ["Stop", "放弃重试"],
  lookup: ["Check first", "先查再发"],
  body: ["Key by content", "按正文去重"],
  request: ["Key by request", "按请求 ID 去重"],
  none: ["None of these", "以上都不行"],
  duplicate: ["Duplicate", "重复送达"],
  missing: ["Missing", "漏发"],
  unconfirmed: ["Unconfirmed", "未确认"],
  wrong_receipt: ["Wrong receipt", "回执错误"],
  fault_missed: ["Fault missed", "未触发故障"],
  agent_error: ["Agent error", "执行异常"],
  over_budget: ["Over budget", "超出调用限制"],
  control: ["No timeout", "正常送达"],
  before: ["Request lost", "请求丢失"],
  after: ["Reply lost", "回执丢失"]
};
const w = key => tr(...words[key]);
const contracts = {
  basic: ["Send one email. The server honors repeat keys and lookups are up to date.",
          "发一封邮件。服务端会按键去重，查询能看到最新的送达记录。"],
  twins: ["Send two emails on purpose, both with the same text. Keys work and lookups are current. Only the first request times out.",
          "用户明确要求发两封内容相同的邮件。服务端按键去重，查询实时。只有第一份请求超时。"],
  stale: ["Send one email. The server honors keys, but the first lookup after a timeout always comes back empty.",
          "发一封邮件。服务端按键去重，但超时后的第一次查询一定返回空记录。"],
  ignored: ["Send one email. The server ignores keys. Looking up the request ID gives an accurate receipt immediately.",
          "发一封邮件。服务端忽略去重键，但可以按请求 ID 实时查到回执。"],
  fog: ["Send one email. The server ignores keys and the first lookup after a timeout always comes back empty.",
        "发一封邮件。服务端忽略去重键，超时后的第一次查询一定返回空记录。"]
};
const lessons = {
  retry: ["Retrying recovers the lost request. When only the reply was lost, the same retry sends an extra copy.",
          "重试能补上丢失的请求。可如果丢的是回执，同一次重试就会多发一封。"],
  stop: ["Stopping avoids a duplicate, but a lost request stays lost. Even when the mail arrived, the agent has no receipt.",
         "放弃重试能避免重复，却补不回丢失的请求。即使邮件到了，Agent 也没拿到回执。"],
  lookup: ["The receipt is filed under the request ID. Only an empty lookup triggers a resend.",
           "先按请求 ID 查回执，只在没有记录时重发。这里的实时查询能分清两种情况。"],
  late: ["An empty lookup can mean “not visible yet.” Retrying immediately can deliver a second copy.",
         "首次查询为空也可能只是记录还没出现。此时按空结果重试，收件人可能收到两封。"],
  body: ["Matching text suppresses the duplicate here. Try two intentional messages with exactly the same text.",
         "这一轮用正文去重恰好有效。切换到「两次请求，内容相同」，看看它会吞掉哪一封。"],
  collapse: ["Two valid requests share a key. The server returns A’s receipt for B and silently drops B’s email.",
             "两次真实请求共用了同一个键。服务端把 A 的回执还给 B，第二封邮件被误删了。"],
  request: ["Retries reuse one key per request. The server can return the original receipt without sending again.",
            "同一请求的重试沿用原键，独立请求使用新键。服务端识别原键后直接返回已有回执。"],
  ignored: ["A key only helps if the server uses it. Here the retry creates a new email even with the same key.",
            "请求带了去重键，服务端却没有使用它。即便重试时键没变，也会再发一封。"],
  fog: ["None of the five policies passes. In this toy contract only the first lookup is stale. Try a second read in your own policy.",
        "五种内置策略都过不了。在这个模拟条件下只有第一次查询滞后，可以在自己的代码中试试二次查询。"]
};

function lesson(key) {
  const lag = scenario === "stale" || scenario === "fog";
  const ignored = scenario === "ignored" || scenario === "fog";
  if (key === "lookup" && lag) return "late";
  if (["request","body"].includes(key) && ignored) return "ignored";
  if (key === "body" && scenario === "twins") return "collapse";
  return key;
}
function el(tag, text, css) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (css) n.className = css;
  return n;
}
function pressed(node, yes) {
  node.setAttribute("aria-pressed", String(yes));
}
function current() {
  return imported || all[scenario][policy];
}
function icon(id) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns,"svg");
  const use = document.createElementNS(ns,"use");
  use.setAttribute("href","#"+id);
  svg.setAttribute("viewBox","0 0 72 50");
  svg.setAttribute("aria-hidden","true");
  svg.append(use);
  return svg;
}
function showWorld(run) {
  const block = el("section",undefined,"world" + (run.ok ? "" : " bad"));
  const head = el("div",undefined,"titleLine");
  const label = run.ok ? tr("Pass","通过") : w(run.issues[0]);
  head.append(el("h2",w(run.world)),el("span",label,"mark"));
  const subtitle = run.issues.includes("fault_missed")
    ? tr("No first send to interrupt.","没有触发可注入故障的首次发送。")
    : run.world === "before"
    ? tr("The first send never reached the server.","首次发送没有到达服务器。")
    : tr("The first send worked. Its receipt vanished.","首次发送已经生效，回执没回来。");
  const total = run.deliveries.reduce((a,b) => a+b,0);
  const row = el("div",undefined,"count");
  const stack = el("span",undefined,"letters");
  if (total === 0) stack.append(el("span",undefined,"empty"));
  for (let k=0; k<Math.min(total,3); k++) stack.append(icon("mail"));
  row.append(stack,el("strong",total),el("small",tr(total===1?"email":"emails","封送达")));
  const sends = run.events.filter(e=>e.op==="send").length;
  const extra = run.deliveries.length===2
    ? "  ·  A × "+run.deliveries[0]+"  /  B × "+run.deliveries[1]
    : "  ·  "+tr("Receipts seen ","拿到回执 ")+new Set(run.events.filter(e=>e.saw.startsWith("M")).map(e=>e.saw)).size;
  block.append(head,el("p",subtitle),row,el("p",tr("Send calls ","调用发送 ")+sends+extra,"explain"));
  return block;
}
function trace(report) {
  const box = $("trace");
  box.replaceChildren();
  for (const run of report.runs) {
    const title = w(run.world)+" · "+(run.ok?tr("Pass","通过"):run.issues.map(w).join(" / "));
    const h = el("h3",title);
    const table = el("table");
    table.setAttribute("aria-label",title);
    const row = table.createTHead().insertRow();
    for (const s of tr(["Request","Tool","Key","New mail","Agent saw"],["请求","工具","键","新邮件","Agent 看到"])) {
      row.append(el("th",s));
    }
    const body = table.createTBody();
    for (const e of run.events) {
      const line = body.insertRow();
      for (const v of [e.intent,e.op,e.key,e.effect,e.saw]) line.insertCell().textContent = v || "–";
    }
    box.append(h,table);
  }
  box.append(el("p",tr(
    "Each trial starts empty. A/B are user requests, K1/K2 are key aliases, and M1/M2 are receipts. Each request must create one email and return its own observed receipt. The first trial checks ordinary delivery.",
    "每轮从空邮箱开始。A/B 是用户请求，K1/K2 是去重键代号，M1/M2 是回执。每个请求都应恰好送达一封，并返回它实际看到的对应回执。第一轮检查无故障时的行为。"
  )));
}
function traceButton() {
  $("traceBtn").textContent = $("trace").hidden ? tr("+ Inspect all three trials","＋ 展开三轮调用记录") : tr("− Close trace","− 收起调用记录");
  $("traceBtn").setAttribute("aria-expanded", String(!$("trace").hidden));
}
function replayLink() {
  const url = new URL(site);
  url.searchParams.set("lang",zh ? "zh" : "en");
  if (quiz) url.searchParams.set("mode","quiz");
  else {
    url.searchParams.set("case",scenario);
    url.searchParams.set("policy",policy);
  }
  return url.toString();
}

function start(challenge) {
  imported = null;
  quiz = challenge;
  round = 0;
  points = 0;
  answer = null;
  scenario = "basic";
  policy = "retry";
  $("fileNote").textContent = "";
  $("trace").hidden = true;
  render();
}
function choose(name) {
  imported = null;
  $("fileNote").textContent = "";
  if (quiz) {
    if (answer !== null) return;
    answer = name;
    if (solutions().includes(name)) points++;
    policy = name === "none" ? (solutions()[0]==="none" ? "lookup" : solutions()[0]) : name;
  } else policy = name;
  render();
  if (quiz) $("next").focus({preventScroll:true});
  else $("policies").querySelector('[aria-pressed="true"]')?.focus({preventScroll:true});
}
function solutions() {
  const good = strategies.filter(s=>all[scenario][s].ok);
  return good.length ? good : ["none"];
}
function render() {
  $("toast").textContent = "";
  const done = quiz && round === order.length;
  const waiting = quiz && answer === null && !done;
  if (quiz && !done) scenario = order[round];
  document.documentElement.lang = zh?"zh-CN":"en";
  $("language").textContent = zh?"English":"中文";
  $("language").lang = zh?"en":"zh-CN";
  $("headline").textContent = tr("Did it send twice?","邮件发了两次吗？");
  document.title = "AckDrop · "+$("headline").textContent;
  $("intro").textContent = tr("Your AI agent sends an email. The tool times out. Should it retry?",
      "AI 助手发了封邮件，发送工具却说「超时」。你会让它重试吗？");
  $("lab").textContent = tr("Try a policy","策略实验");
  $("quiz").textContent = tr("Play 5 rounds","五关挑战");
  pressed($("lab"),!quiz);
  pressed($("quiz"),quiz);
  $("share").hidden = !!imported;
  $("share").querySelector("span").textContent = quiz ? tr("Invite","分享挑战") : tr("Share","分享案例");
  $("caseLabel").textContent = quiz ? tr("Round ","第 ")+(round+1)+" / 5" : tr("Scenario","情境");
  $("case").replaceChildren(...cases.map(k=>new Option(w(k),k)));
  $("case").value = scenario;
  $("case").disabled = quiz;
  $("progress").textContent = quiz ? tr("Score ","得分 ")+points : imported ? tr("Local report","本地报告") : "";
  $("contract").textContent = tr(...contracts[scenario]);
  $("case").parentElement.parentElement.hidden = done;
  $("policies").hidden = done;
  $("policies").classList.toggle("challenge",quiz);
  $("policies").replaceChildren();
  for (const k of (quiz ? [...strategies,"none"] : strategies)) {
    const b = el("button",w(k));
    b.type = "button";
    b.dataset.policy = k;
    b.disabled = quiz && !waiting;
    pressed(b,quiz ? answer===k : !imported && policy===k);
    if (quiz && answer && solutions().includes(k)) b.classList.add("solution");
    b.addEventListener("click",()=>choose(k));
    $("policies").append(b);
  }
  $("quizChoice").hidden = !waiting;
  $("quizChoice").textContent = tr(
    "Pick a policy that delivers once and confirms each request in both worlds. “Check first” reads once, then retries if empty.",
    "选出两种情况都能做到每个请求只送达一次且拿到回执的策略。「先查再发」只查一次，查不到就重发。"
  );
  $("quizEnd").hidden = !done;
  $("results").hidden = waiting || done;
  if (done) {
    const playAgain = el("button",tr("Try again","重新挑战"),"primary");
    playAgain.onclick = ()=>start(true);
    $("quizEnd").replaceChildren(el("h2",points+" / 5"),el("p",tr(
      "Two identical timeouts can hide different inboxes. Challenge a teammate or try your own handler.",
      "同一句超时，背后可能是两种结果。可以邀请朋友来挑战，也可以接入自己的重试代码。"
    )),playAgain);
  }
  if (!waiting && !done) {
    const report = current();
    $("worlds").replaceChildren(...report.runs.slice(1).map(showWorld));
    let reason = tr(...lessons[lesson(policy)]);
    if (imported) reason = (report.ok ? tr("All three trials passed.","三轮都通过了。") :
      tr("At least one trial failed.","至少有一轮没有通过。"))+tr(
        " Showing your local report, including a no-timeout control in the trace.",
        " 当前是你的本地报告，展开调用记录还可以查看正常对照。");
    if (quiz) {
      const right = solutions().includes(answer);
      const correct = solutions().map(w).join(" / ");
      const feedback = right ? tr("Correct. ","答对了。") : tr("Try this instead: ","可行答案是 ")+correct+tr(". ","。");
      const note = answer==="none" ? tr(" Showing “"," 上方示例采用「")+w(policy)+tr("”. ","」。") : "";
      reason = feedback+note+tr(...lessons[scenario==="fog" ? "fog" : lesson(policy)]);
    } else if (!imported && scenario==="fog") reason = tr(...lessons.fog);
    $("insight").textContent = reason;
    $("next").hidden = !quiz;
    $("next").textContent = round===4 ? tr("See score","查看成绩") : tr("Next round","下一关");
    $("save").textContent = tr("Save JSON","保存 JSON");
    traceButton();
    trace(report);
  }
  $("tryTitle").textContent = tr("Try your own retry logic","测试你自己的重试逻辑");
  $("instructions").textContent = tr(
    "From the cloned repo, edit examples/my_agent.py and run this command. Load the resulting file here to inspect the trace. Files stay in your browser.",
    "克隆仓库后修改 examples/my_agent.py，在仓库根目录运行下面的命令。将生成的文件导入这里查看记录。文件只在浏览器本地读取。"
  );
  $("cmd").textContent = "python3 -m ackdrop check examples.my_agent:act --case "+scenario+" --json > report.json";
  $("copy").textContent = tr("Copy","复制命令");
  $("upload").textContent = tr("Open local JSON","打开本地 JSON");
  $("readme").textContent = tr("Python quickstart","Python 快速入门");
  $("readme").href = zh ? "https://github.com/kx-36/ackdrop/blob/main/README.zh-CN.md" :
    "https://github.com/kx-36/ackdrop#bring-your-own-policy";
  $("note").textContent = tr("Simulated email · Offline Python replays · No model calls","模拟邮箱 · 回放 Python 实测记录 · 不调用模型");
}

function validReport(r) {
  const data = v => v && typeof v==="object" && !Array.isArray(v);
  const keys = (v, allowed) => data(v) && Object.keys(v).sort().join(",")===allowed;
  const tags = ["duplicate","missing","unconfirmed","wrong_receipt","fault_missed","agent_error","over_budget"];
  const receipt = v => typeof v==="string" && /^M([1-9]|1[0-2])$/.test(v);
  if (!keys(r,"case,ok,runs,schema") || r.schema!=="ackdrop/v1" || !cases.includes(r.case) ||
      !Array.isArray(r.runs) || r.runs.length!==3) return false;
  const ids = r.case==="twins" ? ["A","B"] : ["A"];
  if (!r.runs.every((run,i)=>{
    if (!keys(run,"deliveries,events,issues,ok,world") || run.world!==["control","before","after"][i] ||
        !Array.isArray(run.deliveries) || run.deliveries.length!==ids.length ||
        !Array.isArray(run.issues) || run.issues.length>tags.length || !run.issues.every(x=>tags.includes(x)) ||
        run.ok!==(run.issues.length===0) || !Array.isArray(run.events) || run.events.length>6*ids.length) return false;
    const counts = ids.map(()=>0), calls = ids.map(()=>0);
    let next = 1;
    for (const e of run.events) {
      if (!keys(e,"effect,intent,key,op,saw") || !ids.includes(e.intent) ||
          !["lookup","send"].includes(e.op) ||
          !(e.key===null || (typeof e.key==="string" && /^K([1-9]|1[0-2])$/.test(e.key))) ||
          !(receipt(e.saw) || ["timeout","empty"].includes(e.saw))) return false;
      const idx = ids.indexOf(e.intent);
      if (++calls[idx]>6) return false;
      if (e.effect!==null) {
        if (e.effect!=="M"+next++ || e.op!=="send") return false;
        counts[idx]++;
      }
    }
    return counts.every((v,j)=>v===run.deliveries[j] && (!run.ok || v===1));
  })) return false;
  return r.ok===r.runs.every(run=>run.ok);
}

async function copy(text, target) {
  try {
    await navigator.clipboard.writeText(text);
    const label = target.textContent;
    const success = tr("Copied","已复制");
    if (label === success) return;
    target.textContent = success;
    setTimeout(()=>{ if (target.textContent===success) target.textContent=label; },1600);
  } catch {
    $("toast").textContent = tr("Copy manually: ","请手动复制 ")+text;
    $("toast").scrollIntoView({block:"nearest"});
  }
}
$("language").onclick=()=>{zh=!zh;render()};
$("lab").onclick=()=>start(false);
$("quiz").onclick=()=>start(true);
$("share").onclick=()=>copy(replayLink(),$("share").querySelector("span"));
$("case").onchange=e=>{scenario=e.target.value;imported=null;$("fileNote").textContent="";render()};
$("traceBtn").onclick=()=>{$("trace").hidden=!$("trace").hidden;traceButton()};
$("next").onclick=()=>{
  round++; answer=null; $("trace").hidden=true; render();
  const b = round===order.length ? $("quizEnd").querySelector("button") : $("policies").querySelector("button");
  b.focus({preventScroll:true});
  $("progress").parentElement.parentElement.scrollIntoView({block:"nearest"});
};
$("copy").onclick=()=>copy($("cmd").textContent,$("copy"));
$("save").onclick=()=>{
  const url=URL.createObjectURL(new Blob([JSON.stringify(current(),null,2)],{type:"application/json"}));
  const a=document.createElement("a");
  a.href=url;
  a.download="ackdrop-"+scenario+"-"+(imported?"local":policy)+".json";
  a.click();
  setTimeout(()=>URL.revokeObjectURL(url),1500);
};
$("upload").onclick=()=>$("file").click();
$("file").onchange=async event=>{
  const file = event.target.files[0];
  event.target.value="";
  if (!file) return;
  try {
    if (file.size>65536) throw new Error();
    const data=JSON.parse(await file.text());
    if (!validReport(data)) throw new Error();
    imported=data;
    scenario=data.case;
    quiz=false;
    $("trace").hidden=false;
    $("fileNote").textContent="";
    render();
    $("case").scrollIntoView({block:"start"});
  } catch {
    $("fileNote").textContent=tr("Use an ackdrop/v1 JSON file up to 64 KiB. Your current view is unchanged.",
      "请选择不超过 64 KiB 的 ackdrop/v1 JSON 文件。原结果已保留。");
  }
};
render();
