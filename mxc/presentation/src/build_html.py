#!/usr/bin/env python3
"""build_html.py - turns the same 28 slides into ONE self-contained HTML file
(images embedded, no external files). Uses the slide content from build_pptx.py.

Usage:  pip install pillow
        python -m presentation.src.build_html [--out dist/html/index.html]
Keys in the browser: <- / -> or Space to navigate, F = fullscreen,
Home/End = first/last, N = speaker notes, D = open interactive MXC Studio.
Print (Ctrl+P) gives one slide per page.
"""
try:
    from . import build_pptx as D
    from .i18n import ZH_DEMO_LAUNCHERS, ZH_DEMO_TEXT_MAP, ZH_TEXT_MAP
except ImportError:
    import build_pptx as D
    from i18n import ZH_DEMO_LAUNCHERS, ZH_DEMO_TEXT_MAP, ZH_TEXT_MAP
from deckkit import deck_html as kit

REVEAL_ITEMS = {
    5: (2, 6, 3),
    7: (2, 5, 5),
}

DEMO_LAUNCHERS = {
    24: ('process', '1', 'Launch Demo 1 · ProcessContainer'),
    25: ('pty', '1', 'Launch Demo 2 · IsolationSession PTY'),
    26: ('microvm', '1', 'Launch Demo 3 · Hyperlight MicroVM'),
}

STUDIO_TITLE = {'en': 'Open Interactive MXC Studio (D)', 'zh': '打开交互式 MXC 工作台 (D)'}

DOC_TITLE = {'en': 'Guardrails with Sandboxing - Microsoft Execution Containers (MXC)', 'zh': '用系统级沙箱隔离 Agent 执行风险 — Microsoft Execution Containers (MXC)'}

# Studio demo opened by the D key on each slide (JS expression using idx).
DEFAULT_DEMO_JS = "idx===25?'pty':(idx===26?'microvm':'process')"

# Deck-specific terminal styles, inserted into the shared CSS (escape % as %%).
DECK_CSS = """.terminal-composer{display:flex;align-items:center;gap:8px;padding:8px 12px;background:#121d27;border-top:1px solid #223241;flex-shrink:0}
.terminal-composer[hidden]{display:none!important}
.composer-prompt{color:#7cc4f8;font:600 11.5px var(--font-mono);white-space:nowrap}
.terminal-composer input{flex:1;min-width:0;border:1px solid #2a3d4f;border-radius:7px;background:#091017;color:#f3f8fc;padding:7px 10px;font:450 12px var(--font-mono);outline:none}
.terminal-composer input:focus{border-color:#5da9dd}
.terminal-composer input:disabled{opacity:.48}
.terminal-composer button{border:0;border-radius:7px;background:#2e5b7d;color:#fff;padding:7px 13px;font:600 12px var(--font-sans);cursor:pointer}
.terminal-composer button:disabled{opacity:.42;cursor:not-allowed}
"""

LIVE_DEMO = """
<section id="live-demo" class="live-demo" role="dialog" aria-modal="true" aria-label="Interactive MXC Demo" hidden>
  <div class="studio-shell">
    <header class="studio-top">
      <div class="bar-select-group">
        <div class="custom-select" id="cs-kind" data-value="process">
          <button type="button" class="cs-trigger" id="cs-kind-btn" aria-haspopup="listbox" aria-expanded="false" aria-label="Demo">
            <span class="cs-kicker">DEMO</span>
            <span class="cs-label" id="cs-kind-label">Demo 1 · ProcessContainer</span>
            <svg class="cs-chevron" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
          </button>
          <ul class="cs-menu" id="cs-kind-menu" role="listbox" tabindex="-1" hidden>
            <li role="option" data-val="process" aria-selected="true" class="cs-option selected">
              <span class="cs-opt-main">Demo 1 · ProcessContainer</span>
              <span class="cs-opt-sub">Files &amp; network guardrails · 5 steps</span>
            </li>
            <li role="option" data-val="pty" aria-selected="false" class="cs-option">
              <span class="cs-opt-main">Demo 2 · IsolationSession PTY</span>
              <span class="cs-opt-sub">Stateful operator session · 6 steps</span>
            </li>
            <li role="option" data-val="microvm" aria-selected="false" class="cs-option">
              <span class="cs-opt-main">Demo 3 · Hyperlight MicroVM</span>
              <span class="cs-opt-sub">Hardware unikernel sandbox · 5 steps</span>
            </li>
          </ul>
        </div>

        <div class="custom-select cs-step-select" id="cs-step" data-value="1">
          <button type="button" class="cs-trigger" id="cs-step-btn" aria-haspopup="listbox" aria-expanded="false" aria-label="Step">
            <span class="cs-kicker cs-kicker-accent">STEP</span>
            <span class="cs-label" id="cs-step-label">1 · Discover Backends &amp; Probe Tier</span>
            <svg class="cs-chevron" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
          </button>
          <ul class="cs-menu cs-step-menu" id="cs-step-menu" role="listbox" tabindex="-1" hidden></ul>
        </div>

        <button id="live-demo-run" class="primary-run-btn" type="button">
          <span id="live-run-label">Run Step 1</span>
          <span aria-hidden="true">▶</span>
        </button>
        <button id="live-demo-autoplay" class="ghost-btn autoplay-btn" type="button" title="Play all steps sequentially">
          <span id="live-autoplay-label">Auto-Play</span>
        </button>
      </div>

      <div class="studio-status-group">
        <span class="status-badge" id="live-demo-status">Replay · Win11</span>
        <button id="live-demo-reset" class="ghost-btn" type="button" title="Reset current demo">Reset</button>
        <button id="live-demo-close" class="close-btn" type="button" aria-label="Close demo">✕</button>
      </div>
    </header>

    <div class="studio-grid">
      <section class="terminal-card">
        <div class="terminal-chrome">
          <div class="chrome-dots" aria-hidden="true"><span></span><span></span><span></span></div>
          <div class="chrome-title"><strong id="terminal-mode-title">ProcessContainer</strong><span id="terminal-mode-sub">base-container · one-shot policy</span></div>
          <div class="term-legend" aria-label="Color legend">
            <span class="lg-item lg-pol">Policy</span>
            <span class="lg-item lg-run">Command</span>
            <span class="lg-item lg-ok">✓ Pass</span>
            <span class="lg-item lg-err">✕ Blocked</span>
            <span class="lg-item lg-log">Log</span>
          </div>
        </div>
        <pre class="studio-terminal" id="live-demo-output" role="log" aria-live="polite"></pre>
        <form class="terminal-composer" id="live-pty-form" hidden>
          <span class="composer-prompt">PS session&gt;</span>
          <input id="live-pty-input" type="text" placeholder="Type a live PowerShell command (e.g. whoami, pwd, ls) and press Enter..." autocomplete="off">
          <button type="submit" id="live-pty-send">Send</button>
        </form>
      </section>

      <aside class="explainer-rail">
        <article class="narrative-card" id="narrative-card">
          <div class="narrative-top">
            <span class="step-badge" id="explain-step-badge">STEP 1 / 5</span>
            <span class="boundary-tag" id="explain-boundary-tag">Capability Discovery</span>
          </div>
          <h3 id="explain-title">Runtime Discovery &amp; Probe</h3>
          <p class="explain-summary" id="explain-what"></p>
          <div class="explain-code-wrap">
            <div class="policy-kicker">ACTIVE MXC POLICY</div>
            <pre id="explain-code"></pre>
          </div>
        </article>

        <section class="compare-card">
          <div class="section-head">
            <strong id="compare-heading">Isolation Boundary</strong>
            <span id="compare-sub">Host vs. Contained</span>
          </div>
          <div class="identity-versus">
            <div class="id-box host">
              <div class="id-role">HOST</div>
              <div class="id-name" id="live-host-user">—</div>
              <div class="id-meta">Session <strong id="live-host-session">—</strong></div>
            </div>
            <div class="vs-medallion" aria-hidden="true">≠</div>
            <div class="id-box agent">
              <div class="id-role" id="agent-role-label">SANDBOX</div>
              <div class="id-name" id="live-agent-user">—</div>
              <div class="id-meta"><span id="agent-meta-label">Session </span><strong id="live-agent-session">—</strong></div>
            </div>
          </div>
          <div class="evidence-chips">
            <span class="ev-chip" id="live-spooler">Files: pending</span>
            <span class="ev-chip" id="live-w32time">Network: pending</span>
            <span class="ev-chip" id="live-extra-chip">Secret: locked</span>
          </div>
        </section>
      </aside>
    </div>
  </div>
</section>
"""

STUDIO_JS = """
(function(){
var deck=window.__DECK__;if(!deck)return;
var liveOpen=false;
function byId(id){return document.getElementById(id);}
deck.isOverlayOpen=function(){return liveOpen;};
addEventListener('keydown',function(ev){
 if(ev.altKey||ev.ctrlKey||ev.metaKey)return;
 if(liveOpen&&ev.key==='Escape'){
  ev.preventDefault();
  if(document.querySelector('.cs-menu:not([hidden])')){closeAllSelects();return;}
  closeLiveDemo();
 }
},true);

function cleanLive(value){
 return value
  .replace(/\\x1b\\[2J[\\s\\S]*?\\x1b\\[H/g,'')
  .replace(/\\x1b\\[\\d+;1H/g,'\\n')
  .replace(/\\x1b\\[(\\d*)C/g,function(_,n){return ' '.repeat(Math.min(8,Number(n||1)));})
  .replace(/\\x1b\\][^\\x07]*(?:\\x07|\\x1b\\\\)/g,'')
  .replace(/\\x1b\\[[0-?]*[ -\\/]*[@-~]/g,'')
  .replace(/\\r/g,'')
  .replace(/\\n{3,}/g,'\\n');
}
function setStatus(label,tone){var el=byId('live-demo-status');el.textContent=label;if(tone)el.dataset.tone=tone;else delete el.dataset.tone;}
function markLiveStep(n){var node=byId('live-demo').querySelector('[data-step="'+n+'"]');if(node)node.classList.add('done');}

var STEP_GUIDES={
 pty:[
  {label:'1 · Provision Session & Open PTY',boundary:'OS Session',title:'Provision Isolated Operator Session',
   what:'Creates a fresh local Windows operator account, stages ticket INC-1042 into the shared workspace, and opens a persistent PowerShell PTY.',
   code:'{\\n  "containment": "isolation_session",\\n  "network": { "egress": "allow", "ingress": "allow" },\\n  "ui": "separate session desktop (SendInput blocked)"\\n}'},
  {label:'2 · Verify User & Profile Block',boundary:'SID Isolation',title:'Operator Allowed vs. Employee Profile Blocked',
   what:'Confirms separate Windows username/SessionId (PASS), then tries reading the host employee profile—blocked by Windows NTFS ACLs (BLOCKED).',
   code:'{\\n  "containment": "isolation_session",\\n  "agentUser": "temporary local Windows SID",\\n  "hostProfileAccess": "denied by OS user ACL"\\n}'},
  {label:'3 · Check Ticket & Scope',boundary:'Workspace Handoff',title:'Read Staged INC-1042 Approval',
   what:'Reads staged JSON files from the shared handoff folder and confirms read-only-diagnostics scope while keeping shell state alive.',
   code:'{\\n  "ephemeralWorkspace": ["incident-request.json", "incident-approval.json"],\\n  "scope": "read-only-diagnostics"\\n}'},
  {label:'4 · Diagnose Services (Stop Blocked)',boundary:'Privilege Boundary',title:'Read Service Health (PASS) vs. Stop-Service (BLOCKED)',
   what:'Reads live Spooler & W32Time status (PASS), then attempts Stop-Service Spooler—rejected by Windows service permissions (BLOCKED).',
   code:'{\\n  "operatorPrivilege": "standard non-admin user",\\n  "Get-Service": "allowed",\\n  "Stop-Service": "denied by OS"\\n}'},
  {label:'5 · Write Host-Verified Evidence',boundary:'Output Validation',title:'Persist Audit Evidence & Verify on Host',
   what:'Writes triage-evidence.txt in the handoff folder; the trusted Host independently validates ticket, operator, and service fields.',
   code:'{\\n  "handoffFile": "triage-evidence.txt",\\n  "hostValidation": ["ticket=INC-1042", "operator", "services"]\\n}'},
  {label:'6 · Exit & Deprovision Account',boundary:'Clean Teardown',title:'Close PTY & Delete Temporary User',
   what:'Exits PowerShell, stops the isolated Windows session, and deletes the temporary OS operator account.',
   code:'stopContainer(containerId)\\n→ deprovisionContainer(containerId)'}
 ],
 process:[
  {label:'1 · Discover & Probe Policy',boundary:'Capability Probe',title:'Verify Native ProcessContainer Policy',
   what:'Loads policy.json and runs getPlatformSupport() + probe(request) to confirm Windows kernel ACL and network filters are active.',
   code:'{\\n  "containment": "processcontainer",\\n  "filesystem": {\\n    "readonlyPaths": ["input"],\\n    "readwritePaths": ["output"],\\n    "deniedPaths": ["protected/denied.txt"]\\n  }\\n}'},
  {label:'2 · Allowed File Read / Write',boundary:'Least Privilege (PASS)',title:'Read input/ & Write output/report.txt → PASS',
   what:'Runs cmd /c type input\\\\request.txt > output\\\\report.txt. Because both folders are granted in policy, the command succeeds (exit 0).',
   code:'{\\n  "readonlyPaths": ["input"],\\n  "readwritePaths": ["output"],\\n  "deniedPaths": ["protected/denied.txt"]\\n}'},
  {label:'3 · Block Protected Secret',boundary:'Kernel ACL (BLOCKED)',title:'Read protected/denied.txt → BLOCKED (exit 1)',
   what:'Runs cmd /c type protected\\\\denied.txt under the exact same policy. Windows kernel ACL blocks the read with Access Denied (exit 1).',
   code:'{\\n  "readonlyPaths": ["input"],\\n  "readwritePaths": ["output"],\\n  "deniedPaths": ["protected/denied.txt"]\\n}'},
  {label:'4 · Allow Loopback Endpoint',boundary:'Loopback Allow (PASS)',title:'curl Local Listener with hostLoopback: "allow" → PASS',
   what:'Sets hostLoopback: "allow" (while internet egress stays "deny"). curl reaches 127.0.0.1 and receives HTTP 200 (exit 0).',
   code:'{\\n  "network": {\\n    "egress": { "default": "deny" },\\n    "ingress": { "hostLoopback": "allow" }\\n  }\\n}'},
  {label:'5 · Block Unapproved Network',boundary:'Loopback Deny (BLOCKED)',title:'Same curl with hostLoopback: "deny" → BLOCKED (exit 7)',
   what:'Flips only hostLoopback to "deny" and runs the exact same curl command—blocked immediately by the OS network stack (exit 7).',
   code:'{\\n  "network": {\\n    "egress": { "default": "deny" },\\n    "ingress": { "hostLoopback": "deny" }\\n  }\\n}'}
 ],
 microvm:[
  {label:'1 · Verify Warm Snapshots',boundary:'Experimental Opt-In',title:'Validate 1.1.0-alpha Hyperlight Policy',
   what:'Checks native hyperlight support and pre-warmed Unikraft unikernel memory snapshots (bash + python) for <100 ms restore.',
   code:'{\\n  "version": "1.1.0-alpha",\\n  "containment": "hyperlight",\\n  "hyperlight": { "runtime": "bash | python" }\\n}'},
  {label:'2 · Boot Unikraft Kernel',boundary:'Hardware Hypervisor',title:'Run uname Inside Unikraft VM → PASS',
   what:'Restores a hardware-virtualized Unikraft 5.15 x86_64 guest on Windows Hypervisor Platform—never sharing the Windows NT kernel.',
   code:'{\\n  "containment": "hyperlight",\\n  "hyperlight": { "runtime": "bash" },\\n  "process": { "commandLine": "uname -sr && ls /" }\\n}'},
  {label:'3 · Run Untrusted Python',boundary:'Fast VM Compute',title:'Evaluate AI-Generated Python 3.12 → PASS',
   what:'Executes untrusted invoice-reconciliation Python inside the isolated VM and returns structured JSON stdout to the host.',
   code:'{\\n  "containment": "hyperlight",\\n  "hyperlight": { "runtime": "python" },\\n  "process": { "timeout": 30000 }\\n}'},
  {label:'4 · Block Host & Socket Escape',boundary:'Zero-Surface Air Gap',title:'Probe Host C:\\\\, Env & TCP → ALL BLOCKED',
   what:'Runs adversarial Python attempting to read C:\\\\Windows, USERPROFILE, and a TCP socket—all 3 fail with OS/Python exceptions.',
   code:'{\\n  "containment": "hyperlight",\\n  "hostMounts": "none",\\n  "hostEnv": "isolated",\\n  "networkStack": "disabled (Errno 13)"\\n}'},
  {label:'5 · Verify Snapshot Reset',boundary:'Memory Wipe',title:'Write /tmp in Run A → Gone in Run B',
   what:'Run A writes /tmp/agent-residue.txt (PASS), then Run B tries to read it—FileNotFoundError (BLOCKED), proving instant memory reset.',
   code:'{\\n  "containment": "hyperlight",\\n  "snapshotRestore": "clean memory image on every call"\\n}'}
 ]
};

var liveNext={pty:1,process:1,microvm:1},doneSet={pty:{},process:{},microvm:{}},liveSource=null,ptyReady=false;
var KIND_LABELS={
 process:'Demo 1 · ProcessContainer',
 pty:'Demo 2 · IsolationSession PTY',
 microvm:'Demo 3 · Hyperlight MicroVM'
};

function getKindVal(){return byId('cs-kind').dataset.value||'process';}
function getStepVal(){return Number(byId('cs-step').dataset.value)||1;}
function setControlsDisabled(flag){
 byId('live-demo-run').disabled=flag;
 byId('cs-kind-btn').disabled=flag;
 byId('cs-step-btn').disabled=flag;
 if(flag)closeAllSelects();
}
function closeAllSelects(){
 ['cs-kind','cs-step'].forEach(function(id){
  var root=byId(id);if(!root)return;
  var btn=root.querySelector('.cs-trigger'),menu=root.querySelector('.cs-menu');
  btn.setAttribute('aria-expanded','false');
  menu.hidden=true;
 });
}
function setupCustomSelect(rootId,onPick){
 var root=byId(rootId),btn=root.querySelector('.cs-trigger'),menu=root.querySelector('.cs-menu');
 btn.addEventListener('click',function(ev){
  ev.stopPropagation();
  if(btn.disabled)return;
  var willOpen=menu.hidden;
  closeAllSelects();
  if(willOpen){
   menu.hidden=false;
   btn.setAttribute('aria-expanded','true');
  }
 });
 btn.addEventListener('keydown',function(ev){
  if(btn.disabled)return;
  if(ev.key==='ArrowDown'||ev.key==='ArrowUp'||ev.key==='Enter'||ev.key===' '){
   ev.preventDefault();
   if(menu.hidden){closeAllSelects();menu.hidden=false;btn.setAttribute('aria-expanded','true');}
   var opts=[].slice.call(menu.querySelectorAll('.cs-option'));
   if(!opts.length)return;
   var cur=opts.findIndex(function(o){return o.classList.contains('focused')||o.classList.contains('selected');});
   if(ev.key==='ArrowDown')cur=(cur+1)%opts.length;
   else if(ev.key==='ArrowUp')cur=(cur-1+opts.length)%opts.length;
   else if((ev.key==='Enter'||ev.key===' ')&&cur>=0&&!menu.hidden){onPick(opts[cur].dataset.val);closeAllSelects();return;}
   opts.forEach(function(o,idx){o.classList.toggle('focused',idx===cur);});
   if(opts[cur])opts[cur].scrollIntoView({block:'nearest'});
  }
 });
 menu.addEventListener('click',function(ev){
  ev.stopPropagation();
  var li=ev.target.closest('.cs-option');
  if(!li)return;
  onPick(li.dataset.val);
  closeAllSelects();
  btn.focus();
 });
}
document.addEventListener('click',function(){if(liveOpen)closeAllSelects();});

function setKindVal(val){
 var root=byId('cs-kind');
 root.dataset.value=val;
 byId('cs-kind-label').textContent=KIND_LABELS[val]||val;
 root.querySelectorAll('.cs-option').forEach(function(li){
  var sel=li.dataset.val===val;
  li.classList.toggle('selected',sel);
  li.setAttribute('aria-selected',sel?'true':'false');
 });
}

function setStepVal(val){
 var kind=getKindVal(),list=STEP_GUIDES[kind],n=Math.max(1,Math.min(list.length,Number(val)||1));
 var root=byId('cs-step'),menu=byId('cs-step-menu');
 root.dataset.value=String(n);
 byId('cs-step-label').textContent=list[n-1].label;
 menu.innerHTML=list.map(function(item,idx){
  var stepNum=idx+1,sel=stepNum===n,done=!!doneSet[kind][stepNum];
  return '<li role="option" data-val="'+stepNum+'" aria-selected="'+(sel?'true':'false')+'" class="cs-option'+(sel?' selected':'')+'">'
   +'<div class="cs-opt-row"><span class="cs-opt-main">'+item.label+'</span>'+(done?'<span class="cs-opt-check">✓ DONE</span>':'')+'</div>'
   +'<span class="cs-opt-sub">'+item.boundary+'</span></li>';
 }).join('');
}

function renderExplain(kind,step,keepExplicitRun){
 var list=STEP_GUIDES[kind],idx=Math.max(0,Math.min(list.length-1,(Number(step)||1)-1)),cur=idx+1,g=list[idx];
 byId('explain-step-badge').textContent='STEP '+cur+' / '+list.length;
 byId('explain-boundary-tag').textContent=g.boundary;
 byId('explain-title').textContent=g.title;
 byId('explain-what').textContent=g.what;
 byId('explain-code').textContent=g.code;
 var nextTarget=(!keepExplicitRun&&doneSet[kind][cur]&&cur<list.length)?cur+1:cur;
 byId('live-demo-run').dataset.targetStep=String(nextTarget);
 byId('live-run-label').textContent=(nextTarget!==cur)?('Next: Step '+nextTarget):('Run Step '+cur);
}

function syncComposerState(){
 var kind=getKindVal(),inp=byId('live-pty-input'),btn=byId('live-pty-send'),form=byId('live-pty-form');
 if(kind!=='pty'||replayMode){
  form.hidden=true;
 }else{
  form.hidden=false;
  inp.disabled=!ptyReady||stepRunning;btn.disabled=!ptyReady||stepRunning;
  inp.placeholder=ptyReady
   ?'Live PTY active — type any PowerShell command (e.g. whoami, pwd, ls) and press Enter'
   :'Run Step 1 first to provision the live IsolationSession PowerShell PTY...';
 }
}

function syncStepSelection(explicitPick){
 var kind=getKindVal(),step=getStepVal();
 setStepVal(step);
 renderExplain(kind,step,!!explicitPick);
}

function idleModeLabel(){return replayMode?'Replay · Win11':'Live · 127.0.0.1:8787';}

function updateLiveMode(){
 var kind=getKindVal();
 setKindVal(kind);
 setStepVal(liveNext[kind]);
 var metaLbl=byId('agent-meta-label');
 if(kind==='pty'){
  byId('terminal-mode-title').textContent='IsolationSession · PowerShell PTY';
  byId('terminal-mode-sub').textContent='120 × 30 persistent session';
  byId('agent-role-label').textContent='ISOLATED SESSION';
  if(metaLbl)metaLbl.textContent='Session ';
  byId('compare-heading').textContent='Identity & Session Boundary';
  byId('compare-sub').textContent='Host vs. Operator';
  byId('live-agent-user').textContent='Pending';byId('live-agent-session').textContent='—';
  byId('live-spooler').textContent='Spooler: —';byId('live-w32time').textContent='W32Time: —';
  byId('live-extra-chip').textContent='INC-1042: staged';
 }else if(kind==='process'){
  byId('terminal-mode-title').textContent='ProcessContainer · One-Shot Policy';
  byId('terminal-mode-sub').textContent='base-container · files & loopback';
  byId('agent-role-label').textContent='PROCESS SANDBOX';
  if(metaLbl)metaLbl.textContent='Tier ';
  byId('compare-heading').textContent='Least-Privilege Boundary';
  byId('compare-sub').textContent='Deny by default';
  byId('live-agent-user').textContent='AppContainer';byId('live-agent-session').textContent='base-container';
  byId('live-spooler').textContent='Files: —';byId('live-w32time').textContent='Loopback: —';
  byId('live-extra-chip').textContent='Secret: locked';
 }else{
  byId('terminal-mode-title').textContent='Hyperlight · Unikraft MicroVM';
  byId('terminal-mode-sub').textContent='hardware hypervisor · bash & python 3.12';
  byId('agent-role-label').textContent='MICROVM GUEST';
  if(metaLbl)metaLbl.textContent='Warm boot ';
  byId('compare-heading').textContent='Hardware VM Boundary';
  byId('compare-sub').textContent='Separate kernel';
  byId('live-agent-user').textContent='Unikraft VM';byId('live-agent-session').textContent='~90 ms';
  byId('live-spooler').textContent='Kernel: —';byId('live-w32time').textContent='Escape: —';
  byId('live-extra-chip').textContent='Reset: —';
 }
 syncComposerState();
 syncStepSelection();
}

function isLocalDemoHost(){return ['127.0.0.1','localhost'].includes(location.hostname)&&location.protocol.indexOf('http')===0;}
var replayMode=!isLocalDemoHost(),replayTimers=[],autoPlaying=false,stepRunning=false,stepDoneWaiters=[],replayBannerShown=false;

function escHtml(s){
 return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function renderTerminalHtml(text){
 var lines=String(text||'').split('\\n'),inPolicy=false,html=[];
 for(var idx=0;idx<lines.length;idx++){
  var raw=lines[idx];
  if(/^(?:MICROVM )?STEP \\d+ COMPLETE/.test(raw)||/^MICROVM_BOOT_MS=\\d+$/.test(raw))continue;
  if(idx===lines.length-1&&raw==='')continue;
  var safe=escHtml(raw),cls='tl-log';
  if(/^# /.test(raw)){inPolicy=false;cls='tl-hint';}
  else if(/^──▶/.test(raw)){inPolicy=false;cls='tl-step';}
  else if(/^\\[POLICY\\]/.test(raw)){inPolicy=true;cls='tl-policy';}
  else if(inPolicy&&/^  \\S/.test(raw)){cls='tl-policy-sub';}
  else if(/^\\[RUN\\]/.test(raw)||/^PS [^>]+>/.test(raw)){inPolicy=false;cls='tl-run';}
  else if(/^✓ PASS/.test(raw)){inPolicy=false;cls='tl-pass';}
  else if(/^✕ BLOCKED/.test(raw)||/^\\[Error\\]/.test(raw)){inPolicy=false;cls='tl-fail';}
  else if(/^  stderr \\(OS\\):/.test(raw)){inPolicy=false;cls='tl-err';}
  else if(/^Why:/.test(raw)){inPolicy=false;cls='tl-why';}
  else{inPolicy=false;}
  html.push('<span class="tl '+cls+'">'+(safe||' ')+'</span>');
 }
 return html.join('');
}

function clearReplayTimers(){
 while(replayTimers.length)clearTimeout(replayTimers.pop());
 stepRunning=false;
}
function syncAutoPlayBtn(){
 var btn=byId('live-demo-autoplay'),lbl=byId('live-autoplay-label');
 if(!btn||!lbl)return;
 btn.classList.toggle('active',autoPlaying);
 lbl.textContent=autoPlaying?'Stop':'Auto-Play';
}
function stopAutoPlay(){
 autoPlaying=false;
 syncAutoPlayBtn();
}
function resolveStepWaiters(ok){
 while(stepDoneWaiters.length){var fn=stepDoneWaiters.shift();fn(ok);}
}

var rawLog='',displayLog='';
function flushTerminal(){
 var out=byId('live-demo-output');
 out.innerHTML=renderTerminalHtml(displayLog);
 out.scrollTop=out.scrollHeight;
}
function appendTerminal(chunk){
 displayLog+=chunk;
 flushTerminal();
}

function resetLive(){
 stopAutoPlay();
 clearReplayTimers();
 resolveStepWaiters(false);
 ptyReady=false;
 replayBannerShown=false;
 rawLog='';displayLog='';
 doneSet={pty:{},process:{},microvm:{}};
 liveNext={pty:1,process:1,microvm:1};
 byId('live-demo-output').innerHTML='';
 setControlsDisabled(false);
 setStatus(idleModeLabel());
 byId('live-demo').querySelectorAll('.ev-chip').forEach(function(x){x.classList.remove('on','denied');});
 updateLiveMode();
}

function inspectLive(value){
 var kind=getKindVal();
 var webId=value.match(/__WEB_IDENTITY_VAL__=([^|\\r\\n]+)\\|(\\d+)/);
 if(webId){byId('live-agent-user').textContent=webId[1].trim();byId('live-agent-session').textContent=webId[2];}
 var agent=value.match(/^AGENT_USER=([^\\n\\r\\\"]+)/m),session=value.match(/^AGENT_SESSION_ID=(\\d+)/m);
 if(agent)byId('live-agent-user').textContent=agent[1].trim();if(session)byId('live-agent-session').textContent=session[1];
 if(kind==='pty'){
  var svc=value.match(/__WEB_SERVICES_VAL__=([^|\\r\\n]+)\\|([^\\r\\n]+)/);
  if(svc){
   byId('live-spooler').textContent='Spooler: '+svc[1].trim();byId('live-spooler').classList.add('on');
   byId('live-w32time').textContent='W32Time: '+svc[2].trim();byId('live-w32time').classList.add('on');
  }
  if(/__WEB_APPROVAL_VAL__=/.test(value)){byId('live-extra-chip').textContent='INC-1042: read-only ✓';byId('live-extra-chip').classList.add('on');}
  if(/__WEB_EVIDENCE_VAL__=written/.test(value)){byId('live-extra-chip').textContent='Evidence: verified ✓';byId('live-extra-chip').classList.add('on');}
 }else if(kind==='process'){
  if(value.includes('STEP 2 COMPLETE')){byId('live-spooler').textContent='Files: ALLOWED ✓';byId('live-spooler').classList.add('on');}
  if(value.includes('STEP 3 COMPLETE')){byId('live-extra-chip').textContent='Secret: DENIED ✕';byId('live-extra-chip').classList.add('denied');}
  if(value.includes('STEP 4 COMPLETE')){byId('live-w32time').textContent='Loopback: ALLOWED ✓';byId('live-w32time').classList.add('on');}
  if(value.includes('STEP 5 COMPLETE')){byId('live-w32time').textContent='Loopback: BLOCKED ✕';byId('live-w32time').classList.remove('on');byId('live-w32time').classList.add('denied');}
 }else if(kind==='microvm'){
  var gk=value.match(/GUEST_KERNEL=([^\\r\\n]+)/);
  if(gk){
   var kshort=gk[1].trim().split('-')[0];
   byId('live-agent-user').textContent=kshort;
   byId('live-spooler').textContent='Kernel: '+kshort+' ✓';byId('live-spooler').classList.add('on');
  }
  var bms=value.match(/MICROVM_BOOT_MS=(\\d+)/);
  if(bms)byId('live-agent-session').textContent=bms[1]+' ms';
  if(value.includes('MICROVM STEP 3 COMPLETE')&&!gk){
   byId('live-spooler').textContent='Python 3.12: OK ✓';byId('live-spooler').classList.add('on');
  }
  if(value.includes('MICROVM STEP 4 COMPLETE')){
   byId('live-w32time').textContent='Escape: BLOCKED ✕';byId('live-w32time').classList.add('denied');
  }
  if(value.includes('MICROVM STEP 5 COMPLETE')){
   byId('live-extra-chip').textContent='Snapshot: CLEAN ✓';byId('live-extra-chip').classList.add('on');
  }
 }
}

function formatDisplayChunk(text){
 return text
  .replace(/Write-Output \\("__WEB_IDENTITY_" \\+ "VAL__=[^"]*"\\)/g,'Write-Output "$env:USERNAME | SessionId=$((Get-Process -Id $PID).SessionId)"')
  .replace(/; Write-Output \\("__WEB_APPROVAL_" \\+ "VAL__=[^"]*"\\)/g,'; "$($request.ticket) | $($approval.scope)"')
  .replace(/; Write-Output \\("__WEB_SERVICES_" \\+ "VAL__=[^"]*"\\)/g,'; "Spooler=$($spooler.Status) | W32Time=$($time.Status)"')
  .replace(/; Write-Output \\("__WEB_EVIDENCE_" \\+ "VAL__=written"\\)/g,'')
  .replace(/__WEB_IDENTITY_VAL__=([^|\\n]+)\\|(\\d+)/g,'$1 | SessionId=$2')
  .replace(/__WEB_APPROVAL_VAL__=([^|\\n]+)\\|([^\\n]+)/g,'$1 | $2')
  .replace(/__WEB_SERVICES_VAL__=([^|\\n]+)\\|([^\\n]+)/g,'Spooler=$1 | W32Time=$2')
  .replace(/__WEB_EVIDENCE_VAL__=written/g,'Saved .\\\\triage-evidence.txt (verified by host)');
}

function applyDemoEvent(data){
 if(replayBannerShown&&data.kind==='step-start'){rawLog='';displayLog='';replayBannerShown=false;}
 if(data.kind==='phase'&&data.text){
  var ptxt=cleanLive(data.text);rawLog+=ptxt;
  appendTerminal(formatDisplayChunk(ptxt));
  if(data.user)byId('live-agent-user').textContent=data.user;
  ptyReady=true;syncComposerState();
 }else if(data.kind==='output'){
  var ctxt=cleanLive(data.text);rawLog+=ctxt;
  appendTerminal(formatDisplayChunk(ctxt));inspectLive(rawLog);
 }else if(data.kind==='identity'){
  byId('live-agent-user').textContent=data.user;byId('live-agent-session').textContent=data.sessionId;
 }else if(data.kind==='approval'){
  byId('live-extra-chip').textContent='INC-1042: read-only ✓';byId('live-extra-chip').classList.add('on');
 }else if(data.kind==='services'){
  byId('live-spooler').textContent='Spooler: '+data.spooler;byId('live-spooler').classList.add('on');
  byId('live-w32time').textContent='W32Time: '+data.w32time;byId('live-w32time').classList.add('on');
 }else if(data.kind==='evidence'){
  byId('live-extra-chip').textContent='Evidence: verified ✓';byId('live-extra-chip').classList.add('on');
 }else if(data.kind==='step-start'){
  stepRunning=true;
  setStatus('Running Step '+data.step+'…','running');
  setControlsDisabled(true);syncComposerState();
  appendTerminal((displayLog?'\\n':'')+'──▶ [Step '+data.step+'] '+STEP_GUIDES[data.demo][data.step-1].label+'\\n');
 }else if(data.kind==='step-done'){
  stepRunning=false;
  var demo=data.demo,step=Number(data.step),defs=STEP_GUIDES[demo];
  doneSet[demo][step]=true;
  if(demo==='pty'){if(step===1)ptyReady=true;if(step===6)ptyReady=false;}
  liveNext[demo]=step>=defs.length?1:step+1;
  setStepVal(step);
  setStatus(step===defs.length?'All Verified ✓':'Step '+step+' ✓','ok');
  setControlsDisabled(false);
  syncComposerState();syncStepSelection(false);
  resolveStepWaiters(true);
 }else if(data.kind==='step-error'){
  stepRunning=false;
  setStatus('Error','err');
  appendTerminal('\\n[Error] '+data.error+'\\n');
  setControlsDisabled(false);
  syncComposerState();
  resolveStepWaiters(false);
 }
}

function initReplayMode(){
 replayMode=true;
 if(window.RECORDED_DEMO&&window.RECORDED_DEMO.hostMeta){
  byId('live-host-user').textContent=window.RECORDED_DEMO.hostMeta.username;
  byId('live-host-session').textContent=window.RECORDED_DEMO.hostMeta.sessionId;
 }
 setStatus(idleModeLabel());
 if(!displayLog){
  replayBannerShown=true;
  appendTerminal('# Select any step or click "Run Step 1" / "Auto-Play" — Policy is blue, Pass is green, Blocked is red.');
 }
 syncComposerState();
}

function expandReplayItems(items){
 var expanded=[];
 (items||[]).forEach(function(item){
  var ev=item.event;
  if(ev.kind==='output'&&typeof ev.text==='string'){
   var nl=ev.text.indexOf('\\n');
   if(nl>0&&nl<ev.text.length-1){
    expanded.push({delayMs:Math.max(95,item.delayMs||0),event:{kind:'output',text:ev.text.slice(0,nl+1)}});
    expanded.push({delayMs:190,event:{kind:'output',text:ev.text.slice(nl+1)}});
    return;
   }
  }
  var d=ev.kind==='step-start'?10:(ev.kind==='step-done'?110:Math.max(105,item.delayMs||0));
  expanded.push({delayMs:d,event:ev});
 });
 return expanded;
}

function hydratePriorPtyState(targetStep){
 if(!window.RECORDED_DEMO||!window.RECORDED_DEMO.steps||!window.RECORDED_DEMO.steps.pty)return;
 for(var s=1;s<targetStep;s++){
  if(doneSet.pty[s])continue;
  var list=window.RECORDED_DEMO.steps.pty[String(s)]||[];
  list.forEach(function(item){
   var ev=item.event;
   if(ev.kind==='phase'){if(ev.user)byId('live-agent-user').textContent=ev.user;ptyReady=true;}
   else if(ev.kind==='identity'){byId('live-agent-user').textContent=ev.user;byId('live-agent-session').textContent=ev.sessionId;}
   else if(ev.kind==='approval'){byId('live-extra-chip').textContent='INC-1042: read-only ✓';byId('live-extra-chip').classList.add('on');}
   else if(ev.kind==='services'){
    byId('live-spooler').textContent='Spooler: '+ev.spooler;byId('live-spooler').classList.add('on');
    byId('live-w32time').textContent='W32Time: '+ev.w32time;byId('live-w32time').classList.add('on');
   }
  });
 }
}

function playRecordedStep(kind,step){
 if(!window.RECORDED_DEMO||!window.RECORDED_DEMO.steps||!window.RECORDED_DEMO.steps[kind]){
  setStatus('No Recording','err');return Promise.resolve(false);
 }
 if(kind==='pty'&&step===1&&doneSet.pty[6]){
  doneSet.pty={};
  byId('live-demo').querySelectorAll('.ev-chip').forEach(function(x){x.classList.remove('on','denied');});
 }
 if(kind==='pty'&&step>1)hydratePriorPtyState(step);
 var raw=window.RECORDED_DEMO.steps[kind][String(step)];
 if(!raw||!raw.length){setStatus('Missing Step','err');return Promise.resolve(false);}
 var seq=expandReplayItems(raw),elapsed=0;
 return new Promise(function(resolve){
  stepDoneWaiters.push(resolve);
  seq.forEach(function(item){
   elapsed+=item.delayMs;
   var tid=setTimeout(function(){applyDemoEvent(item.event);},elapsed);
   replayTimers.push(tid);
  });
 });
}

function closeLiveDemo(){
 closeAllSelects();
 stopAutoPlay();
 clearReplayTimers();
 resolveStepWaiters(false);
 if(liveOpen&&!replayMode)fetch('/api/cancel',{method:'POST',headers:{'X-MXC-Demo':'1'}}).catch(function(){});
 if(liveSource){liveSource.close();liveSource=null;}
 ptyReady=false;
 byId('live-demo').hidden=true;liveOpen=false;
}

async function connectLive(){
 if(!isLocalDemoHost()){initReplayMode();return;}
 try{
  var meta=await fetch('/api/meta').then(function(r){if(!r.ok)throw new Error('Local demo metadata unavailable');return r.json();});
  replayMode=false;
  setStatus(idleModeLabel());
  byId('live-host-user').textContent=meta.username;byId('live-host-session').textContent=meta.sessionId;
  syncComposerState();
  if(liveSource)liveSource.close();
  liveSource=new EventSource('/api/events');
  liveSource.onmessage=function(event){applyDemoEvent(JSON.parse(event.data));};
 }catch(_error){
  initReplayMode();
 }
}

async function openLiveDemo(preferredKind,preferredStep){
 if(deck.closeNotes)deck.closeNotes();
 byId('live-demo').hidden=false;liveOpen=true;
 replayMode=!isLocalDemoHost();
 if(preferredKind)setKindVal(preferredKind);
 resetLive();
 if(preferredKind){setKindVal(preferredKind);updateLiveMode();}
 if(preferredStep){setStepVal(preferredStep);syncStepSelection();}
 if(replayMode){initReplayMode();return;}
 await connectLive();
}

async function runSingleStep(kind,step){
 setStepVal(step);syncStepSelection();
 if(replayMode){return await playRecordedStep(kind,step);}
 try{
  var waitDone=new Promise(function(resolve){stepDoneWaiters.push(resolve);});
  var response=await fetch('/api/run-step?demo='+encodeURIComponent(kind)+'&step='+step,{method:'POST',headers:{'X-MXC-Demo':'1'}});
  if(!response.ok){
   var payload=await response.json().catch(function(){return {error:'Step request rejected'};});
   resolveStepWaiters(false);
   throw new Error(payload.error||'Step request failed');
  }
  return await waitDone;
 }catch(error){
  setStatus('Blocked','err');
  appendTerminal('\\n[Error] '+(error.message||String(error))+'\\n');
  return false;
 }
}

async function runSelectedLiveStep(){
 if(stepRunning)return;
 stopAutoPlay();
 var target=Number(byId('live-demo-run').dataset.targetStep)||getStepVal();
 await runSingleStep(getKindVal(),target);
}

async function toggleAutoPlay(){
 if(autoPlaying){stopAutoPlay();return;}
 if(stepRunning)return;
 var kind=getKindVal(),total=STEP_GUIDES[kind].length;
 var allDone=true;
 for(var k=1;k<=total;k++){if(!doneSet[kind][k]){allDone=false;break;}}
 if(allDone||(!replayMode&&kind==='pty'&&!ptyReady&&getStepVal()>1)){
  if(!replayMode)await fetch('/api/cancel',{method:'POST',headers:{'X-MXC-Demo':'1'}}).catch(function(){});
  resetLive();setKindVal(kind);updateLiveMode();
  if(replayMode)initReplayMode();
 }
 autoPlaying=true;syncAutoPlayBtn();
 var start=getStepVal();
 if(kind==='pty'&&!ptyReady)start=1;
 for(var s=start;s<=total;s++){
  if(!autoPlaying)break;
  var ok=await runSingleStep(kind,s);
  if(!ok||!autoPlaying)break;
  if(s<total){
   await new Promise(function(r){var t=setTimeout(r,680);replayTimers.push(t);});
  }
 }
 stopAutoPlay();
}

async function switchScenario(newKind){
 if(getKindVal()===newKind)return;
 stopAutoPlay();clearReplayTimers();resolveStepWaiters(false);
 setKindVal(newKind);
 if(liveOpen&&!replayMode)await fetch('/api/cancel',{method:'POST',headers:{'X-MXC-Demo':'1'}}).catch(function(){});
 resetLive();
 setKindVal(newKind);
 updateLiveMode();
 if(!replayMode){
  var meta=await fetch('/api/meta').then(function(r){return r.json();}).catch(function(){return null;});
  if(meta){byId('live-host-user').textContent=meta.username;byId('live-host-session').textContent=meta.sessionId;}
 }else{initReplayMode();}
}

setupCustomSelect('cs-kind',function(val){
 if(!byId('cs-kind-btn').disabled)switchScenario(val);
});
setupCustomSelect('cs-step',function(val){
 if(!byId('cs-step-btn').disabled){stopAutoPlay();setStepVal(val);syncStepSelection(true);}
});
byId('live-demo-run').addEventListener('click',runSelectedLiveStep);
byId('live-demo-autoplay').addEventListener('click',toggleAutoPlay);
byId('live-demo-reset').addEventListener('click',function(){
 var chosen=getKindVal();
 if(!replayMode)fetch('/api/cancel',{method:'POST',headers:{'X-MXC-Demo':'1'}}).catch(function(){});
 resetLive();setKindVal(chosen);updateLiveMode();
 if(!replayMode){fetch('/api/meta').then(function(r){return r.json();}).then(function(m){byId('live-host-user').textContent=m.username;byId('live-host-session').textContent=m.sessionId;}).catch(function(){});}
 else{initReplayMode();}
});
byId('live-pty-form').addEventListener('submit',async function(ev){
 ev.preventDefault();
 var inp=byId('live-pty-input'),cmd=inp.value.trim();
 if(!cmd||!ptyReady||stepRunning||replayMode)return;
 inp.value='';
 await fetch('/api/pty-input',{method:'POST',headers:{'X-MXC-Demo':'1','Content-Type':'text/plain;charset=utf-8'},body:cmd}).catch(function(){});
});
document.querySelectorAll('.live-demo-trigger').forEach(function(button){
 button.addEventListener('click',function(event){
  event.stopPropagation();
  openLiveDemo(button.dataset.demo||'pty',Number(button.dataset.step||1));
 });
});
deck.openStudio=openLiveDemo;
byId('live-demo-close').addEventListener('click',closeLiveDemo);
})();
"""

kit.install(globals())

if __name__ == '__main__':
    kit.main(build, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
