// Runs only inside the isolated browser test. No microphone, no audio device output.
async ({mode, auth, grant, session, question, interrupt, proxy}) => {
  const zero = performance.now(), now = () => Math.round((performance.now()-zero)*10)/10;
  const ctx = new AudioContext({sampleRate:48000});
  await ctx.resume();
  const r = window.result = {events:[], status:[], usage:[], transcript:[], reply:[]};
  let turns=0, talking=0, barge=false, scheduled=[], next=0;
  const pc = mode==="sdp"?new RTCPeerConnection({iceServers:[]}):null;
  const dst=ctx.createMediaStreamDestination();
  const gate=ctx.createGain(), listener=ctx.createScriptProcessor(512,1,1);
  // The same decoded PCM observer is used for A and B. ScriptProcessor outputs silence.
  gate.connect(listener);listener.connect(ctx.destination);
  const stream=new MediaStream();
  const refs=window.lab={ctx,pc,listener,gate,stream,dst};
  const pcm = s=>new Int16Array(Uint8Array.from(atob(s),x=>x.charCodeAt(0)).buffer);
  function buffer(data,hz){
    const buf=ctx.createBuffer(1,data.length,hz);
    buf.copyToChannel(Float32Array.from(data,x=>x/32768),0);
    return buf;
  }
  const delay=t=>new Promise(f=>setTimeout(f,Math.max(0,t)));
  const sq=a=>a.reduce((s,x)=>s+x*x,0)/a.length;
  function mute(){
    if(r.mute!==undefined)return;
    r.mute=now();
    gate.gain.value=0;
    for(const p of scheduled)p.stop();
    scheduled=[];next=0;
  }
  async function utter(data,second){
    const t0=now(),start=ctx.currentTime;
    const voiceOnset=data.findIndex(x=>Math.abs(x)>500)/16;
    if(second)r.barge=t0+voiceOnset;
    if(pc) {
      const src=ctx.createBufferSource();
      src.buffer=buffer(data,16000);src.connect(dst);src.start(start);
      refs.src=src;
    }
    // Thresholded first two active 20 ms blocks trigger a local pause on interruption.
    let voiced=0;
    for(let off=0;off<data.length;off+=320){
      let part=data.subarray(off,off+320);
      await delay(t0+(off+part.length)/16-now());
      if(second && !r.mute){
        voiced=sq(part)>150*150?voiced+1:0;
        if(voiced>=2)mute();
      }
      if(!pc&&refs.ws.readyState===1)refs.ws.send(part);
    }
    if(second)r.end2=now();else r.end1=now();
    // Keep silence on the relay track until endpoint detection emits speech_stopped.
    if(!pc){
      let until=now()+2300;
      while(now()<until && !(second?r.stop2:r.stop1)&&refs.ws.readyState===1){
        refs.ws.send(new Int16Array(320));await delay(20);
      }
    }
  }
  listener.onaudioprocess=e=>{
    const x=e.inputBuffer.getChannelData(0);
    if(sq(x)<(150/32768)**2)return;
    if(!barge && r.end1){
      barge=true;r.sound1=now();
      setTimeout(()=>utter(pcm(interrupt),true).catch(ex=>r.err=ex.name),200);
    }
    if(r.mute && !r.response2)r.residual=now();
    if(r.response2 && !r.sound2)r.sound2=now();
  };
  function output(bytes){
    if(r.mute&&!r.response2)return;
    const s=ctx.createBufferSource();s.buffer=buffer(new Int16Array(bytes),24000);
    s.connect(gate);const t=Math.max(ctx.currentTime+.02,next);
    s.start(t);next=t+s.buffer.duration;scheduled.push(s);
  }
  async function event(e){
    const k=e.type,t=now();
    if(!k.endsWith(".delta"))r.events.push([k,t]);
    if(k==="error"){r.err="provider";return}
    if(k==="session.updated"&&!r.ready){
      r.ready=t;
      if(pc)await refs.sender.replaceTrack(dst.stream.getAudioTracks()[0]);
      await delay(300);
      await utter(pcm(question),false);
    }
    if(k==="input_audio_buffer.speech_started"&&r.barge)r.recognized??=t;
    if(k==="input_audio_buffer.speech_stopped"){if(!r.stop1)r.stop1=t;else r.stop2=t}
    if(k==="response.created"){
      turns++;
      if(turns===2){
        r.response2=t;
        if(!r.end2){r.err="premature_turn";return}
        gate.gain.value=1;
      }
      if(turns>2)r.err="extra_response";
    }
    if(k==="conversation.item.input_audio_transcription.completed")r.transcript.push(e.transcript);
    if(k==="response.audio_transcript.done")r.reply.push(e.transcript?.slice(0,180));
    if(k==="response.done"){
      r.status.push(e.response.status);
      r.usage.push(e.response.usage||null);
      if(e.response.status==="cancelled")r.cancel??=t;
      if(r.status.length===2)r.done=t;
    }
  }
  if(!pc){
    let ws=refs.ws=new WebSocket("ws://"+location.host+"/pcm");
    ws.binaryType="arraybuffer";
    ws.onopen=()=>ws.send(JSON.stringify({auth,grant}));
    ws.onmessage=({data})=>{
      if(typeof data==="string")event(JSON.parse(data)).catch(e=>r.err=e.name);
      else output(data);
    };
    ws.onclose=e=>{if(!r.done)r.err="relay_close_"+e.code};
    ws.onerror=()=>r.err="relay_error";
    return;
  }
  refs.sender=pc.addTransceiver("audio",{direction:"sendrecv"}).sender;
  pc.ontrack=({track})=>{
    stream.addTrack(track);
    const el=document.createElement("audio");el.autoplay=true;el.muted=true;el.srcObject=stream;document.body.append(el);
    refs.audio=ctx.createMediaStreamSource(stream);
    refs.audio.connect(gate);
  };
  let ch, sent=false;
  function configure(){
    if(!sent&&ch&&ch.readyState==="open"&&pc.connectionState==="connected"){
      sent=true; ch.send(JSON.stringify({type:"session.update",event_id:"evt_"+Date.now(),session}));
    }
  }
  function bind(channel){
    channel.onopen=configure;
    channel.onmessage=async({data})=>{
      try{
        if(typeof data!=="string")data=data instanceof Blob?await data.text():new TextDecoder().decode(data);
        const e=JSON.parse(data);
        if(e.type==="session.created"){ch=channel;configure()}
        await event(e);
      }catch(x){r.err=x.name}
    };
  }
  pc.onconnectionstatechange=()=>{r.connection=pc.connectionState;configure();if(pc.connectionState==="failed")r.err="ice"};
  pc.ondatachannel=e=>bind(e.channel);
  bind(pc.createDataChannel("oai-events"));
  await pc.setLocalDescription(await pc.createOffer());
  for(let i=0;i<120 && pc.iceGatheringState!=="complete";i++)await delay(50);
  r.offer=now();
  const res=await fetch("/sdp",{method:"POST",headers:{"Content-Type":"application/sdp","X-Lab-Auth":auth,"X-Lab-Grant":grant},body:pc.localDescription.sdp});
  r.http=res.status;
  if(!res.ok){r.err="signal";return}
  let sdp=(await res.text()).trim().replace(/\r?\n/g,"\r\n")+"\r\n";
  r.answer=now();
  if(proxy)sdp=await window.routeUDP(sdp);
  await pc.setRemoteDescription({type:"answer",sdp});
  setTimeout(()=>{
    if(!r.ready && !r.err){r.err="session_not_ready";pc.close()}
  },9000);
}
