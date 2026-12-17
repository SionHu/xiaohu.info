import {HandLandmarker,ObjectDetector,FilesetResolver} from './vision/vision_bundle.mjs'
export async function scan(video,progress,signal){
 signal?.throwIfAborted()
 const wasm=await FilesetResolver.forVisionTasks(new URL('./vision',location.href).href)
 const detector=await ObjectDetector.createFromOptions(wasm,{baseOptions:{modelAssetPath:'./vision/detector.tflite'},scoreThreshold:.21,maxResults:20})
 const hand=await HandLandmarker.createFromOptions(wasm,{baseOptions:{modelAssetPath:'./vision/hand.task'},numHands:2,minHandDetectionConfidence:.28,minHandPresenceConfidence:.3})
 const frames=[],canvas=document.createElement('canvas'),ctx=canvas.getContext('2d',{willReadFrequently:true})
 const scale=Math.min(1,640/Math.max(video.videoWidth,video.videoHeight))
 const w=canvas.width=Math.round(video.videoWidth*scale),h=canvas.height=Math.round(video.videoHeight*scale)
 try{
  for(let i=0;i/6<video.duration-.01;i++){
   signal?.throwIfAborted()
   const t=i/6
   await new Promise((ok,fail)=>{
    const clean=()=>{clearTimeout(timer);signal?.removeEventListener('abort',cancel)}
    const cancel=()=>{clean();fail(Error('Cancelled'))}
    const timer=setTimeout(()=>{clean();fail(Error('Could not seek this video. Try an H.264 MP4.'))},15000)
    signal?.addEventListener('abort',cancel)
    video.onseeked=()=>{clean();ok()}
    video.onerror=()=>{clean();fail(Error('Video decode failed'))}
    video.currentTime=t
   })
   ctx.drawImage(video,0,0,w,h)
   const hands=hand.detect(canvas).landmarks.map(m=>[0,4,5,8,9,12,17,20].map(k=>[m[k].x,m[k].y]))
   const boxes=detector.detect(canvas).detections.map(({boundingBox:b,categories:[c]})=>({label:c.categoryName,score:c.score,x:(b.originX+b.width/2)/w,y:(b.originY+b.height/2)/h,w:b.width/w,h:b.height/h})).filter(b=>b.label!=='person')
   frames.push({t,hands,boxes})
   progress?.(t/video.duration,frames.at(-1))
  }
 }finally{detector.close();hand.close();video.onseeked=video.onerror=null}
 return frames
}
