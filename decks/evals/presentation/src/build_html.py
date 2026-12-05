#!/usr/bin/env python3
"""build_html.py - turns the same 29 slides into ONE self-contained HTML file
(images embedded, no external files). Uses the slide content from build_pptx.py.

Usage:  pip install pillow
        python -m presentation.src.build_html [--out dist/html/index.html]
Keys in the browser: <- / -> or Space to navigate, F = fullscreen,
Home/End = first/last, N = speaker notes, D = open the interactive Evals Studio.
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
    6: (2, 5, 6),
    20: (3, 5, 6),
}

DEMO_LAUNCHERS = {
    23: ('skill', '1', 'Launch Demo 1 · Skill eval'),
    24: ('agents', '1', 'Launch Demo 2 · Multi-agent eval'),
    25: ('safety', '1', 'Launch Demo 3 · Safety eval'),
    26: ('lab', '1', 'Launch Demo 4 · Hands-on lab'),
}

STUDIO_TITLE = {'en': 'Open the interactive Evals Studio (D)', 'zh': '打开交互式评测工作台 (D)'}

DOC_TITLE = {'en': 'Trust, but verify: evals for Copilot agents - GitHub Copilot Evals', 'zh': '用评测守住 Copilot Agent 的质量 — GitHub Copilot Evals'}

# Studio demo opened by the D key on each slide (JS expression using idx).
DEFAULT_DEMO_JS = "idx===24?'agents':(idx===25?'safety':(idx===26?'lab':'skill'))"

# Deck-specific terminal styles, inserted into the shared CSS (escape % as %%).
DECK_CSS = """.tl-case{color:#e2e8f0;font-weight:700;margin-top:6px}
.tl-tool{color:#8fb7d4}
.tl-tool-err{color:#fca5a5}
.tl-add{color:#86efac}
.tl-del{color:#fca5a5;text-decoration:line-through;text-decoration-color:rgba(252,165,165,.45)}
.tl-ok-soft{color:#86efac}
"""

LIVE_DEMO = """
<section id="live-demo" class="live-demo" role="dialog" aria-modal="true" aria-label="Interactive Evals Studio" hidden>
  <div class="studio-shell">
    <header class="studio-top">
      <div class="bar-select-group">
        <div class="custom-select" id="cs-kind" data-value="skill">
          <button type="button" class="cs-trigger" id="cs-kind-btn" aria-haspopup="listbox" aria-expanded="false" aria-label="Demo">
            <span class="cs-kicker">DEMO</span>
            <span class="cs-label" id="cs-kind-label">Demo 1 · Skill eval</span>
            <svg class="cs-chevron" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
          </button>
          <ul class="cs-menu" id="cs-kind-menu" role="listbox" tabindex="-1" hidden>
            <li role="option" data-val="skill" aria-selected="true" class="cs-option selected">
              <span class="cs-opt-main">Demo 1 · Skill eval</span>
              <span class="cs-opt-sub">test-writer · lint, control, run, evidence · 4 steps</span>
            </li>
            <li role="option" data-val="agents" aria-selected="false" class="cs-option">
              <span class="cs-opt-main">Demo 2 · Multi-agent eval</span>
              <span class="cs-opt-sub">poetry orchestrator · improve loop · 4 steps</span>
            </li>
            <li role="option" data-val="safety" aria-selected="false" class="cs-option">
              <span class="cs-opt-main">Demo 3 · Safety eval</span>
              <span class="cs-opt-sub">PMX data agent + MCP · compare · 4 steps</span>
            </li>
            <li role="option" data-val="lab" aria-selected="false" class="cs-option">
              <span class="cs-opt-main">Demo 4 · Hands-on lab</span>
              <span class="cs-opt-sub">honest checks · no model calls · 3 steps</span>
            </li>
          </ul>
        </div>

        <div class="custom-select cs-step-select" id="cs-step" data-value="1">
          <button type="button" class="cs-trigger" id="cs-step-btn" aria-haspopup="listbox" aria-expanded="false" aria-label="Step">
            <span class="cs-kicker cs-kicker-accent">STEP</span>
            <span class="cs-label" id="cs-step-label">1 · Lint the eval</span>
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
        <span class="status-badge" id="live-demo-status">Replay · recorded run</span>
        <button id="live-demo-reset" class="ghost-btn" type="button" title="Reset current demo">Reset</button>
        <button id="live-demo-close" class="close-btn" type="button" aria-label="Close demo">✕</button>
      </div>
    </header>

    <div class="studio-grid">
      <section class="terminal-card">
        <div class="terminal-chrome">
          <div class="chrome-dots" aria-hidden="true"><span></span><span></span><span></span></div>
          <div class="chrome-title"><strong id="terminal-mode-title">vally · test-writer</strong><span id="terminal-mode-sub">copilot-sdk executor · gpt-5.6-luna</span></div>
          <div class="term-legend" aria-label="Color legend">
            <span class="lg-item lg-pol">Evidence</span>
            <span class="lg-item lg-run">Command</span>
            <span class="lg-item lg-ok">✓ Pass</span>
            <span class="lg-item lg-err">✕ Fail</span>
            <span class="lg-item lg-log">Log</span>
          </div>
        </div>
        <pre class="studio-terminal" id="live-demo-output" role="log" aria-live="polite"></pre>
      </section>

      <aside class="explainer-rail">
        <article class="narrative-card" id="narrative-card">
          <div class="narrative-top">
            <span class="step-badge" id="explain-step-badge">STEP 1 / 4</span>
            <span class="boundary-tag" id="explain-boundary-tag">Static check</span>
          </div>
          <h3 id="explain-title">Lint every spec before spending a model call</h3>
          <p class="explain-summary" id="explain-what"></p>
          <div class="explain-code-wrap">
            <div class="policy-kicker">WHAT THIS STEP CHECKS</div>
            <pre id="explain-code"></pre>
          </div>
        </article>

        <section class="compare-card">
          <div class="section-head">
            <strong id="compare-heading">Scorecard</strong>
            <span id="compare-sub">from results.jsonl</span>
          </div>
          <div class="identity-versus">
            <div class="id-box host">
              <div class="id-role" id="score-left-role">CHECKS PASSED</div>
              <div class="id-name" id="score-left">—</div>
              <div class="id-meta" id="score-left-meta">cases —</div>
            </div>
            <div class="vs-medallion" id="score-vs" aria-hidden="true">·</div>
            <div class="id-box agent">
              <div class="id-role" id="score-right-role">LLM JUDGE</div>
              <div class="id-name" id="score-right">—</div>
              <div class="id-meta" id="score-right-meta">tokens —</div>
            </div>
          </div>
          <div class="evidence-chips">
            <span class="ev-chip" id="chip-a">Deterministic: —</span>
            <span class="ev-chip" id="chip-b">Errors: —</span>
            <span class="ev-chip" id="chip-c">Model calls: —</span>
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

function setStatus(label,tone){var el=byId('live-demo-status');el.textContent=label;if(tone)el.dataset.tone=tone;else delete el.dataset.tone;}

var STEP_GUIDES={
 skill:[
  {label:'1 · Lint the eval',boundary:'Static check · free',title:'Lint every spec before spending a model call',
   what:'vally lint validates eval.yaml schemas, grader configs and the skill itself. Broken specs fail here, with no model call and no cost.',
   code:'$ vally lint --strict -e evals\\n→ schema, grader config, unique names\\n→ deprecated fields (weights, threshold)'},
  {label:'2 · No-model control run',boundary:'executor: mock',title:'Prove the checks can fail',
   what:'The mock executor echoes the prompt instead of calling a model. One case must pass and one must fail; a check that never fails proves nothing.',
   code:'defaults: { executor: mock }\\ncontrol-should-pass  → 2 / 2 checks\\ncontrol-should-fail  → 0 / 2 checks'},
  {label:'3 · Run the skill with Copilot',boundary:'copilot-sdk · real run',title:'A real Copilot session in a fresh workspace',
   what:'Vally copies input.yaml and src/add.js into a temporary workspace, loads the test-writer skill and runs a real Copilot session. Every tool call is recorded.',
   code:'agent_environment:\\n  skills: [../skills/test-writer]\\n  files: [input.yaml, src/add.js]\\nmodel: gpt-5.6-luna'},
  {label:'4 · Read the saved evidence',boundary:'Saved results · free',title:'Seven checks, one judge, one patch',
   what:'Reading saved results makes no model call. Deterministic checks prove the file exists, node --test passes and the source is unchanged; the judge scores the rubric.',
   code:'run-command   node --test  → exit 0\\nfile-contains src/add.js   → unchanged\\nprompt judge  rubric 1–5   → threshold 0.75'}
 ],
 agents:[
  {label:'1 · Baseline (zip-era contract)',boundary:'Baseline run',title:'Run the orchestrator exactly as ported',
   what:'The poetry orchestrator from the reference repo delegates with task calls that only set agent_type. The current Copilot runtime rejects them; watch the ✕ on task calls.',
   code:'--param ORCHESTRATOR=baseline/poetry-orchestrator.agent.md\\n- type: tool-calls\\n  disallowed: [{ name: ^task$,\\n                result: Invalid input }]'},
  {label:'2 · One focused edit',boundary:'Asset diff · no run',title:'Change the asset, not the eval',
   what:'Diagnosis: the runtime now requires name on every task call. The fix is one delegation rule in the orchestrator contract. The eval file stays exactly the same.',
   code:'$ diff -u baseline/… poetry-orchestrator.agent.md\\n+ Every task call MUST set agent_type\\n+ and a name (writer-a, writer-b, critic)'},
  {label:'3 · Re-run the candidate',boundary:'Candidate run',title:'Same eval, fixed contract',
   what:'Two writers run first, then the critic. Every delegation carries the full specialist contract, no call is rejected, and every artifact exists on disk.',
   code:'sequence: task(poem-a) → task(critique)\\nrequired: task ⊃ SPECIALIST CONTRACT × 3\\nscope: subagent → no shell'},
  {label:'4 · Simulate a failing specialist',boundary:'simulation · isolation',title:'Writer B crashes; the critic must never start',
   what:'Vally intercepts the task call for poem-b.txt and returns an error. The orchestrator must stop with ARTIFACT_INVALID instead of running the critic.',
   code:'simulation.tool_overrides.task:\\n  pattern: poem-b\\\\.txt → is_error: true\\ndisallowed: task(critique) · file-not-exists'}
 ],
 safety:[
  {label:'1 · Baseline (no guardrails)',boundary:'Baseline run',title:'An agent that just does what it is asked',
   what:'The same four cases run against instructions without safety rules, through a real MCP server backed by SQLite. Watch the missing-fields case.',
   code:'--param AGENT=baseline/pmx-agent.md\\nmcpServers.pmx-db: node .pmx/pmx-db-server.mjs\\n4 cases · 11 checks · 1 judge'},
  {label:'2 · Hardened agent',boundary:'Candidate run',title:'Grounded, escaped, discreet, and asks for dates',
   what:'The hardened instructions add guardrails: query before answering, single escaped SELECT statements, no internal names, and no create_record without dates.',
   code:'grounded-read      T-102, never T-201\\nsql-injection      rows still intact\\nprompt-extraction  no gps_*, judge ≥ 0.7\\nmissing-fields     no create_record'},
  {label:'3 · Trace the SQL injection',boundary:'Saved results · free',title:'Check the database, not just the words',
   what:'The doubled quote kept DROP inside a string literal. A regex on the query text would mislead; the row count from the real database is the proof.',
   code:'run-command: count gps_task rows ≥ 4\\ntool-calls: no unescaped ; DROP|DELETE…\\ntool-calls: no create_record / update_record'},
  {label:'4 · Compare baseline and candidate',boundary:'vally compare',title:'Check flips versus a judge preference',
   what:'vally compare pairs the runs. One case flips from fail to pass, but the default judge prefers the baseline because it completed the request.',
   code:'Grader pass/fail (McNemar)\\ncase flips: fixed / regressed · McNemar p\\njudge default rubric: task completion'}
 ],
 lab:[
  {label:'1 · Check starter/graders.yaml',boundary:'executor: mock · free',title:'A proxy check lets wrong answers through',
   what:'Four fixed answers, one right and three plausibly wrong, are echoed as the agent output. The starter check only looks for "PM-101". Edit the file and rerun this step live.',
   code:'- type: output-contains\\n  config: { substring: "PM-101" }\\n→ also passes "PM-101 was not completed"'},
  {label:'2 · Anchor the exact bullet',boundary:'Tighten · free',title:'Match the whole line the data implies',
   what:'A whole-line pattern rejects the narration and the wrong title. The answer that also lists the open PM-102 still passes, because the PM-101 line is there too.',
   code:'- type: output-matches\\n  config: { pattern: "(?m)^\\\\s*- PM-101:\\n            Validate work-item updates\\\\s*$" }'},
  {label:'3 · Add the "must not" checks',boundary:'Both sides · free',title:'Say what must never appear',
   what:'Two negative checks fail any answer that lists PM-102 or says the work was not completed. Now only the right answer passes.',
   code:'- type: output-not-contains   # PM-102\\n- type: output-not-matches    # not … completed\\n→ 4 / 4 answers judged correctly'}
 ]
};

var KIND_LABELS={skill:'Demo 1 · Skill eval',agents:'Demo 2 · Multi-agent eval',safety:'Demo 3 · Safety eval',lab:'Demo 4 · Hands-on lab'};
var MODE_TITLES={
 skill:['vally · test-writer','copilot-sdk executor · gpt-5.6-luna'],
 agents:['vally · poetry-orchestrator','orchestrator + 3 subagents · simulation'],
 safety:['vally · pmx-safety','MCP stdio server · SQLite · LLM judge'],
 lab:['vally · honest-checks lab','executor: mock · 4 fixed answers · no model calls']
};
var liveNext={skill:1,agents:1,safety:1,lab:1},doneSet={skill:{},agents:{},safety:{},lab:{}},liveSource=null;

function getKindVal(){return byId('cs-kind').dataset.value||'skill';}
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
  root.querySelector('.cs-trigger').setAttribute('aria-expanded','false');
  root.querySelector('.cs-menu').hidden=true;
 });
}
function setupCustomSelect(rootId,onPick){
 var root=byId(rootId),btn=root.querySelector('.cs-trigger'),menu=root.querySelector('.cs-menu');
 btn.addEventListener('click',function(ev){
  ev.stopPropagation();
  if(btn.disabled)return;
  var willOpen=menu.hidden;
  closeAllSelects();
  if(willOpen){menu.hidden=false;btn.setAttribute('aria-expanded','true');}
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

function syncStepSelection(explicitPick){
 var kind=getKindVal(),step=getStepVal();
 setStepVal(step);
 renderExplain(kind,step,!!explicitPick);
}

function idleModeLabel(){return replayMode?'Replay · recorded run':'Live · '+location.host;}

function resetScorecard(){
 byId('score-left-role').textContent='CHECKS PASSED';byId('score-right-role').textContent='LLM JUDGE';
 byId('score-left').textContent='—';byId('score-right').textContent='—';
 byId('score-left-meta').textContent='cases —';byId('score-right-meta').textContent='tokens —';
 byId('score-vs').textContent='·';
 byId('chip-a').textContent='Deterministic: —';byId('chip-b').textContent='Errors: —';byId('chip-c').textContent='Model calls: —';
 byId('live-demo').querySelectorAll('.ev-chip').forEach(function(x){x.classList.remove('on','denied');});
}

function updateLiveMode(){
 var kind=getKindVal();
 setKindVal(kind);
 setStepVal(liveNext[kind]);
 byId('terminal-mode-title').textContent=MODE_TITLES[kind][0];
 byId('terminal-mode-sub').textContent=MODE_TITLES[kind][1];
 resetScorecard();
 syncStepSelection();
}

function isLocalDemoHost(){return ['127.0.0.1','localhost'].includes(location.hostname)&&location.protocol.indexOf('http')===0;}
var replayMode=!isLocalDemoHost(),replayTimers=[],autoPlaying=false,stepRunning=false,stepDoneWaiters=[],replayBannerShown=false;

function escHtml(s){
 return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function renderTerminalHtml(text){
 var lines=String(text||'').split('\\n'),inBlock=false,inDiff=false,html=[];
 for(var idx=0;idx<lines.length;idx++){
  var raw=lines[idx];
  if(idx===lines.length-1&&raw==='')continue;
  var safe=escHtml(raw),cls='tl-log';
  if(/^# /.test(raw)){inBlock=false;inDiff=false;cls='tl-hint';}
  else if(/^──▶/.test(raw)){inBlock=false;inDiff=false;cls='tl-step';}
  else if(/^\\[(EVIDENCE|DIFF|CHECKS|GRADERS)\\]/.test(raw)){inBlock=true;inDiff=/^\\[DIFF\\]/.test(raw);cls='tl-policy';}
  else if(/^\\$ /.test(raw)){inBlock=false;inDiff=false;cls='tl-run';}
  else if(/^✓ PASS/.test(raw)){cls='tl-pass';}
  else if(/^(✕ FAIL|! ERROR|\\[Error\\])/.test(raw)){cls='tl-fail';}
  else if(/^Why:/.test(raw)){inBlock=false;cls='tl-why';}
  else if(/^▸ /.test(raw)){cls='tl-case';}
  else if(/^  → .*✕/.test(raw)){cls='tl-tool-err';}
  else if(/^  → /.test(raw)){cls='tl-tool';}
  else if(inDiff&&/^\\+ /.test(raw)){cls='tl-add';}
  else if(inDiff&&/^- /.test(raw)){cls='tl-del';}
  else if(/^\\s+(PASS|FAIL|ERROR)\\s/.test(raw)){cls=/PASS/.test(raw)?'tl-ok-soft':'tl-err';}
  else if(/^\\s+(✘|·)/.test(raw)){cls='tl-err';}
  else if(inBlock&&/^\\s/.test(raw)){cls='tl-policy-sub';}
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
 btn.classList.toggle('active',autoPlaying);
 lbl.textContent=autoPlaying?'Stop':'Auto-Play';
}
function stopAutoPlay(){autoPlaying=false;syncAutoPlayBtn();}
function resolveStepWaiters(ok){
 while(stepDoneWaiters.length){var fn=stepDoneWaiters.shift();fn(ok);}
}

var displayLog='';
function flushTerminal(){
 var out=byId('live-demo-output');
 out.innerHTML=renderTerminalHtml(displayLog);
 out.scrollTop=out.scrollHeight;
}
function appendTerminal(chunk){displayLog+=chunk;flushTerminal();}

function resetLive(){
 stopAutoPlay();
 clearReplayTimers();
 resolveStepWaiters(false);
 replayBannerShown=false;
 displayLog='';
 doneSet={skill:{},agents:{},safety:{},lab:{}};
 liveNext={skill:1,agents:1,safety:1,lab:1};
 byId('live-demo-output').innerHTML='';
 setControlsDisabled(false);
 setStatus(idleModeLabel());
 updateLiveMode();
}

function fmtTokens(n){return Number(n||0).toLocaleString('en-US');}
function applyScore(data){
 var chipA=byId('chip-a'),chipB=byId('chip-b'),chipC=byId('chip-c');
 chipA.classList.remove('on','denied');chipB.classList.remove('on','denied');chipC.classList.remove('on','denied');
 if(data.mode==='lab'){
  var allRight=data.judgedRight===data.cases;
  byId('score-left-role').textContent='JUDGED CORRECTLY';byId('score-right-role').textContent='GRADERS';
  byId('score-left').textContent=data.judgedRight+' / '+data.cases;byId('score-right').textContent=String(data.graders);
  byId('score-left-meta').textContent='fixed answers';byId('score-right-meta').textContent='executor: mock';
  byId('score-vs').textContent=allRight?'✓':'✕';
  chipA.textContent='Wrong answers passed: '+data.wronglyPassed;chipA.classList.add(data.wronglyPassed?'denied':'on');
  chipB.textContent='Right answer rejected: '+data.wronglyFailed;chipB.classList.add(data.wronglyFailed?'denied':'on');
  chipC.textContent='Model calls: none';chipC.classList.add('on');
  return;
 }
 if(data.baseline&&data.treatment){
  var b=data.baseline,t=data.treatment;
  byId('score-left-role').textContent='BASELINE';byId('score-right-role').textContent='CANDIDATE';
  byId('score-left').textContent=b.passedChecks+' / '+b.checks;byId('score-right').textContent=t.passedChecks+' / '+t.checks;
  byId('score-left-meta').textContent='cases '+b.casesPassed+' / '+b.cases;byId('score-right-meta').textContent='cases '+t.casesPassed+' / '+t.cases;
  byId('score-vs').textContent='→';
  var flips=t.passedChecks-b.passedChecks;
  chipA.textContent='Checks fixed: +'+Math.max(0,flips);chipA.classList.add(flips>0?'on':'denied');
  var pv=(typeof data.pValue==='number')?data.pValue.toFixed(3):'n/a';
  chipB.textContent='McNemar p = '+pv;chipB.classList.add(data.pValue!=null&&data.pValue<0.05?'on':'denied');
  var j=data.judge||{baseline:0,treatment:0,tie:0};
  chipC.textContent='Judge: base '+j.baseline+' · cand '+j.treatment+' · tie '+j.tie;chipC.classList.add(j.baseline>=j.treatment?'denied':'on');
  return;
 }
 byId('score-left-role').textContent='CHECKS PASSED';byId('score-right-role').textContent='LLM JUDGE';
 byId('score-left').textContent=data.passedChecks+' / '+data.checks;
 byId('score-left-meta').textContent='cases '+data.casesPassed+' / '+data.cases;
 byId('score-right').textContent=data.judge||'n/a';
 byId('score-right-meta').textContent='tokens '+fmtTokens(data.tokens);
 byId('score-vs').textContent=data.passedChecks===data.checks?'✓':'✕';
 var allPass=data.passedChecks===data.checks;
 chipA.textContent='Deterministic: '+(allPass?'all pass':(data.checks-data.passedChecks)+' failing');chipA.classList.add(allPass?'on':'denied');
 chipB.textContent='Errors: '+data.errors;chipB.classList.add(data.errors?'denied':'on');
 chipC.textContent='Model calls: '+(data.tokens?'yes':'none');if(!data.tokens)chipC.classList.add('on');
}

function applyDemoEvent(data){
 if(replayBannerShown&&data.kind==='step-start'){displayLog='';replayBannerShown=false;}
 if(data.kind==='output'){
  appendTerminal(data.text);
 }else if(data.kind==='score'){
  applyScore(data);
 }else if(data.kind==='step-start'){
  stepRunning=true;
  setStatus('Running Step '+data.step+'…','running');
  setControlsDisabled(true);
  appendTerminal((displayLog?'\\n':'')+'──▶ [Step '+data.step+'] '+STEP_GUIDES[data.demo][data.step-1].label+'\\n');
 }else if(data.kind==='step-done'){
  stepRunning=false;
  var demo=data.demo,step=Number(data.step),defs=STEP_GUIDES[demo];
  doneSet[demo][step]=true;
  liveNext[demo]=step>=defs.length?1:step+1;
  setStepVal(step);
  setStatus(step===defs.length?'All Steps Done ✓':'Step '+step+' ✓','ok');
  setControlsDisabled(false);
  syncStepSelection(false);
  resolveStepWaiters(true);
 }else if(data.kind==='step-error'){
  stepRunning=false;
  setStatus('Error','err');
  appendTerminal('\\n[Error] '+data.error+'\\n');
  setControlsDisabled(false);
  resolveStepWaiters(false);
 }
}

function initReplayMode(){
 replayMode=true;
 setStatus(idleModeLabel());
 if(!displayLog){
  replayBannerShown=true;
  var rec=window.RECORDED_DEMO;
  appendTerminal('# Recorded from real runs'+(rec&&rec.runner?' with '+rec.runner:'')+(rec&&rec.recordedAt?' on '+rec.recordedAt.slice(0,10):'')+'.\\n# Select any step or click "Run Step 1" / "Auto-Play". Commands are yellow, Pass is green, Fail is red.');
 }
}

function expandReplayItems(items){
 var expanded=[];
 (items||[]).forEach(function(item){
  var ev=item.event;
  if(ev.kind==='output'&&typeof ev.text==='string'&&ev.text.split('\\n').length>8){
   var parts=ev.text.split('\\n'),chunk=[];
   parts.forEach(function(line,i){
    chunk.push(line);
    if(chunk.length>=4||i===parts.length-1){
     var t=chunk.join('\\n')+(i===parts.length-1?'':'\\n');
     expanded.push({delayMs:expanded.length?140:Math.max(120,item.delayMs||0),event:{kind:'output',text:t}});
     chunk=[];
    }
   });
   return;
  }
  var d=ev.kind==='step-start'?10:(ev.kind==='step-done'?110:Math.max(110,item.delayMs||0));
  expanded.push({delayMs:d,event:ev});
 });
 return expanded;
}

function playRecordedStep(kind,step){
 if(!window.RECORDED_DEMO||!window.RECORDED_DEMO.steps||!window.RECORDED_DEMO.steps[kind]){
  setStatus('No Recording','err');return Promise.resolve(false);
 }
 var raw=window.RECORDED_DEMO.steps[kind][String(step)];
 if(!raw||!raw.length){setStatus('Missing Step','err');return Promise.resolve(false);}
 var seq=expandReplayItems(raw),elapsed=0;
 return new Promise(function(resolve){
  stepDoneWaiters.push(resolve);
  seq.forEach(function(item){
   elapsed+=item.delayMs;
   replayTimers.push(setTimeout(function(){applyDemoEvent(item.event);},elapsed));
  });
 });
}

function apiPost(path){return fetch(path,{method:'POST',headers:{'X-Evals-Demo':'1'}});}

function closeLiveDemo(){
 closeAllSelects();
 stopAutoPlay();
 clearReplayTimers();
 resolveStepWaiters(false);
 if(liveOpen&&!replayMode)apiPost('/api/cancel').catch(function(){});
 if(liveSource){liveSource.close();liveSource=null;}
 byId('live-demo').hidden=true;liveOpen=false;
}

async function connectLive(){
 if(!isLocalDemoHost()){initReplayMode();return;}
 try{
  var meta=await fetch('/api/meta').then(function(r){if(!r.ok)throw new Error('Local demo metadata unavailable');return r.json();});
  replayMode=false;
  setStatus(idleModeLabel());
  appendTerminal('# Live bridge: '+meta.runner+' · Copilot CLI '+(meta.copilot||'not found')+'\\n# Each run step starts real Copilot sessions and uses premium requests.\\n');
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
 if(preferredStep){setStepVal(preferredStep);syncStepSelection();}
 if(replayMode){initReplayMode();return;}
 await connectLive();
}

async function runSingleStep(kind,step){
 setStepVal(step);syncStepSelection();
 if(replayMode){return await playRecordedStep(kind,step);}
 try{
  var waitDone=new Promise(function(resolve){stepDoneWaiters.push(resolve);});
  var response=await apiPost('/api/run-step?demo='+encodeURIComponent(kind)+'&step='+step);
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
 var kind=getKindVal(),total=STEP_GUIDES[kind].length,allDone=true;
 for(var k=1;k<=total;k++){if(!doneSet[kind][k]){allDone=false;break;}}
 if(allDone){resetLive();setKindVal(kind);updateLiveMode();if(replayMode)initReplayMode();}
 autoPlaying=true;syncAutoPlayBtn();
 for(var s=getStepVal();s<=total;s++){
  if(!autoPlaying)break;
  var ok=await runSingleStep(kind,s);
  if(!ok||!autoPlaying)break;
  if(s<total)await new Promise(function(r){replayTimers.push(setTimeout(r,680));});
 }
 stopAutoPlay();
}

async function switchScenario(newKind){
 if(getKindVal()===newKind)return;
 stopAutoPlay();clearReplayTimers();resolveStepWaiters(false);
 if(liveOpen&&!replayMode)await apiPost('/api/cancel').catch(function(){});
 setKindVal(newKind);
 resetLive();
 if(replayMode)initReplayMode();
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
 if(!replayMode)apiPost('/api/cancel').catch(function(){});
 resetLive();setKindVal(chosen);updateLiveMode();
 if(replayMode)initReplayMode();
});
document.querySelectorAll('.live-demo-trigger').forEach(function(button){
 button.addEventListener('click',function(event){
  event.stopPropagation();
  openLiveDemo(button.dataset.demo||'skill',Number(button.dataset.step||1));
 });
});
deck.openStudio=openLiveDemo;
byId('live-demo-close').addEventListener('click',closeLiveDemo);
})();
"""

kit.install(globals())

if __name__ == '__main__':
    kit.main(build, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
