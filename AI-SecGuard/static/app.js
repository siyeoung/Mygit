"use strict";
const $ = sel => document.querySelector(sel);
const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let state={data:null,scope:"demo",page:"dashboard",scan:null,modal:null,filter:"all",search:"",ai:null};
const labels={dashboard:"대시보드",assets:"자산 관리",findings:"취약점 관리",history:"점검 이력",guide:"사용 가이드",detail:"점검 상세"};
const fmtDate=s=>s?new Date(s).toLocaleString("ko-KR",{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"}):"미점검";
const fmtScore=s=>s===null||s===undefined?"—":s;
const severity=s=>`<span class="pill ${{High:"high",Medium:"medium",Low:"low"}[s]||"muted"}">${esc(s)}</span>`;
const verdict=s=>`<span class="pill ${{pass:"good",fail:"high",unknown:"unknown"}[s]}">${{pass:"양호",fail:"취약",unknown:"미확인"}[s]}</span>`;
const stage=s=>`<span class="pill ${{open:"high",in_progress:"medium",resolved:"good"}[s]||"muted"}">${{open:"미조치",in_progress:"조치 중",resolved:"조치 완료"}[s]||"—"}</span>`;
const source=s=>s?.startsWith("demo:")?'<span class="pill demo-pill">시연</span>':s==="collected"?'<span class="pill good">수집 JSON</span>':'<span class="pill muted">미점검</span>';
const stat=(label,n,sub,symbol,cls="")=>`<div class="stat"><div class="stat-top">${label}<span class="stat-symbol">${symbol}</span></div><div class="stat-number ${cls}">${n}</div><div class="stat-foot">${sub}</div></div>`;
const head=(title,desc,actions="")=>`<div class="page-head"><div><h1>${title}</h1><p>${desc}</p></div><div class="page-actions">${actions}</div></div>`;
const button=(text,action,cls="secondary",attrs="")=>`<button class="btn ${cls}" data-action="${action}" ${attrs}>${text}</button>`;
const empty=text=>`<div class="empty">${text}</div>`;
const table=(headers,rows)=>rows.length?`<div class="table-wrap"><table><thead><tr>${headers.map(h=>`<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.map(cells=>`<tr>${cells.map(c=>`<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`:empty("표시할 항목이 없습니다.");
const link=(text,id)=>`<button class="text-button cell-main" data-action="detail" data-id="${id}">${esc(text)}</button>`;
const scopeAssets=()=>state.data.assets.filter(a=>a.kind===state.scope);
const scopeScans=()=>state.data.scans.filter(s=>s.kind===state.scope);
const scopeLatest=()=>state.data.latest.filter(s=>s.kind===state.scope);
const latestFindings=()=>scopeLatest().flatMap(s=>s.findings.map(f=>({...f,scan_id:s.id,asset_name:s.asset_name})));
function notify(message){const t=$("#toast");t.textContent=message;t.classList.add("show");clearTimeout(notify.timer);notify.timer=setTimeout(()=>t.classList.remove("show"),3500);}
async function api(path,method="GET",body){
  const options={method,headers:{"X-SecGuard":"local"}};
  if(method!=="GET"){options.headers["Content-Type"]="application/json";options.body=JSON.stringify(body??{});}
  const response=await fetch("/api"+path,options);
  const data=await response.json();
  if(!response.ok)throw Error(typeof data.detail==="string"?data.detail:"요청 실패");
  return data;
}
async function load(){state.data=await api("/dashboard");$("#api-status").textContent=state.data.ai_configured?"●  AI 설정됨":"●  API 연결됨";$("#api-status").className="pill good";}
async function refresh(){try{await load();if(state.page==="detail"&&state.scan)state.scan=await api("/scans/"+state.scan.id);render();}catch(e){notify(e.message);}}
function navigate(page){state.page=page;state.scan=null;state.ai=null;state.filter="all";state.search="";render();}
function render(){
  $("#breadcrumb").textContent=labels[state.page];
  document.querySelectorAll("nav button").forEach(b=>b.classList.toggle("active",b.dataset.page===state.page||(state.page==="detail"&&b.dataset.page==="history")));
  $("#scope").value=state.scope;
  if(!state.data)return;
  const views={dashboard,assets,findings,history,guide,detail};
  $("#content").innerHTML=views[state.page]();
}
function dashboard(){
  const assets=scopeAssets(),scans=scopeScans(),latest=scopeLatest(),all=latestFindings();
  const failed=all.filter(f=>f.status==="fail"),unknown=all.filter(f=>f.status==="unknown");
  const high=failed.filter(f=>f.severity==="High").length,mid=failed.filter(f=>f.severity==="Medium").length,low=failed.filter(f=>f.severity==="Low").length,total=failed.length;
  const scores=latest.filter(s=>s.score!==null).map(s=>s.score);
  const average=scores.length?Math.round(scores.reduce((a,b)=>a+b,0)/scores.length):null;
  const highEnd=total?high/total*100:0,midEnd=total?(high+mid)/total*100:0;
  const gradient=total?`conic-gradient(#ff797f 0% ${highEnd}%,#f7bd62 ${highEnd}% ${midEnd}%,#79b3ff ${midEnd}% 100%)`:"#2a384a";
  const recent=[...scans.slice(0,6)].reverse();
  const bars=recent.length?`<div class="bar-chart"><div class="axis"><span>100</span><span>75</span><span>50</span><span>25</span><span>0</span></div><div class="bar-area">${recent.map(s=>`<div class="bar-item"><div class="bar-fill" style="height:${s.score===null?0:s.score}%"><strong>${fmtScore(s.score)}</strong></div><span class="bar-label" title="${esc(s.asset_name)}">${esc(s.asset_name)} #${s.id}</span></div>`).join("")}</div></div>`:empty("점검을 실행하면 점수가 나타납니다.");
  const ranked=[...failed].sort((a,b)=>({High:0,Medium:1,Low:2}[a.severity]-{High:0,Medium:1,Low:2}[b.severity]));
  const rows=ranked.slice(0,6).map(f=>[link(f.title,f.scan_id)+`<span class="cell-sub">${esc(f.id)} · ${esc(f.category)}</span>`,esc(f.asset_name),severity(f.severity),stage(f.state)]);
  const top=ranked[0];
  return head("보안 대시보드","등록 자산의 최신 점검 결과를 한눈에 확인하세요.",button("↻ 새로고침","refresh")+button("+ 자산 등록","add","primary"))+
    `<div class="notice"><strong>${state.scope==="demo"?"시연 모드":"실제 수집 모드"}</strong><span>${state.scope==="demo"?"가상의 Linux 설정으로 생성한 테스트 결과입니다. 실제 서버 진단 결과가 아닙니다.":"승인받은 Linux 시스템에서 수집한 JSON을 반입해 진단합니다. 파일의 출처와 최신성은 사용자가 검증해야 합니다."}</span></div>
    <div class="stats">${stat("등록 자산",assets.length,`점검 완료 ${latest.length}대`,"▤")}${stat("취약 항목",total,`최신 점검 · 미확인 ${unknown.length}개`,"◎")}${stat("High 위험도",high,"사용자 조치 검토 대상","!","red")}${stat("평균 보안점수",fmtScore(average)+(average===null?"":'<small> / 100</small>'),`점수 산출 자산 ${scores.length}대`,"↗","green")}</div>
    <div class="charts"><section class="panel"><div class="panel-head"><div><h2>취약점 위험도 분포</h2><p>자산별 최신 점검의 취약 판정 기준</p></div><span class="pill muted">Linux</span></div><div class="donut-wrap"><div class="donut" style="background:${gradient}"><div class="donut-center"><strong>${total}</strong><small>취약 항목</small></div></div><div class="legend">${[["High",high,"#ff797f"],["Medium",mid,"#f7bd62"],["Low",low,"#79b3ff"]].map(([n,v,c])=>`<div class="legend-row"><span class="legend-dot" style="background:${c}"></span>${n}<strong>${v}</strong></div>`).join("")}</div></div></section>
    <section class="panel"><div class="panel-head"><div><h2>최근 점검 보안점수</h2><p>최근 6회 결과 · 자산 / 점검 번호</p></div><span class="pill muted">0–100</span></div>${bars}<p class="footnote">미확인 항목 제외 · 점검 범위(coverage)와 함께 해석</p></section></div>
    <div class="lower-grid"><section class="panel table-panel"><div class="panel-head"><div><h2>최근 주요 취약점</h2><p>위험도 우선 정렬</p></div><button class="text-button" data-page="findings">전체 보기 →</button></div>${table(["점검 항목","자산","위험도","조치 상태"],rows)}</section>
    <section class="panel ai-box"><div class="panel-head"><div><h2>우선 검토 항목</h2><p>규칙 기반 대응 가이드</p></div><span class="pill ${state.data.ai_configured?"good":"muted"}">${state.data.ai_configured?"AI 설정됨":"기본 모드"}</span></div>${top?`<div class="ai-card"><div class="flex-between"><span class="ai-label">${esc(top.title)}</span>${severity(top.severity)}</div><p>${esc(top.risk)}</p><p>${esc(top.remedy)}</p></div>${button("점검 상세 · AI 분석","detail","secondary",`data-id="${top.scan_id}"`)}`:"<div class='ai-card'><p>현재 범위의 최신 점검에 취약 판정이 없습니다. 미확인 항목은 별도로 검토하세요.</p></div>"}<p class="footnote">기본 권고는 규칙 기반입니다. Ollama를 설정하면 상세 화면에서 별도의 AI 분석을 요청할 수 있습니다.</p></section></div>`;
}
function assets(){
  const items=scopeAssets();
  const rows=items.map(a=>[
    `<span class="cell-main">${esc(a.name)}</span><span class="cell-sub">${esc(a.address||"대상 설명 없음")}</span>`,a.kind==="demo"?'<span class="pill demo-pill">시연</span>':'<span class="pill good">Linux</span>',
    `<div class="asset-score">${fmtScore(a.score)} / 100<div class="progress"><div class="progress-fill" style="width:${a.score??0}%"></div></div><span class="cell-sub">범위 ${a.coverage??"—"}%</span></div>`,
    String(a.failures),esc(fmtDate(a.scanned_at)),
    `<div class="fixed-actions">${button(a.kind==="demo"?"점검 실행":"JSON 반입","scan","primary",`data-id="${a.id}"`)}${a.scan_id?button("결과","detail","secondary",`data-id="${a.scan_id}"`):""}${button("삭제","delete","danger-btn",`data-id="${a.id}"`)}</div>`
  ]);
  return head("자산 관리","시연 또는 승인된 Linux 자산을 등록하고 점검 결과를 관리합니다.",button("+ 자산 등록","add","primary"))+
    `<div class="notice"><strong>${state.scope==="demo"?"시연 전용":"수집 전용"}</strong><span>${state.scope==="demo"?"가상 취약·강화 시나리오를 선택해 규칙 엔진을 실행할 수 있습니다.":"주소는 기록용이며 프로그램이 해당 주소에 접속하지 않습니다. 대상에서 수집기를 실행하고 JSON을 가져오세요."}</span></div><section class="panel table-panel"><div class="panel-head"><h2>등록 자산 ${items.length}</h2></div>${table(["자산","유형","보안점수","취약 항목","최근 점검","작업"],rows)}</section>`;
}
function findings(){
  const all=latestFindings();
  const filtered=all.filter(f=>(state.filter==="all"?f.status==="fail":state.filter===f.status||state.filter===f.severity&&f.status==="fail")&&(f.title+" "+f.id+" "+f.asset_name).toLowerCase().includes(state.search.toLowerCase()));
  const rows=filtered.map(f=>[link(f.title,f.scan_id)+`<span class="cell-sub">${esc(f.id)}</span>`,esc(f.asset_name),severity(f.severity),verdict(f.status),stage(f.state),esc(f.observed)]);
  return head("취약점 관리","등록 자산의 최신 결과에서 취약 및 미확인 항목을 찾아보세요.")+
    `<div class="filterbar"><select id="finding-filter">${[["all","전체 취약"],["High","High"],["Medium","Medium"],["Low","Low"],["unknown","미확인"],["pass","양호"]].map(([v,l])=>`<option value="${v}" ${v===state.filter?"selected":""}>${l}</option>`).join("")}</select><input id="finding-search" placeholder="자산, 점검 항목, ID 검색" value="${esc(state.search)}"><button class="btn secondary" data-action="search">검색</button></div>
    <section class="panel table-panel"><div class="panel-head"><h2>점검 항목 ${filtered.length}</h2><span class="pill muted">최신 결과</span></div>${table(["항목","자산","위험도","판정","조치 상태","관찰 증거"],rows)}</section>`;
}
function history(){
  const scans=scopeScans();
  return head("점검 이력","시간순으로 저장된 진단을 비교하고 상세 보고서를 열어보세요.",button("자산 이동","go-assets"))+
    `<section class="panel table-panel"><div class="panel-head"><h2>점검 이력 ${scans.length}건</h2></div>${table(["점검 번호","자산","출처","점검 시각","점수","범위","취약","보고서"],scans.map(s=>[link("#"+s.id,s.id),esc(s.asset_name),source(s.source),esc(fmtDate(s.created_at)),fmtScore(s.score)+" / 100",s.coverage+"%",String(s.failures),button("상세 보기","detail","secondary",`data-id="${s.id}"`)]))}</section>`;
}
function detail(){
  const s=state.scan;if(!s)return empty("점검 결과 없음");
  const failed=s.findings.filter(f=>f.status==="fail").length,unknown=s.findings.filter(f=>f.status==="unknown").length;
  const rows=s.findings.map(f=>`<details ${f.status==="fail"?"open":""}><summary><span class="pill muted">${esc(f.id)}</span><strong>${esc(f.title)}</strong>${severity(f.severity)}${verdict(f.status)}${f.state?stage(f.state):""}</summary>
     <div class="finding-content"><div class="cols"><div><h3>관찰 증거</h3><p>${esc(f.observed)}</p></div><div><h3>점검 기준</h3><p>${esc(f.criterion)}</p></div></div><div><h3>위험 설명</h3><p>${esc(f.risk)}</p></div><div><h3>권고 및 검증</h3><p>${esc(f.remedy)}</p></div>
     ${f.state?`<label class="state-select">관리자 조치 상태 <select data-rule="${f.id}">${[["open","미조치"],["in_progress","조치 중"],["resolved","조치 완료(관리자 표시)"]].map(([v,l])=>`<option value="${v}" ${f.state===v?"selected":""}>${l}</option>`).join("")}</select></label>`:""}</div></details>`).join("");
  return head(esc(s.asset_name)+" · 점검 #"+s.id,esc(fmtDate(s.created_at))+" · "+(s.kind==="demo"?"가상 데이터":"사용자 반입 데이터"),button("← 이력","go-history")+button("보고서 인쇄 / PDF","print","primary"))+
    `<div class="notice"><strong>${s.kind==="demo"?"시연 보고서":"반입 보고서"}</strong><span>관리자 조치 표시는 판정에 영향을 주지 않습니다. 조치 후 새 점검으로 검증하세요. 공식 인증 점수가 아닙니다.</span></div>
    <div class="detail-cards">${stat("보안점수",fmtScore(s.score),"양호 가중치 / 평가 가중치","↗","green")}${stat("취약 항목",failed,"미확인 "+unknown+"개","◎","red")}${stat("점검 범위",s.coverage+"%","판정 가능한 항목 비율","▦")}</div>
    <section class="panel"><div class="panel-head"><div><h2>AI 분석 보조</h2><p>점검 결과의 위험도와 조치 방법을 설명합니다.</p></div><span class="pill muted">${state.data.ai_configured?"Ollama 설정됨":"미설정"}</span></div><p class="muted-text">AI는 새 취약점을 판정하지 않으며 자동 조치도 하지 않습니다. 모델에 규칙 결과만 전달합니다.</p><div class="page-actions" style="margin-top:12px">${button("로컬 AI 분석 요청","ai","primary",`id="ai-button" ${!state.data.ai_configured||!failed?"disabled":""}`)}${button("AI 연결 방법","go-guide")}</div>
    ${state.ai?`<div class="ai-output" style="margin-top:12px">${esc(state.ai.text)}<p class="footnote">${esc(state.ai.model)} · ${esc(state.ai.note)}</p></div>`:""}</section><div class="panel-head" style="margin-top:23px"><h2>세부 점검 결과 · ${s.findings.length}개</h2><span class="pill muted">클릭하여 펼치기</span></div><div class="finding-detail">${rows}</div>`;
}
function guide(){
  return head("사용 가이드","시연과 승인된 Linux 환경의 실제 수집을 구분합니다.")+
    `<div class="guide"><section class="panel"><h2>1. 시연 데이터로 점검 흐름 확인</h2><ol><li>데이터 범위를 시연 데이터로 선택합니다.</li><li>자산 관리에서 점검 실행 → 취약 시나리오 또는 강화 시나리오를 선택합니다.</li><li>점검 상세에서 증거·판정 기준·위험도·조치 방법을 확인하고 재점검과 비교합니다.</li></ol></section>
    <section class="panel"><h2>2. 실제 Linux 점검</h2><p>직접 소유하거나 명시적으로 승인받은 Linux에서 프로젝트의 수집기만 실행하세요. 파일 권한과 설정값을 읽는 방식이며 시스템을 변경하지 않습니다.</p><code>python3 secguard/collector.py --out evidence.json</code><p>JSON을 안전하게 로컬 PC로 옮긴 뒤 실제 수집 범위에서 Linux 자산 등록 → JSON 반입을 선택하세요. 미수집 값은 미확인으로 분류합니다. macOS에서 실행하려면 README의 Docker 예시를 참고하세요.</p></section>
    <section class="panel"><h2>3. 선택 기능 · 로컬 AI (Ollama)</h2><p>Ollama 앱을 별도로 설치하고 모델을 준비한 뒤 터미널에서 모델 이름을 확인합니다. AI 분석에는 규칙 ID, 판정 증거, 기준, 대응 정보만 전달하며 자산명이나 IP, 계정명은 보내지 않습니다.</p><code>ollama list
export SECGUARD_OLLAMA_MODEL="설치한 모델명"
python run.py</code><p>대시보드를 다시 열고 취약 항목이 있는 점검 상세에서 AI 분석 요청을 누릅니다. 모델이 연결되지 않으면 점검 엔진의 기본 가이드는 그대로 작동합니다.</p></section>
    <section class="panel"><h2>4. 점수와 적용 한계</h2><p>High=5, Medium=3, Low=1의 예시 가중치를 사용합니다. 점수는 평가된 항목 중 양호 가중치의 비율(%)입니다. 미확인은 점수에 포함하지 않고 범위로 표시합니다. 정책 및 위험도는 프로젝트 자체의 예시 기준이며 KISA/CIS 공식 인증이 아닙니다.</p><p>SSH는 기본 전역 설정만 확인하고 Match 및 Include별 권한, LDAP/NSS, 실제 인증 흐름, CVE, 네트워크 스캔은 이번 버전 범위에 포함되지 않습니다. password policy는 login.defs 기본값만 확인합니다.</p></section></div>`;
}

function showModal(title,html,submit,handler){
  $("#modal-title").textContent=title;$("#modal-body").innerHTML=html;$("#modal-submit").textContent=submit;$("#form-error").textContent="";state.modal=handler;$("#modal").showModal();
}
function addAsset(){
  showModal("자산 등록",`<div class="form-field"><label for="asset-name">자산 이름</label><input id="asset-name" required maxlength="60" placeholder="예: WEB-02"></div><div class="form-field"><label for="asset-address">환경 또는 주소 (선택)</label><input id="asset-address" maxlength="100" placeholder="예: 내부 테스트 VM"><small>주소는 표시용이며 네트워크 접속에 사용하지 않습니다.</small></div><div class="form-field"><label for="asset-kind">자산 유형</label><select id="asset-kind"><option value="demo" ${state.scope==="demo"?"selected":""}>시연 데이터</option><option value="linux" ${state.scope==="linux"?"selected":""}>실제 Linux 수집</option></select></div>`,"등록",async()=>{
    const kind=$("#asset-kind").value;
    await api("/assets","POST",{name:$("#asset-name").value,address:$("#asset-address").value,kind});state.scope=kind;state.page="assets";await load();render();notify("자산이 등록되었습니다.");
  });
}
function scanAsset(a){
  if(a.kind==="demo"){
    showModal("시연 점검 · "+a.name,`<p class="muted-text">실제 시스템에 접속하지 않고 합성 데이터를 사용합니다.</p><div class="form-field"><label for="scenario">시나리오</label><select id="scenario"><option value="vulnerable">취약 설정 (문제 포함)</option><option value="hardened">강화 설정 (조치 후 가상 상태)</option></select></div>`,"점검 실행",async()=>{
      const result=await api("/assets/"+a.id+"/demo-scan","POST",{scenario:$("#scenario").value});await load();await openDetail(result.id);notify("시연 점검이 완료되었습니다.");
    });
  }else{
    showModal("JSON 반입 · "+a.name,`<p class="muted-text">승인된 Linux에서 수집한 JSON만 사용하세요. 업로드 파일은 규칙 엔진에 전달됩니다. 출처의 진위는 사용자가 확인해야 합니다.</p><div class="form-field"><label for="file">수집 결과 파일</label><input type="file" id="file" accept=".json,application/json" required><small>최대 64KB · 수집 스키마만 허용</small></div>`,"점검 실행",async()=>{
      const f=$("#file").files[0];if(!f||f.size>65536)throw Error("64KB 이하 JSON 파일을 선택하세요.");
      let evidence;try{evidence=JSON.parse(await f.text());}catch{throw Error("올바른 JSON 파일이 아닙니다.");}
      const result=await api("/assets/"+a.id+"/import","POST",evidence);await load();await openDetail(result.id);notify("반입 점검이 완료되었습니다.");
    });
  }
}
async function openDetail(id){state.scan=await api("/scans/"+id);state.scope=state.scan.kind;state.page="detail";state.ai=null;render();}
$("#modal-form").addEventListener("submit",async e=>{
  e.preventDefault();const submit=$("#modal-submit");submit.disabled=true;
  try{await state.modal();$("#modal").close();}catch(err){$("#form-error").textContent=err.message;}finally{submit.disabled=false;}
});
$("#scope").addEventListener("change",e=>{state.scope=e.target.value;if(state.page==="detail")navigate("history");else render();});
document.addEventListener("click",async e=>{
  const b=e.target.closest("button");if(!b)return;
  const action=b.dataset.action,id=Number(b.dataset.id);
  if(b.dataset.page){navigate(b.dataset.page);return;}
  if(!action)return;
  try{
    if(action==="refresh")await refresh();
    else if(action==="close-modal")$("#modal").close();
    else if(action==="add")addAsset();
    else if(action==="scan"){const a=state.data.assets.find(x=>x.id===id);if(a)scanAsset(a);}
    else if(action==="detail")await openDetail(id);
    else if(action==="delete"){
      const a=state.data.assets.find(x=>x.id===id);if(!a)return;
      if(confirm(a.name+" 자산과 모든 점검 이력을 삭제할까요? 복구할 수 없습니다.")){await api("/assets/"+id,"DELETE");await refresh();notify("삭제되었습니다.");}
    }
    else if(action==="go-assets")navigate("assets");
    else if(action==="go-history")navigate("history");
    else if(action==="go-guide")navigate("guide");
    else if(action==="search"){state.search=$("#finding-search").value;render();}
    else if(action==="print"){const saved=[...document.querySelectorAll("details")].map(d=>d.open);document.querySelectorAll("details").forEach(d=>d.open=true);window.print();document.querySelectorAll("details").forEach((d,i)=>d.open=saved[i]);}
    else if(action==="ai"){
      b.disabled=true;b.textContent="AI 분석 중…";const sid=state.scan.id;
      try{const result=await api("/scans/"+sid+"/ai","POST");if(state.page==="detail"&&state.scan.id===sid){state.ai=result;render();notify("AI 분석이 완료되었습니다.");}}finally{if(b.isConnected){b.disabled=false;b.textContent="로컬 AI 분석 요청";}}
    }
  }catch(err){notify(err.message);}
});
document.addEventListener("change",async e=>{
  if(e.target.id==="finding-filter"){state.filter=e.target.value;state.search=$("#finding-search").value;render();}
  if(e.target.dataset.rule&&state.scan){
    try{const sid=state.scan.id;await api("/scans/"+sid+"/findings/"+e.target.dataset.rule,"PATCH",{state:e.target.value});await refresh();notify("조치 표시가 저장되었습니다. 재점검으로 검증하세요.");}catch(err){notify(err.message);await refresh();}
  }
});
document.addEventListener("keydown",e=>{if(e.target.id==="finding-search"&&e.key==="Enter"){state.search=e.target.value;render();}});
load().then(render).catch(e=>{$("#api-status").textContent="연결 실패";$("#content").textContent="서버 연결 실패: "+e.message;});
