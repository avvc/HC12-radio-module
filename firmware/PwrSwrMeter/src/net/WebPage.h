/**
 * @file        WebPage.h
 * @brief       The single-page web UI (stored in flash). Polls /api/status, edits the
 *              settings, runs the two-point calibration and shows the log.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include <pgmspace.h>

static const char WEB_PAGE_HTML[] PROGMEM = R"HTML(<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PWR/SWR meter</title>
<style>
body{font-family:system-ui,sans-serif;background:#111;color:#eee;margin:0;padding:12px;max-width:720px}
h1{font-size:18px;margin:0 0 8px}h2{font-size:15px;margin:16px 0 6px;color:#6cf}
.card{background:#1c1c1c;border-radius:8px;padding:10px;margin-bottom:10px}
.big{font-size:34px;font-weight:600;font-variant-numeric:tabular-nums}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center}.row>div{flex:1;min-width:140px}
.lbl{color:#999;font-size:12px}.good{color:#4d4}.warn{color:#ee4}.bad{color:#f44}
.alarm{background:#a00;color:#fff;padding:8px;border-radius:6px;font-weight:700;display:none}
input,select,button{background:#2a2a2a;color:#eee;border:1px solid #444;border-radius:5px;padding:6px;font-size:14px}
input[type=number]{width:90px}button{cursor:pointer}button.danger{border-color:#a33}
pre{background:#000;padding:8px;border-radius:6px;max-height:300px;overflow:auto;font-size:11px;white-space:pre-wrap}
small{color:#888}
</style></head><body>
<h1>PWR/SWR meter <small id="fw"></small> <small id="conn"></small></h1>
<div id="alarm" class="alarm"></div>
<div class="card row">
<div><div class="lbl">FORWARD</div><div class="big" id="fwd">-</div><div class="lbl">peak <span id="peak">-</span></div></div>
<div><div class="lbl">REFLECTED</div><div class="big" id="ref">-</div></div>
<div><div class="lbl">SWR</div><div class="big" id="swr">-</div></div>
</div>
<div class="card row">
<div><span class="lbl">band</span> <b id="band">-</b></div><div><span class="lbl">supply</span> <b id="vin">-</b></div>
<div><span class="lbl">HW alarm (RV301)</span> <b id="hw">-</b></div>
<div><span class="lbl">detector F/R</span> <b id="det">-</b></div>
</div>

<h2>Settings</h2>
<div class="card">
<div class="row">
<div>SWR alarm <input type="number" id="s_swr" step="0.1" min="1.3" max="5"></div>
<div>Alarm min power <input type="number" id="s_minw" step="0.1" min="0.2" max="10"> W</div>
<div>Band <select id="s_band"><option value="0">auto</option><option value="1">2 m</option><option value="2">70 cm</option></select></div>
</div>
<div class="row" style="margin-top:8px">
<label><input type="checkbox" id="s_buzz"> buzzer</label><label><input type="checkbox" id="s_fault"> FAULT out</label>
<label><input type="checkbox" id="s_peak"> peak hold</label><label><input type="checkbox" id="s_verbose"> verbose log</label>
</div>
<div class="row" style="margin-top:8px"><button onclick="save()">Save settings</button>
<button onclick="api('/api/peakreset')">Reset peak</button>
<button class="danger" onclick="wifiOff()">Wi-Fi off</button><span id="saved"></span></div>
</div>

<h2>Calibration</h2>
<div class="card">
<small>Use a 50 ohm load and a known power (reference wattmeter). FWD: radio to TX, load on ANT.
REF: swap them (radio to ANT, load on TX). Two powers at least 4x apart, e.g. 5 W and 40 W.</small>
<div class="row" style="margin-top:8px">
<div>Band <select id="c_band"><option value="0">2 m (145)</option><option value="1">70 cm (435)</option></select></div>
<div>Channel <select id="c_ch"><option value="fwd">FWD</option><option value="ref">REF</option></select></div>
</div>
<div class="row" style="margin-top:8px">
<div>Point 1 <input type="number" id="c_w1" value="5" step="0.5"> W <button onclick="cal(1)">Capture</button></div>
<div>Point 2 <input type="number" id="c_w2" value="40" step="0.5"> W <button onclick="cal(2)">Capture + save</button></div>
</div>
<div id="calmsg" style="margin-top:6px"></div>
<button class="danger" style="margin-top:8px" onclick="calReset()">Reset calibration to nominal</button>
</div>

<h2>Log</h2>
<div class="card">
<label><input type="checkbox" id="l_auto" checked> auto refresh</label> <button onclick="loadLog()">Refresh</button>
<pre id="log"></pre>
</div>
<script>
const $=i=>document.getElementById(i);let init=false;
async function api(u){const r=await fetch(u);return r.json();}
function w(v){return (v<10?v.toFixed(2):v.toFixed(1))+' W';}
function cls(s,a){return s<1.5?'big good':(s<a?'big warn':'big bad');}
async function poll(){
 try{const s=await api('/api/status');$('conn').textContent='';
  $('fw').textContent='v'+s.fw+' / '+s.target;
  $('fwd').textContent=w(s.fwd);$('ref').textContent=w(s.ref);$('peak').textContent=w(s.peak);
  $('swr').textContent=s.swrValid?s.swr.toFixed(2):'--';$('swr').className=s.swrValid?cls(s.swr,s.set.swr):'big';
  $('band').textContent=s.band+(s.bandValid?'':' (?)');$('vin').textContent=s.vin.toFixed(1)+' V';
  $('hw').textContent='SWR '+s.hwAlarmSwr.toFixed(1);$('det').textContent=s.fwdV.toFixed(3)+' / '+s.refV.toFixed(3)+' V';
  let a=[];if(s.hw)a.push('HARDWARE SWR ALARM');if(s.fwAlarm)a.push('SWR ALARM');if(!s.adc)a.push('ADC ERROR');if(!s.io)a.push('IO ERROR');
  $('alarm').style.display=a.length?'block':'none';$('alarm').textContent=a.join(' / ');
  if(!init){const t=s.set;$('s_swr').value=t.swr;$('s_minw').value=t.minw;$('s_band').value=t.band;
   $('s_buzz').checked=!!t.buzz;$('s_fault').checked=!!t.fault;$('s_peak').checked=!!t.peak;$('s_verbose').checked=!!t.verbose;init=true;}
 }catch(e){$('conn').textContent='(offline)';}
 setTimeout(poll,500);
}
async function save(){
 const q='swr='+$('s_swr').value+'&minw='+$('s_minw').value+'&band='+$('s_band').value+'&buzz='+($('s_buzz').checked?1:0)+
  '&fault='+($('s_fault').checked?1:0)+'&peak='+($('s_peak').checked?1:0)+'&verbose='+($('s_verbose').checked?1:0);
 await api('/api/set?'+q);$('saved').textContent=' saved';setTimeout(()=>$('saved').textContent='',2000);
}
async function wifiOff(){if(confirm('Switch Wi-Fi off? Turn it back on from the meter menu.'))await api('/api/set?wifi=0');}
async function cal(p){
 const q='band='+$('c_band').value+'&ch='+$('c_ch').value+'&pt='+p+'&w='+$('c_w'+p).value;
 const r=await api('/api/cal?'+q);
 $('calmsg').textContent=r.ok?(p==1?'point 1 stored, now apply point 2 power':'saved: slope '+r.slope.toFixed(4)+' V/dB, intercept '+r.icpt.toFixed(1)+' dBm'):'error: '+r.err;
 $('calmsg').className=r.ok?'good':'bad';
}
async function calReset(){if(confirm('Reset both bands to the nominal calibration?')){await api('/api/calreset');$('calmsg').textContent='calibration reset';}}
async function loadLog(){try{const r=await fetch('/api/log');$('log').textContent=await r.text();$('log').scrollTop=1e9;}catch(e){}}
setInterval(()=>{if($('l_auto').checked)loadLog();},2000);
poll();loadLog();
</script></body></html>
)HTML";
