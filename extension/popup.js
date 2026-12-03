const HOST='com.longshot.host';
const ask=msg=>new Promise((ok,fail)=>chrome.runtime.sendNativeMessage(HOST,msg,r=>chrome.runtime.lastError?fail(Error(chrome.runtime.lastError.message)):r&&r.ok?ok(r):fail(Error(r&&r.error||'No reply'))));
const status=document.getElementById('status'),button=document.getElementById('capture'),open=document.getElementById('open');
let lastFile='';
ask({type:'ping'}).then(r=>{document.getElementById('desktop').textContent='Connected to LongShot '+r.version;document.getElementById('desktop').classList.add('on')}).catch(()=>{document.getElementById('desktop').textContent='Desktop app not found · captures download instead'});
open.onclick=()=>ask({type:'open',file:lastFile}).catch(e=>status.textContent=e.message);
button.onclick=async()=>{button.disabled=true;open.hidden=true;let target,attached=false;try{const [tab]=await chrome.tabs.query({active:true,currentWindow:true});target={tabId:tab.id};await chrome.debugger.attach(target,'1.3');attached=true;status.textContent='Capturing original pixels…';const m=await chrome.debugger.sendCommand(target,'Page.getLayoutMetrics');const r=m.cssContentSize;const shot=await chrome.debugger.sendCommand(target,'Page.captureScreenshot',{format:'png',captureBeyondViewport:true,fromSurface:true,clip:{x:0,y:0,width:r.width,height:r.height,scale:1}});let host=new URL(tab.url).hostname.replace(/[^a-z0-9.-]/gi,'_');
try{const saved=await ask({type:'save',name:host,png:shot.data});lastFile=saved.file;status.textContent='Saved to LongShot history.';open.hidden=false}
catch(e){await chrome.downloads.download({url:'data:image/png;base64,'+shot.data,filename:`LongShot/${host}-${Date.now()}.png`,saveAs:true});status.textContent='Capture saved.'}}
catch(e){status.textContent=e.message}finally{if(attached)await chrome.debugger.detach(target).catch(()=>{});button.disabled=false}};
