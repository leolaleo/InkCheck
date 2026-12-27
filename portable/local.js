// A separate worker keeps the controls responsive while the reader runs.
let runtime;
function ask(worker,message,transfer=[]){
  return new Promise((resolve,reject)=>{
    worker.onmessage=e=>e.data.error?reject(Error(e.data.error)):resolve(e.data.readers);
    worker.onerror=e=>reject(Error(e.message||"The reader could not start. Try a recent Chrome or Edge browser."));
    worker.postMessage(message,transfer);
  });
}
async function getReader(){
  if(!runtime){
    const url=URL.createObjectURL(new Blob([workerSource],{type:"text/javascript"}));
    const worker=new Worker(url);
    URL.revokeObjectURL(url);
    try{await ask(worker,packed);runtime=worker;}
    catch(err){worker.terminate();throw err;}
  }
  return runtime;
}
function surface(w,h){
  const c=document.createElement("canvas");
  c.width=w;c.height=h;
  const ctx=c.getContext("2d",{willReadFrequently:true});
  ctx.fillStyle="#fff";ctx.fillRect(0,0,w,h);
  return ctx;
}
async function sourceImage(file){
  if(!file||!file.size||file.size>16*1024*1024)throw Error("Choose a PNG, WebP or JPEG up to 16 MB.");
  if(!/^(image\/(png|webp|jpeg))$/.test(file.type))throw Error("Use PNG, WebP or JPEG here. The Python edition supports PDF.");
  // The Python pipeline reads stored pixel values. Avoid display ICC transforms.
  let im;
  try {im=await createImageBitmap(file,{colorSpaceConversion:"none"});}
  catch(e){throw Error("Image unreadable. Try a PNG or JPEG in Chrome or Edge.");}
  if(Math.max(im.width,im.height)>10000||im.width*im.height>16000000)throw Error("Crop to 16 megapixels or fewer, at most 10,000 pixels per side.");
  return im;
}
function segments(data,w,h){
  const hist=new Float64Array(256), g=new Uint8Array(w*h);
  let sum=0,ss=0;
  for(let i=0;i<g.length;i++){
    const p=i*4, v=(19595*data[p]+38470*data[p+1]+7471*data[p+2]+32768)>>16;
    g[i]=v;hist[v]++;sum+=v;ss+=v*v;
  }
  const n=g.length;
  let best=0,T=0,m=0,z=0;
  for(let k=0;k<256;k++){
    m+=hist[k];z+=hist[k]*k;
    const s=(sum*m-n*z)**2/Math.max(m*(n-m),1);
    if(s>best){T=k;best=s;}
  }
  const counts=new Int32Array(h), left=new Int32Array(h).fill(w), right=new Int32Array(h);
  let num=0;
  for(let y=0;y<h;y++) for(let x=0;x<w;x++) if(g[y*w+x]<=T){
    counts[y]++;num++;left[y]=Math.min(x,left[y]);right[y]=x+1;
  }
  if(ss/n-(sum/n)**2<16||num>n*.65)throw Error("Try a lighter background and clearer letters.");
  const cut=Math.max(2,Math.floor(.09*Math.max(...counts))), groups=[];
  for(let y=0;y<h;y++) if(counts[y]>=cut){
    const prev=groups[groups.length-1];
    if(prev&&y-prev[1]<=1)prev[1]=y+1;
    else groups.push([y,y+1]);
  }
  const spans=groups.filter(([a,b])=>b-a>=5);
  if(!spans.length||spans.length>70) throw Error("Choose one column with 1 to 70 separated lines.");
  return spans.map(([a,b],i)=>{
    const pad=Math.max(2,Math.round((b-a)*.2));
    const t=Math.max(a-pad,i?(spans[i-1][1]+a)>>1:0),bot=Math.min(b+pad,i+1<spans.length?(b+spans[i+1][0])>>1:h);
    return [Math.max(0,Math.min(...left.slice(a,b))-pad),t,Math.min(w,Math.max(...right.slice(a,b))+pad),bot];
  });
}
async function api(path,body){
  if(path.startsWith("demo?"))return bundle.demos[path.split("=")[1]];
  const file=body.get("file"), img=await sourceImage(file);
  if(path==="preview"){
    const k=Math.min(1,1350/img.width,1400/img.height);
    const preview=surface(Math.max(1,Math.round(img.width*k)),Math.max(1,Math.round(img.height*k)));
    preview.drawImage(img,0,0,preview.canvas.width,preview.canvas.height);
    img.close();
    return {image:preview.canvas.toDataURL(),count:1,page:1};
  }
  const mode=body.get("mode"), names=bundle.modes[mode];
  const [x,y,u,v]=["x","y","u","v"].map((key,i)=>Math.round((body.has(key)?Number(body.get(key)):Number(i>1))*(i%2?img.height:img.width)));
  const w=u-x, h=v-y;
  if(Math.min(w,h)<7)throw Error("Drag a larger rectangle.");
  const ctx=surface(w,h);
  ctx.drawImage(img,x,y,w,h,0,0,w,h);
  img.close();
  const boxes=mode==="column"?segments(ctx.getImageData(0,0,w,h).data,w,h):[[0,0,w,h]];
  const worker=await getReader(),rows=[];
  for(const [l,t,r,b] of boxes){
    const W=r-l,H=b-t;
    const k=Math.min(1,1600/W,240/H), thumb=surface(Math.max(1,Math.round(W*k)),Math.max(1,Math.round(H*k)));
    thumb.drawImage(ctx.canvas,l,t,W,H,0,0,thumb.canvas.width,thumb.canvas.height);
    $("run").textContent="Reading "+(rows.length+1)+" of "+boxes.length;
    const pixels=ctx.getImageData(l,t,W,H).data;
    const readers=await ask(worker,{pixels,w:W,h:H,names},[pixels.buffer]);
    const texts=Object.values(readers).map(z=>z.text);
    const digits=new Set(texts.map(s=>(s.match(/[0-9]+/g)||[]).join(" ")));
    const flag=!texts[0]?"Blank reading":digits.size>1?"Check digits":new Set(texts).size>1?"Check text":"";
    rows.push({index:rows.length,source:"Page 1",box:[x+l,y+t,x+r,y+b],image:thumb.canvas.toDataURL(),readers,flag});
  }
  let hash;
  if(self.crypto?.subtle){
    const bytes=await crypto.subtle.digest("SHA-256",await file.arrayBuffer());
    hash=Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,"0")).join("");
  }else hash=Date.now();
  return {rows,mode,primary:names[0],key:[bundle.version,mode,hash,x,y,u,v].join(":")};
}
