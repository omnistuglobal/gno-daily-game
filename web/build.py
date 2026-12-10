#!/usr/bin/env python3
"""Builds the self-contained Tavern front end: queries the live realm over the public RPC and inlines the answers.
No dependencies, no build toolchain: python3 web/build.py writes docs/index.html, which works from a file:// path
or GitHub Pages. Re-run it to refresh the snapshot; the page says when the data was fetched.
"""
import base64, json, sys, urllib.request, datetime, html, os, re

RPC = os.environ.get("RPC", "https://rpc.onyx.testnets.gno.land")
REALM = os.environ.get("REALM", "gno.land/r/g18dh79d88dl7cuw3lwsac46fd98rz4dlljruu33/tavern")
PATHS = {"word": "", "season": "season", "stats": "stats", "duels": "duels"}


def qrender(path):
    data = base64.b64encode(f"{REALM}:{path}".encode()).decode()
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "abci_query",
                       "params": {"path": "vm/qrender", "data": data}}).encode()
    req = urllib.request.Request(RPC, body, {"Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=30))["result"]["response"]
    # the RPC answers with {"ResponseBase": {"Data": <base64>}} on this node
    b64 = (r.get("ResponseBase") or {}).get("Data") or r.get("ResponseBase64")
    if b64:
        return base64.b64decode(b64).decode(errors="replace")
    resp = r.get("Response")
    if isinstance(resp, str):
        return resp
    return base64.b64decode(resp or b"").decode(errors="replace")


def md(text):
    """Just enough markdown for the realm's own output: headings, list items, bold, links, code."""
    out = []
    for line in text.splitlines():
        s = html.escape(line)
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"\[([^\]]+)\]\((:?[^)]*)\)", r'<span class="lnk">\1</span>', s)
        if line.startswith("[Home](.)"):
            continue  # the tabs above are the navigation
        if line.startswith("# "):
            out.append(f"<h2>{s[2:]}</h2>")
        elif line.startswith("## "):
            out.append(f"<h3>{s[3:]}</h3>")
        elif line.startswith("- "):
            out.append(f"<li>{s[2:]}</li>")
        elif line.strip() == "":
            out.append("")
        else:
            out.append(f"<p>{s}</p>")
    body = "\n".join(out)
    return re.sub(r"(<li>.*?</li>\n?)+", lambda m: "<ul>" + m.group(0) + "</ul>", body, flags=re.S)




PLAY_HTML = """
<section id=play class=on>
<div class=grid>
  <div class=card style="grid-column:1/-1">
    <div class=k>play today's word</div>
    <p class=sub style="margin:.35rem 0 .9rem">Three ways in. All three end in the same on-chain <code>Guess</code> call.</p>
    <p class=sub style="margin:0 0 .9rem">The rules of the day: six blind guesses from a 496-word list, and the whole board is scored when the day closes, so scores and solves appear at the reveal rather than after each guess. A solve is rare on purpose; the ladder pays 6 points for a one-guess solve down to 1 for six.</p>
    <div style="display:grid;gap:1rem">
      <div>
        <div><b>1. From this page</b> <span class=sub>- with the Adena wallet extension</span></div>
        <div id=wallet class=sub style="margin:.35rem 0 .45rem">Checking for the Adena wallet...</div>
        <div id=playbox style="display:none">
          <input id=guess maxlength=5 placeholder="crane" autocomplete=off spellcheck=false
                 style="background:#0f131b;border:1px solid var(--line);color:var(--fg);border-radius:10px;padding:.6rem .8rem;font:inherit;text-transform:lowercase;width:9rem">
          <button id=send style="background:#2c5a99;border:0;color:#fff;border-radius:10px;padding:.62rem 1.1rem;font:inherit;cursor:pointer">Send guess</button>
          <span id=msg class=sub style="margin-left:.6rem"></span>
        </div>
      </div>
      <div>
        <div><b>2. In gnoweb</b> <span class=sub>- no install, and it works on a phone; the realm page shows the sealed hash and the standings</span></div>
        <div style="margin-top:.45rem"><a id=gnoweb href="#" style="display:inline-block;background:#2c5a99;color:#fff;text-decoration:none;border-radius:10px;padding:.55rem 1rem">Open the realm on gnoweb</a></div>
      </div>
      <div>
        <div><b>3. From a terminal</b> <span class=sub>- paste your key name and run it</span></div>
        <pre id=cmd style="background:#0f131b;border:1px solid var(--line);border-radius:10px;padding:.8rem;overflow:auto;font-size:.8rem;white-space:pre-wrap;margin:.45rem 0">__CMD__</pre>
        <button id=copy style="background:var(--card);border:1px solid var(--line);color:var(--fg);border-radius:10px;padding:.5rem .9rem;font:inherit;cursor:pointer">Copy command</button>
        <span id=copyok class=sub style="margin-left:.6rem"></span>
      </div>
    </div>
    <div id=result style="margin-top:.8rem"></div>
  </div>
</div>
</section>
"""

PLAY_JS = """
const REALM = "%(realm)s", RPC = "%(rpc)s", CHAIN = "%(chain)s";
const $ = id => document.getElementById(id);
function short(a){ return a && a.length > 16 ? a.slice(0,10)+'...'+a.slice(-4) : a; }
async function connect(){
  try {
    await window.adena.AddEstablish("Sealed Tavern", [CHAIN]);
    const acc = await window.adena.GetAccount();
    const addr = acc && acc.data && acc.data.address;
    if (!addr) throw new Error((acc && acc.message) || "no address returned");
    $('wallet').innerHTML = "Connected: <b>" + short(addr) + "</b> on " + ((acc.data && acc.data.chainId) || CHAIN);
    $('playbox').style.display = "block"; $('playbox').dataset.addr = addr;
  } catch (e) { $('wallet').textContent = "Could not connect: " + ((e && e.message) || e); }
}
async function send(){
  const word = ($('guess').value || "").trim().toLowerCase();
  if (!/^[a-z]{5}$/.test(word)) { $('msg').textContent = "Five letters a to z."; return; }
  const addr = $('playbox').dataset.addr;
  $('msg').textContent = "Waiting for the wallet...";
  try {
    const r = await window.adena.DoContract({
      messages: [{ type: "/vm.m_call", value: { caller: addr, send: "", pkg_path: REALM, func: "Guess", args: [word] } }],
      networkInfo: { chainId: CHAIN, rpcUrl: RPC }
    });
    if (r && r.status === "success") {
      const h = (r.data && (r.data.hash || (r.data.result && r.data.result.hash))) || "";
      $('msg').textContent = "";
      $('result').innerHTML = '<div class=card><div class=k>guess sent</div><p><b>' + word + '</b> is on chain for day ' +
        (window.__day || "") + '.</p><p class=hash style="font-size:.8rem">tx ' + h + '</p>' +
        '<p class=sub>Word results are scored when the day is revealed, so a streak moves then. The realm deliberately shows no score before the reveal.</p></div>';
      refresh();
    } else { $('msg').textContent = "Wallet said: " + ((r && r.message) || "unknown error"); }
  } catch (e) { $('msg').textContent = "Failed: " + ((e && e.message) || e); }
}
async function refresh(){
  try {
    const res = await fetch(RPC, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "abci_query", params: { path: "vm/qrender", data: btoa(REALM + ":") } }) });
    const j = await res.json();
    const b64 = j.result && j.result.response && j.result.response.ResponseBase && j.result.response.ResponseBase.Data;
    if (!b64) return;
    const txt = atob(b64);
    const m = txt.match(/day (\\d+), season (\\d+)/), h = txt.match(/sealed: `([0-9a-f]{64})`/);
    if (m) { window.__day = m[1];
      document.querySelectorAll('.k').forEach(k => {
        const t = k.textContent.trim();
        if (t === 'today') k.nextElementSibling.textContent = 'day ' + m[1];
        if (t === 'season') k.nextElementSibling.textContent = m[2];
      });
    }
    if (h) document.querySelectorAll('.k').forEach(k => { if (k.textContent.trim() === 'the hash on chain') k.nextElementSibling.textContent = h[1]; });
    const pill = document.querySelector('header .pill');
    if (pill) pill.textContent = 'live realm Onyx testnet, read ' + new Date().toISOString().slice(11,16) + ' UTC';
  } catch (e) { /* offline is fine, the snapshot stands */ }
}
window.addEventListener('load', () => {
  $('cmd').textContent = __CMD_JSON__;
  $('gnoweb').href = __GNOWEB__;
  if (window.adena) { $('wallet').textContent = 'Adena found (v' + (window.adena.version || '?') + '). Connecting...'; connect(); }
  else { $('wallet').textContent = 'Adena is not installed in this browser, so use 2 or 3 below. Nothing here is faked: in-page signing needs the extension.'; }
  $('send').onclick = send;
  $('copy').onclick = async () => {
    try { await navigator.clipboard.writeText($('cmd').textContent); $('copyok').textContent = 'Copied.'; }
    catch (e) { $('copyok').textContent = 'Select the text above and copy.'; }
  };
  refresh();
});
"""


CSS = """
:root{--bg:#0b0d12;--card:#141821;--line:#232a37;--fg:#e8ebf2;--dim:#93a0b4;--acc:#7cb0ff;--ok:#46c46b;--gold:#f2c14e}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(1200px 600px at 20% -10%,#16223a 0%,var(--bg) 55%);color:var(--fg);font:16px/1.6 -apple-system,Segoe UI,Roboto,sans-serif;min-height:100vh}
header{max-width:1080px;margin:0 auto;padding:2.2rem 1.2rem 0}
h1{font-size:2rem;margin:0 0 .3rem;letter-spacing:-.02em}
.sub{color:var(--dim);font-size:.95rem}
.pill{display:inline-block;font-size:.75rem;padding:.2rem .6rem;border-radius:999px;border:1px solid var(--line);color:var(--dim);margin-right:.4rem}
.pill b{color:var(--ok)}
nav{max-width:1080px;margin:1.4rem auto 0;padding:0 1.2rem;display:flex;gap:.5rem;flex-wrap:wrap}
nav button{background:var(--card);border:1px solid var(--line);color:var(--dim);padding:.5rem 1rem;border-radius:10px;font:inherit;font-size:.9rem;cursor:pointer}
nav button.on{color:var(--fg);border-color:#3b6fb8;box-shadow:0 0 0 1px #2c5a99 inset}
main{max-width:1080px;margin:0 auto;padding:1.2rem}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:.9rem;margin:1rem 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:1.1rem 1.2rem}
.card .k{color:var(--dim);font-size:.78rem;text-transform:uppercase;letter-spacing:.06em}
.card .v{font-size:1.5rem;font-weight:600;margin-top:.2rem}
.hash{font-family:ui-monospace,Menlo,monospace;font-size:.82rem;color:var(--acc);word-break:break-all}
section{display:none}section.on{display:block}
h2{font-size:1.35rem;margin:1.6rem 0 .4rem}h3{font-size:1rem;color:var(--dim);text-transform:uppercase;letter-spacing:.05em;margin:1.4rem 0 .4rem}
p{margin:.35rem 0}ul{margin:.3rem 0 .6rem;padding-left:1.2rem}li{margin:.15rem 0}
code{background:#1c2331;padding:.1rem .35rem;border-radius:5px;font-size:.85em}
.lnk{color:var(--acc)}
footer{max-width:1080px;margin:2rem auto 3rem;padding:0 1.2rem;color:var(--dim);font-size:.85rem}
a{color:var(--acc)}
"""

HTML = """<!doctype html><html lang=en><meta charset=utf-8><title>Sealed Tavern</title>
<meta name=viewport content="width=device-width,initial-scale=1"><style>__CSS__</style>
<header>
<h1>Sealed Tavern</h1>
<div class=sub>A daily word game on Gno.land where the answer is sealed before anyone plays, plus dice duels nobody can steer.</div>
<div style="margin-top:.8rem"><span class=pill>live realm <b>Onyx testnet</b></span><span class=pill>snapshot __WHEN__</span><span class=pill>chain __CHAIN__</span></div>
</header>
<nav>__NAV__</nav>
<main>__PLAY__<div id=tabs>__BODY__</div></main>
<footer>Read from the realm <span class=hash>__REALM__</span> over the public RPC. The page refreshes itself from the chain when
it loads; the baked snapshot is the fallback when the RPC is unreachable. Re-run <code>python3 web/build.py</code> to refresh the
baked copy. Source: <a href="https://github.com/omnistuglobal/gno-daily-game">github.com/omnistuglobal/gno-daily-game</a> (Apache-2.0).</footer>
<script>
const b=document.querySelectorAll('nav button'),s=document.querySelectorAll('section');
function open(t){b.forEach(y=>y.classList.toggle('on',y.dataset.t===t));s.forEach(y=>y.classList.toggle('on',y.id===t));}
const p=new URLSearchParams(location.search).get('t')||location.hash.slice(1);
if(p)open(p);window.scrollTo(0,0);
b.forEach(x=>x.onclick=()=>open(x.dataset.t));
</script></html>"""


def main():
    pages = {k: qrender(p) for k, p in PATHS.items()}
    home = pages["word"]
    sealed = ""
    m = re.search(r"Today's word is sealed: `([0-9a-f]{64})`", home)
    if m:
        sealed = m.group(1)
    day = re.search(r"day (\d+), season (\d+)", home)
    tabs = [("word", "Today"), ("season", "Season"), ("stats", "Stats"), ("duels", "Duels")]
    nav = "".join(f'<button data-t="{k}"{" class=on" if i == 0 else ""}>{label}</button>' for i, (k, label) in enumerate(tabs))
    body = ""
    for i, (k, label) in enumerate(tabs):
        inner = ""
        if k == "word":
            inner += '<div class=grid>'
            inner += f'<div class=card><div class=k>today</div><div class=v>day {day.group(1) if day else "?"}</div></div>'
            inner += f'<div class=card><div class=k>season</div><div class=v>{day.group(2) if day else "?"}</div></div>'
            inner += f'<div class=card><div class=k>sealed answer</div><div class="v hash">{sealed[:12]}&hellip;</div></div>'
            inner += '</div>'
            inner += ('<div class=card><div class=k>the hash on chain</div><div class=hash>' + sealed + '</div>'
                      '<p style="color:var(--dim);font-size:.9rem;margin-top:.6rem">The answer itself is not on chain until the day ends. '
                      'Anyone can then reveal it: the realm recomputes sha256(word:salt) and rejects a wrong reveal.</p></div>')
        text = pages[k]
        extra = ""
        if k == "stats":
            # turn the realm's plain counts into bars, and lift the totals into cards
            counts = dict(re.findall(r"^(\d):\s*(\d+)$", text, flags=re.M))
            text = re.sub(r"^\d:\s*\d+$\n?", "", text, flags=re.M)
            text = re.sub(r"^## Solves by number of guesses$", "", text, flags=re.M)
            tot = dict(re.findall(r"^- ([a-z ]+): (\d+)$", text, flags=re.M))
            text = re.sub(r"^- [a-z ]+: \d+$\n?", "", text, flags=re.M)
            if tot:
                extra += '<div class=grid>' + "".join(
                    f'<div class=card><div class=k>{kk}</div><div class=v>{vv}</div></div>' for kk, vv in tot.items()) + '</div>'
            if counts:
                mx = max(int(v) for v in counts.values()) or 1
                bars = "".join(
                    f'<div style="display:flex;align-items:center;gap:.6rem;margin:.35rem 0">'
                    f'<span style="width:5.2rem;white-space:nowrap;color:var(--dim);font-size:.85rem">{k2} guess{"es" if k2 != "1" else ""}</span>'
                    f'<span style="height:14px;border-radius:7px;background:linear-gradient(90deg,#3b6fb8,#7cb0ff);width:{max(4, 380*int(v)//mx)}px"></span>'
                    f'<span style="color:var(--dim);font-size:.85rem">{v}</span></div>'
                    for k2, v in sorted(counts.items()))
                extra = "<div class=card><div class=k>solves by number of guesses</div>" + bars + "</div>"
        if k == "word":
            # the cards above already say this; keep only what they do not show
            cut = text.find("## Top of the season")
            text = text[cut:] if cut >= 0 else text
        inner += md(text) + extra
        body += f'<section id="{k}"{" class=on" if i == 0 else ""}>{inner}</section>'
    cmd = (f"gnokey maketx call -pkgpath {REALM} -func Guess -args crane "
           f"-gas-fee 1000000ugnot -gas-wanted 10000000 -broadcast -chainid onyx-1 "
           f"-remote {RPC} -home ~/gnokeys/home -insecure-password-stdin <your-key>")
    gnoweb = "https://gnoweb.onyx.testnets.gno.land/r/" + REALM.split("/r/")[-1]
    play = PLAY_HTML.replace("__CMD__", html.escape(cmd))
    js = (PLAY_JS.replace("%(realm)s", REALM).replace("%(rpc)s", RPC).replace("%(chain)s", "onyx-1")
          .replace("__CMD_JSON__", json.dumps(cmd)).replace("__GNOWEB__", json.dumps(gnoweb)))
    out = (HTML.replace("__CSS__", CSS).replace("__NAV__", nav).replace("__PLAY__", play).replace("__BODY__", body)
           .replace("</script></html>", "</script><script>" + js + "</script></html>")
           .replace("__WHEN__", datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"))
           .replace("__CHAIN__", "onyx-1").replace("__REALM__", REALM))
    out_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "index.html")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    open(out_path, "w").write(out)
    print("wrote docs/index.html", len(out), "bytes; sealed:", sealed[:16], "day:", day.group(0) if day else None)


if __name__ == "__main__":
    main()
