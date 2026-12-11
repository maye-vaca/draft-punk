/* Bounded real-Edge checks of synthetic packets. No third-party Node packages. */
"use strict";
const assert = require("node:assert/strict");
const {spawn} = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {createHash} = require("node:crypto");

const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const hash = text => createHash("sha256").update(text).digest("hex");
function altered(packet, change) {
  const data = JSON.parse(packet.payload); change(data);
  const payload = JSON.stringify(data);
  return {schema_version: 1, payload, sha256: hash(payload)};
}
async function main() {
  const [projectArg, edgeArg] = process.argv.slice(2);
  assert(projectArg, "Pass a generated synthetic project directory");
  const project = path.resolve(projectArg);
  const edge = edgeArg || [
    process.env["ProgramFiles(x86)"], process.env.ProgramFiles
  ].filter(Boolean).map(root => path.join(root, "Microsoft", "Edge", "Application", "msedge.exe"))
    .find(file => fs.existsSync(file));
  assert(edge && fs.existsSync(edge), "Microsoft Edge executable is required for browser qualification");
  const read = relative => JSON.parse(fs.readFileSync(path.join(project, relative), "utf8"));
  const packet1 = read(path.join("revisions", "markup-01", "review-state.json"));
  const packet2 = read(path.join("revisions", "markup-02", "review-state.json"));
  const firstData = JSON.parse(packet1.payload), secondData = JSON.parse(packet2.payload);
  assert.notDeepEqual(firstData.parent.snapshot.brief.revision.open_decisions,
    firstData.candidate.snapshot.brief.revision.open_decisions,
    "Fixture must distinguish baseline and first-revision unresolved notes");
  assert.notDeepEqual(firstData.candidate.snapshot.brief.revision.open_decisions,
    secondData.candidate.snapshot.brief.revision.open_decisions,
    "Fixture must distinguish consecutive revision notes");
  assert.notEqual(firstData.parent.snapshot.brief.deliverable.target,
    firstData.candidate.snapshot.brief.deliverable.target);
  assert.notEqual(firstData.candidate.snapshot.brief.deliverable.target,
    secondData.candidate.snapshot.brief.deliverable.target);
  const handoff = read("handoff-02.json");
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), "architecture-browser-"));
  const child = spawn(edge, ["--headless=new", "--disable-gpu", "--no-first-run",
    "--no-default-browser-check", "--disable-background-networking",
    "--remote-debugging-port=0", "--user-data-dir=" + profile, "about:blank"],
    {stdio: ["ignore", "ignore", "pipe"]});
  let errors = "", socket, id = 0;
  child.stderr.on("data", data => { errors = (errors + data).slice(-6000); });
  const calls = new Map(), exceptions = [], tests = [], networkRequests = [];
  try {
    let port;
    for (let attempt = 0; attempt < 150; attempt++) {
      if (child.exitCode !== null) throw Error("Edge exited: " + errors);
      const activePort = path.join(profile, "DevToolsActivePort");
      if (fs.existsSync(activePort)) {
        port = Number(fs.readFileSync(activePort, "utf8").split("\n")[0]); break;
      }
      await delay(100);
    }
    assert(port, "Edge debug endpoint did not become ready: " + errors);
    const url = pathToFileURL(path.join(project, "revisions", "markup-01", "review.html")).href;
    const target = await (await fetch(`http://127.0.0.1:${port}/json/new?${encodeURIComponent(url)}`,
      {method: "PUT"})).json();
    socket = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
      socket.addEventListener("open", resolve, {once: true});
      socket.addEventListener("error", reject, {once: true});
    });
    socket.addEventListener("message", event => {
      const message = JSON.parse(event.data);
      if (message.id) {
        const request = calls.get(message.id);
        if (request) {
          calls.delete(message.id);
          message.error ? request.reject(Error(JSON.stringify(message.error))) : request.resolve(message.result);
        }
      } else if (message.method === "Runtime.exceptionThrown") exceptions.push(message.params);
      else if(message.method==="Network.requestWillBeSent"&&
        /^https?:/.test(message.params.request.url))networkRequests.push(message.params.request.url);
    });
    const command = (method, params = {}) => new Promise((resolve, reject) => {
      const requestId = ++id;
      const timer = setTimeout(() => { calls.delete(requestId); reject(Error("CDP timeout: " + method)); }, 15000);
      calls.set(requestId, {
        resolve: value => { clearTimeout(timer); resolve(value); },
        reject: error => { clearTimeout(timer); reject(error); }
      });
      socket.send(JSON.stringify({id: requestId, method, params}));
    });
    const evaluate = async expression => {
      const result = await command("Runtime.evaluate", {expression, awaitPromise: true, returnByValue: true});
      assert(!result.exceptionDetails, JSON.stringify(result.exceptionDetails));
      return result.result.value;
    };
    const state = () => evaluate("window.archReview?.getState()");
    const assertBrief = async (descriptor, phase) => {
      const actual = await evaluate(`({
        notes:document.getElementById("notes").textContent,
        deliverable:document.getElementById("deliverable").textContent
      })`);
      assert.deepEqual(actual, {
        notes: "Unresolved: " + descriptor.snapshot.brief.revision.open_decisions.join("; "),
        deliverable: "Next deliverable: " + descriptor.snapshot.brief.deliverable.target
      }, phase + ": review metadata must follow pending candidate, otherwise displayed revision");
    };
    const waitReady = async () => {
      for (let attempt = 0; attempt < 150; attempt++) {
        if ((await state())?.ready &&
            await evaluate("!document.getElementById('apply').disabled || !archReview.getState().pending")) return;
        await delay(100);
      }
      throw Error("Review not ready: " + await evaluate("document.getElementById('message').textContent"));
    };
    const click = async selector => {
      const bounds = await evaluate(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});
        e.scrollIntoView({block:"center"});const r=e.getBoundingClientRect();
        return {x:r.x+r.width/2,y:r.y+r.height/2};})()`);
      await command("Input.dispatchMouseEvent", {type: "mousePressed", ...bounds, button: "left", clickCount: 1});
      await command("Input.dispatchMouseEvent", {type: "mouseReleased", ...bounds, button: "left", clickCount: 1});
      await delay(100);
    };
    const rejects = async packet => {
      const before = await state();
      const result = await evaluate(`archReview.stage(${JSON.stringify(packet)})
        .then(()=>({rejected:false}),e=>({rejected:true,message:e.message}))`);
      assert(result.rejected, "Packet was not rejected");
      const after = await state();
      assert.deepEqual(after.revision, before.revision, "Rejected packet changed displayed revision");
      assert.deepEqual(after.pending, before.pending, "Rejected packet displaced valid pending revision");
    };
    await command("Runtime.enable");
    await command("Network.enable");
    await command("Page.enable");
    await command("Emulation.setDeviceMetricsOverride",
      {width: 1280, height: 900, deviceScaleFactor: 1, mobile: false});
    await waitReady();
    assert.equal((await state()).revision.id, "baseline-01");
    assert.equal((await state()).pending.id, "markup-01");
    assert.equal((await state()).receipt, null);
    await assertBrief(firstData.candidate, "initial pending candidate");
    await rejects(packet2);
    tests.push("direct-parent-only staging; no implicit initial Apply");
    await evaluate(`archReview.getState().revision.id="external-mutation"`);
    assert.equal((await state()).revision.id, "baseline-01");
    const isolated = await evaluate(`(async()=>{
      const packet=${JSON.stringify(packet1)},waiting=archReview.stage(packet);
      packet.payload="changed after staging";
      const result=await waiting;result.revision.id="external-mutation";
      return archReview.getState().pending.id;
    })()`);
    assert.equal(isolated, "markup-01");
    tests.push("staging inputs and returned status cannot mutate internal review state");
    await evaluate(`(()=>{
      const page=document.getElementById("page");page.value=String(Math.min(2,page.options.length));page.dispatchEvent(new Event("change"));
      const zoom=document.getElementById("zoom");zoom.value="400";zoom.dispatchEvent(new Event("change"));
    })()`);
    await delay(150);
    await evaluate(`(()=>{const v=document.getElementById("active-view");v.scrollLeft=123;v.scrollTop=80;})()`);
    await delay(150);
    const retained = (await state()).view;
    assert.equal(retained.page, Math.min(2,firstData.parent.pages.length)); assert.equal(retained.zoom, 400);
    assert.equal(retained.x, 123); assert.equal(retained.y, 80);
    await evaluate("document.getElementById('apply').click()");
    assert.equal((await state()).revision.id, "baseline-01");
    await click("#apply");
    assert.equal((await state()).revision.id, "markup-01");
    assert.deepEqual((await state()).view, retained);
    await assertBrief(firstData.candidate, "first Apply");
    assert.equal(await evaluate("document.getElementById('pending-label').textContent"),
      "Prior reference: baseline-01");
    tests.push("programmatic Apply refused; real control retains page/zoom/pan");
    const staged = await evaluate(`archReview.stageHandoff(${JSON.stringify(handoff)})`);
    assert.equal(staged.status, "pending");
    assert.equal((await state()).revision.id, "markup-01");
    assert.equal((await state()).pending.id, "markup-02");
    await assertBrief(secondData.candidate, "staged child");
    await rejects(packet1);
    await rejects({...packet2, sha256: "0".repeat(64)});
    await rejects(altered(packet2, data => { data.context.source_sha256 = "0".repeat(64); }));
    await rejects(altered(packet2, data => { data.context.coordination_sha256 = "0".repeat(64); }));
    await rejects(altered(packet2, data => { data.parent_packet_sha256 = "0".repeat(64); }));
    await rejects(altered(packet2, data => { data.candidate.snapshot.identity.brief_sha256 = "0".repeat(64); }));
    await rejects(altered(packet2, data => { data.candidate.pages[0].png_base64 = data.parent.pages[0].png_base64; }));
    await rejects(altered(packet2, data => { data.checks.pages[0].outside_mask_changed_pixels = 1; }));
    await rejects(altered(packet2, data => { data.candidate.pages[0].crop_box_pt[2] += 1; }));
    if(firstData.context.source_format==="bounded-nts-svg"){
      await rejects(altered(packet2, data => { data.checks.svg.source_sha256 = "0".repeat(64); }));
      await rejects(altered(packet2, data => { data.context.rendered_baseline_sha256 = "0".repeat(64); }));
      assert.match(await evaluate("document.getElementById('method').textContent"), /Bounded NTS SVG/);
      tests.push("authoritative SVG and rendered baseline remain bound to pending review");
    }
    tests.push("stale/source/contract/parent/brief/image/mask/page-geometry packet rejection");
    await evaluate(`document.getElementById("active-view").dispatchEvent(
      new PointerEvent("pointerdown",{pointerId:77,bubbles:true}))`);
    assert.equal(await evaluate("document.getElementById('apply').disabled"), true);
    await click("#apply");
    assert.equal((await state()).revision.id, "markup-01");
    await evaluate(`window.dispatchEvent(new PointerEvent("pointerup",{pointerId:77}))`);
    await delay(100);
    assert.equal(await evaluate("document.getElementById('apply').disabled"), false);
    tests.push("Apply deferred during drawing pointer interaction");
    await evaluate(`window.originalSetItem=Storage.prototype.setItem;
      Storage.prototype.setItem=function(){throw Error("synthetic quota failure")}`);
    await click("#apply");
    assert.equal((await state()).revision.id, "markup-01");
    assert.equal((await state()).pending.id, "markup-02");
    await assertBrief(secondData.candidate, "failed Apply rollback");
    assert.match(await evaluate("document.getElementById('message').textContent"), /NOT committed/);
    await evaluate("Storage.prototype.setItem=window.originalSetItem");
    tests.push("persistence failure does not accept or discard pending review");
    await click("#apply");
    assert.equal((await state()).revision.id, "markup-02");
    assert.deepEqual((await state()).view, retained);
    assert.equal((await state()).receipt.packet_sha256, packet2.sha256);
    assert.equal((await state()).receipt.kind, "architecture.offline-review-apply");
    await assertBrief(secondData.candidate, "second Apply");
    assert.equal(await evaluate("document.getElementById('pending-label').textContent"),
      "Prior reference: markup-01");
    await command("Page.reload");
    await waitReady();
    assert.equal((await state()).revision.id, "markup-02");
    assert.equal((await state()).pending, undefined);
    assert.deepEqual((await state()).view, retained);
    await assertBrief(secondData.candidate, "restored applied revision");
    tests.push("unresolved notes and deliverable follow pending/current revision through Apply, rollback and reload");
    await rejects(packet1); await rejects(packet2);
    tests.push("reload retains offline selection and view; older embedded packet cannot roll back");
    assert.equal(await evaluate("typeof archReview.apply"), "undefined");
    assert.equal(await evaluate("document.querySelectorAll('img').length"), 2);
    assert(await evaluate("[...document.images].every(i=>i.complete&&i.naturalWidth>0)"));
    await command("Page.navigate", {url:pathToFileURL(
      path.join(path.dirname(project), "four-interpretations.html")).href});
    for(let attempt=0;attempt<50;attempt++){
      if(await evaluate("document.title==='Interpretation checkpoint'"))break;
      await delay(50);
    }
    const headings=await evaluate("[...document.querySelectorAll('h2')].map(e=>e.textContent)");
    for(const letter of "ABCD"){
      assert.equal(headings.filter(text=>text.startsWith(letter+":")).length,1);
    }
    assert(!headings.some(text=>/^[AB]: [CD]:/.test(text)));
    tests.push("all four datum/endpoint choices are pictured with unique matching A/B/C/D labels");
    await command("Page.navigate", {url:pathToFileURL(
      path.join(path.dirname(project), "long-title-interpretations.html")).href});
    for(let attempt=0;attempt<50;attempt++){
      if(await evaluate("document.title==='Interpretation checkpoint'"))break;
      await delay(50);
    }
    for(const width of [1280,375]){
      await command("Emulation.setDeviceMetricsOverride",
        {width,height:900,deviceScaleFactor:1,mobile:false});
      await delay(100);
      const layout=await evaluate(`({
        panels:[...document.querySelectorAll("main section")].map(s=>{
          const h=s.querySelector("h2"),svg=s.querySelector("svg"),
          a=h.getBoundingClientRect(),b=svg.getBoundingClientRect();
          return {heading:h.textContent,scroll:h.scrollHeight,height:h.clientHeight,
            headingBottom:a.bottom,svgTop:b.top,svgRight:b.right,svgWidth:b.width};}),
        viewport:innerWidth,label:document.querySelector("main+h2").textContent
      })`);
      assert.equal(layout.panels.length,4);
      assert.equal(layout.label,"Fixed in all alternatives");
      for(const panel of layout.panels){
        assert(panel.heading.length>120,"Fixture must exercise multi-line support titles");
        assert(panel.scroll<=panel.height+1,"Long heading clipped: "+panel.heading);
        assert(panel.headingBottom<=panel.svgTop+1,"Heading overlaps drawing");
        assert(panel.svgWidth>100&&panel.svgRight<=layout.viewport,"Drawing overflows viewport");
      }
      if(width===1280){
        assert.equal(layout.panels[0].svgTop,layout.panels[1].svgTop);
        assert.equal(layout.panels[2].svgTop,layout.panels[3].svgTop);
      }
    }
    tests.push("long four-option headings fit and align drawings at desktop and narrow widths");
    const workspacePage=path.join(project,"workspace.html");
    if(fs.existsSync(workspacePage)){
      await command("Emulation.setDeviceMetricsOverride",
        {width:1280,height:1000,deviceScaleFactor:1,mobile:false});
      await command("Page.navigate",{url:pathToFileURL(workspacePage).href});
      for(let attempt=0;attempt<100;attempt++){
        if(await evaluate("Boolean(window.draftPunkWorkspace)"))break;
        await delay(50);
      }
      const workspaceState=()=>evaluate("draftPunkWorkspace.getState()");
      assert.equal((await workspaceState()).dirty,false);
      assert.equal(await evaluate("document.querySelectorAll('#studies .option').length"),4);
      assert.match(await evaluate("document.body.textContent"),/not overall code compliance/);
      for(const zoom of [25,100,400]){
        await evaluate(`(()=>{const e=document.getElementById("zoom");e.value=${zoom};
          e.dispatchEvent(new Event("change"));document.getElementById("viewport").scrollLeft=0;
          document.getElementById("viewport").scrollTop=0;document.getElementById("sheet").scrollIntoView();})()`);
        await delay(50);
        const bounds=await evaluate(`(()=>{const r=document.getElementById("sheet").getBoundingClientRect();
          return {x:r.x,y:r.y};})()`);
        const first={x:bounds.x+24*zoom/100,y:bounds.y+30*zoom/100};
        const last={x:bounds.x+80*zoom/100,y:bounds.y+80*zoom/100};
        await command("Input.dispatchMouseEvent",{type:"mousePressed",...first,button:"left",clickCount:1});
        await command("Input.dispatchMouseEvent",{type:"mouseMoved",...last,button:"left",buttons:1});
        await command("Input.dispatchMouseEvent",{type:"mouseReleased",...last,button:"left",clickCount:1});
        const rect=await evaluate("document.getElementById('rect').value.split(',').map(Number)");
        const height=firstData.parent.pages[0].crop_box_pt[3]-firstData.parent.pages[0].crop_box_pt[1];
        const expected=[24,height-80,80,height-30];
        assert.equal(rect.length,4,"Pointer did not select a paper rectangle");
        rect.forEach((value,i)=>assert(Math.abs(value-expected[i])<=1,
          "Paper anchor drift at "+zoom+"%: "+JSON.stringify(rect)));
      }
      tests.push("workspace pointer anchors preserve lower-left paper frame at 25/100/400% zoom");
      await evaluate(`(()=>{
        document.querySelector("#inspect-text").closest("details").open=true;
        document.getElementById("rect").value="15,190,140,215";
      })()`);
      await click("#inspect-text");
      assert.match(await evaluate("document.getElementById('text-results').textContent"),
        /EXISTING WALL \/ KEEP/);
      assert.equal((await workspaceState()).dirty,false,"Inspecting text must not change workspace state");
      const beforeExtraction=await workspaceState();
      await click("#text-results button:nth-of-type(2)");
      const extractedState=await workspaceState();
      const extractedEvidence=extractedState.bundle.state.evidence.at(-1);
      assert.equal(extractedEvidence.excerpt,"EXISTING WALL / KEEP");
      assert.equal(extractedEvidence.method,"pdf-text");
      assert.equal(extractedEvidence.anchor.frame,"crop-lower-left-pt");
      assert(extractedEvidence.anchor.rect_pt[0]>=22&&extractedEvidence.anchor.rect_pt[0]<24);
      assert.deepEqual(extractedState.bundle.state.facts,beforeExtraction.bundle.state.facts,
        "Retaining text must neither propose nor confirm a fact");
      assert.match(extractedEvidence.source,/Unverified PDF text layer; editing base/);
      assert.match(await evaluate("document.getElementById('message').textContent"),/No fact was proposed or confirmed/);
      await evaluate(`document.getElementById("rect").value="0,0,10,10"`);
      await click("#inspect-text");
      assert.match(await evaluate("document.getElementById('text-results').textContent"),
        /absence of extraction does not mean absence of a note/);
      tests.push("selectable PDF excerpts retain CropBox anchors as unverified evidence without confirming facts; empty crops retain manual path");
      await evaluate(`(()=>{
        for(const [id,value] of Object.entries({"evidence-id":"unsafe-text-test",
          "excerpt":"<script>window.injected=true</script>","evidence-source":"Synthetic browser input"}))
          document.getElementById(id).value=value;
      })()`);
      await click("#add-evidence");
      assert.equal((await workspaceState()).bundle.state.evidence.length,3);
      assert.equal((await workspaceState()).dirty,true);
      assert.equal(await evaluate("window.injected"),undefined);
      assert.match(await evaluate("document.getElementById('save-state').textContent"),/UNSAVED/);
      await evaluate(`(()=>{document.getElementById("value").value="45";
        document.getElementById("fact-source").value="Synthetic corrected client instruction";})()`);
      await click("#propose-fact");
      assert.equal((await workspaceState()).bundle.state.facts[0].disposition,"proposed");
      await click("#facts button");
      assert.equal((await workspaceState()).bundle.state.facts[0].fact.value,45);
      assert.equal((await workspaceState()).bundle.state.facts[0].disposition,"confirmed");
      await evaluate(`(()=>{document.getElementById("issue-id").value="browser-question";
        document.getElementById("question").value="Confirm test datum";
        document.getElementById("blocking").checked=true;})()`);
      await click("#add-issue");
      assert.equal((await workspaceState()).bundle.state.issues[0].status,"open");
      await evaluate(`document.querySelector("#issues textarea").value="Synthetic response"`);
      await click("#issues .item button:nth-of-type(2)");
      assert.equal((await workspaceState()).bundle.state.issues[0].status,"answered");
      await click("#issues .item button:nth-of-type(3)");
      assert.equal((await workspaceState()).bundle.state.issues[0].status,"answered");
      assert.match(await evaluate("document.getElementById('message').textContent"),/evidence required/);
      await evaluate(`document.querySelector("#issues input").value="Synthetic reviewer confirms"`);
      await click("#issues .item button:nth-of-type(3)");
      assert.equal((await workspaceState()).bundle.state.issues[0].status,"resolved");
      tests.push("workspace evidence is inert text; corrected facts require confirmation; answered issues require resolution evidence");
      const downloadPath=path.join(profile,"downloads");fs.mkdirSync(downloadPath);
      await command("Browser.setDownloadBehavior",{behavior:"allow",downloadPath});
      await click("#export");
      const exported=path.join(downloadPath,"draft-punk-workspace-edits.json");
      for(let attempt=0;attempt<100&&!fs.existsSync(exported);attempt++)await delay(50);
      assert(fs.existsSync(exported),"Workspace export was not downloaded");
      const response=JSON.parse(fs.readFileSync(exported,"utf8"));
      assert.equal(response.state.issues[0].status,"resolved");
      assert(response.state.evidence.some(e=>e.method==="pdf-text"&&e.excerpt==="EXISTING WALL / KEEP"));
      assert.equal(response.source_sha256,firstData.context.source_sha256);
      assert.match(await evaluate("document.getElementById('save-state').textContent"),/verify the downloaded/);
      assert.equal(await evaluate("typeof window.archReview"),"undefined");
      for(const width of [1280,800]){
        await command("Emulation.setDeviceMetricsOverride",{width,height:1000,deviceScaleFactor:1,mobile:false});
        await delay(50);
        assert(await evaluate("document.documentElement.scrollWidth<=innerWidth+1"),
          "Workspace controls overflow viewport at "+width);
      }
      tests.push("workspace exports real response bundle, makes no Apply API, and fits desktop/narrow layout");
      const mergePage=path.join(path.dirname(project),"reviewer-study","merge-review.html");
      if(fs.existsSync(mergePage)){
        // The export above preserved the synthetic edits; accept only this fixture's unload prompt.
        let dialogResult;
        const dialogHandler=event=>{
          const message=JSON.parse(event.data);
          if(message.method==="Page.javascriptDialogOpening"){
            assert.equal(message.params.type,"beforeunload");
            dialogResult=command("Page.handleJavaScriptDialog",{accept:true});
          }
        };
        socket.addEventListener("message",dialogHandler);
        try{
          await command("Page.navigate",{url:pathToFileURL(mergePage).href});
          if(dialogResult)await dialogResult;
        }finally{socket.removeEventListener("message",dialogHandler);}
        for(let attempt=0;attempt<100;attempt++){
          if(await evaluate("document.title==='Draft-punk | Reviewer response reconciliation'"))break;
          await delay(50);
        }
        assert.equal(await evaluate("document.querySelectorAll('#conflicts section').length"),1);
        assert.equal(await evaluate("document.getElementById('download').disabled"),true);
        const versions=await evaluate("[...document.querySelectorAll('#conflicts pre')].map(e=>e.textContent)");
        assert.match(versions[1],/Client selected mounting face/);
        assert.match(versions[2],/Reviewer proposes outer face/);
        await evaluate(`(()=>{const e=document.querySelector("#conflicts select");e.focus();})()`);
        await command("Input.dispatchKeyEvent",{type:"keyDown",key:"ArrowDown",code:"ArrowDown",
          windowsVirtualKeyCode:40});
        await command("Input.dispatchKeyEvent",{type:"keyUp",key:"ArrowDown",code:"ArrowDown",
          windowsVirtualKeyCode:40});
        await command("Input.dispatchKeyEvent",{type:"keyDown",key:"Tab",code:"Tab",
          windowsVirtualKeyCode:9});
        await command("Input.dispatchKeyEvent",{type:"keyUp",key:"Tab",code:"Tab",
          windowsVirtualKeyCode:9});
        assert.equal(await evaluate("document.getElementById('download').disabled"),false);
        await click("#download");
        const decisionsPath=path.join(downloadPath,"draft-punk-merge-decisions.json");
        for(let attempt=0;attempt<100&&!fs.existsSync(decisionsPath);attempt++)await delay(50);
        assert(fs.existsSync(decisionsPath),"Merge decisions were not downloaded");
        const decisions=JSON.parse(fs.readFileSync(decisionsPath,"utf8"));
        assert.equal(decisions.conflicts[0].choice,"current");
        assert.match(decisions.conflicts[0].incoming.response,/Reviewer proposes outer face/);
        assert.equal(decisions.bundle.state.issues.length,2);
        assert.match(await evaluate("document.getElementById('message').textContent"),/project state is unchanged/);
        assert.equal(await evaluate("typeof window.archReview"),"undefined");
        for(const width of [1280,800]){
          await command("Emulation.setDeviceMetricsOverride",{width,height:1000,deviceScaleFactor:1,mobile:false});
          await delay(50);
          assert(await evaluate("document.documentElement.scrollWidth<=innerWidth+1"),
            "Merge review overflows viewport at "+width);
        }
        tests.push("three-way reviewer conflict shows all versions, requires choice, and downloads decisions without Apply");
      }
    }
    assert.deepEqual(networkRequests,[],"Offline review made external HTTP(S) requests");
    tests.push("offline review/workspace made no page HTTP(S) requests");
    assert.equal(exceptions.length, 0, JSON.stringify(exceptions));
    const version = await command("Browser.getVersion");
    console.log(JSON.stringify({status: "passed", browser: version.product, checks: tests,
      fixture: "Synthetic only; CDP trusted input is test automation, not real user approval"}, null, 2));
  } finally {
    if (socket) socket.close();
    child.kill();
    await new Promise(resolve => {
      if (child.exitCode !== null) resolve();
      else {child.once("exit", resolve);setTimeout(resolve, 3000);}
    });
    for (let attempt = 0; attempt < 20; attempt++) {
      try {fs.rmSync(profile, {recursive: true, force: true});break;}
      catch(error) {
        if(attempt===19)throw Error("Temporary browser profile cleanup failed: "+error.message);
        await delay(150);
      }
    }
  }
}
main().catch(error => { console.error(error.stack); process.exitCode = 1; });
