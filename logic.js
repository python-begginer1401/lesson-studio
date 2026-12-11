export function splitScript(text,max=95){
 const words=text.trim().split(/\s+/u).filter(Boolean); let chunks=[],part='';
 for(const w of words){if(part && (part.length+w.length+1>max || /[.!؟!?؛。]$/u.test(part))){chunks.push(part);part='';}part+=(part?' ':'')+w;}
 if(part)chunks.push(part);return chunks;
}
export function stamp(seconds){const ms=Math.max(0,Math.round(seconds*1000));return [Math.floor(ms/3600000),Math.floor(ms/60000)%60,Math.floor(ms/1000)%60].map(n=>String(n).padStart(2,'0')).join(':')+','+String(ms%1000).padStart(3,'0');}
export function wav(samples,rate){const b=new ArrayBuffer(44+samples.length*2),v=new DataView(b);function str(p,s){for(let i=0;i<s.length;i++)v.setUint8(p+i,s.charCodeAt(i));}str(0,'RIFF');v.setUint32(4,b.byteLength-8,true);str(8,'WAVE');str(12,'fmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);v.setUint32(24,rate,true);v.setUint32(28,rate*2,true);v.setUint16(32,2,true);v.setUint16(34,16,true);str(36,'data');v.setUint32(40,samples.length*2,true);for(let i=0;i<samples.length;i++)v.setInt16(44+i*2,Math.round(Math.max(-1,Math.min(1,samples[i]))*32767),true);return new Blob([b],{type:'audio/wav'});}
export function srtText(cues){return cues.map((c,i)=>`${i+1}\n${stamp(c.start)} --> ${stamp(c.end)}\n${c.text}\n`).join('\n');}
