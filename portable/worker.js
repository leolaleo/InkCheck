"use strict";
let wasm, enc, head;
function bytes(s){
  const t=atob(s), b=new Uint8Array(t.length);
  for(let i=0;i<b.length;i++) b[i]=t.charCodeAt(i);
  return b;
}
async function prepare(data) {
  const {instance}=await WebAssembly.instantiate(bytes(data.wasm),{env: {exp:Math.exp,tanh:Math.tanh}});
  wasm=instance.exports;
  new Uint8Array(wasm.memory.buffer,wasm.weights(),data.weights.length/4*3).set(bytes(data.weights));
  enc=data.enc; head=data.head;
}
// Match the two-pass, antialiased Lanczos resize used by the notebook.
function kernel(n,size) {
  const f=n/size, a=Math.max(1,f), support=a*3, out=[];
  for(let i=0;i<size;i++){
    const mid=f*(i+.5), lo=Math.max(0,Math.floor(mid-support+.5));
    const hi=Math.min(n,Math.floor(mid+support+.5));
    let row=[], sum=0;
    for(let j=lo;j<hi;j++){
      const x=(j+.5-mid)/a, u=Math.PI*x;
      const w=x===0?1:Math.abs(x)>=3?0:Math.sin(u)*Math.sin(u/3)*3/(u*u);
      sum+=w;row.push(w);
    }
    out.push([lo,row.map(w=>Math.round(w/sum*4194304))]);
  }
  return out;
}
function rescale(data,w,h,width){
  const gray=new Uint8Array(w*h), tmp=new Uint8Array(width*h), out=new Uint8Array(wasm.memory.buffer,wasm.input(),width*48);
  for(let k=0,i=0;k<data.length;k+=4,i++) gray[i]=(19595*data[k]+38470*data[k+1]+7471*data[k+2]+32768)>>16;
  const clip=t=>Math.min(255,Math.max(0,Math.floor(t/4194304+.5)));
  const X=kernel(w,width),Y=kernel(h,48);
  for(let y=0;y<h;y++)for(let x=0;x<width;x++){
    let [l,c]=X[x],v=0;for(let j=0;j<c.length;j++) v+=gray[y*w+l+j]*c[j];tmp[y*width+x]=clip(v);
  }
  for(let y=0;y<48;y++)for(let x=0;x<width;x++){
    let [l,c]=Y[y],v=0;for(let j=0;j<c.length;j++)v+=tmp[(l+j)*width+x]*c[j];out[y*width+x]=clip(v);
  }
}
function infer({pixels,w,h,names}){
  const q=w*48/h, width=Math.max(4,q%1===.5?2*Math.round(q/2):Math.round(q));
  if(width>4096)throw Error("Crop a shorter portion of this line.");
  rescale(pixels,w,h,width);
  const t=width>>2, readers={}, seen=new Set();
  for(const name of names){
    const [id,start]=enc[name]||enc.noise;
    if(!seen.has(id)){wasm.encode(start,id,width);seen.add(id);}
    const [offset,chars]=head[name];
    const v=new Float32Array(wasm.memory.buffer,wasm.readout(offset,id,t,chars.length),2*t);
    let prev=0,s=0,n=0,text="";
    for(let i=0;i<t;i++){
      const token=v[2*i];
      if(token&&token!==prev){text+=chars[token];n++;s+=Math.log(v[2*i+1]);}
      prev=token;
    }
    text=text.normalize("NFC").trim().replace(/\s+/gu," ");
    readers[name]={text,score:text?Math.exp(s/n):0};
  }
  return readers;
}
self.onmessage=async({data})=>{
  try{
    if(data.weights){await prepare(data);self.postMessage({ready:true});}
    else self.postMessage({readers:infer(data)});
  }catch(err){self.postMessage({error:err.message});}
};
