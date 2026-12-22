import fs from 'node:fs/promises';import path from 'node:path';import {pathToFileURL} from 'node:url';
const root=process.cwd(),work=path.resolve('.varkt_revision'),runtime=path.dirname(path.dirname(process.execPath));
const {PresentationFile,FileBlob}=await import(pathToFileURL(path.join(runtime,'node_modules/@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const skill='C:/Users/sprite/.codex/plugins/cache/openai-primary-runtime/presentations/26.1221.11919/skills/presentations';
const helper=await import(pathToFileURL(path.join(skill,'container_tools/artifact_tool_utils.mjs')).href);
const original=path.resolve('output/presentation/VARKT_Columbia_STS-1_Защита.pptx');
const d=await PresentationFile.importPptx(await FileBlob.load(original));
const slides=d.slides.items;
const meta=JSON.parse(await fs.readFile(path.join(work,'formulas2','meta.json'),'utf8'));
const pos=(left,top,width,height)=>({left,top,width,height});
const invisible={style:'solid',fill:'none',width:0};
const C={navy:'#10253C',blue:'#2266A8',light:'#F3F6F9',muted:'#50677D',line:'#CBD8E3'};
async function rec(i){return (await d.inspect({select:`$.slides[${i}].elements[*]`,include:['id','name','text','position','kind']})).records}
function rm(a){d.delete(a.map(r=>r.id))}
function rect(s,x,y,w,h,fill){return s.shapes.add({name:'Фон формулы',geometry:'rect',position:pos(x,y,w,h),fill,line:invisible})}
function text(s,name,value,x,y,w,h,sz=18,bold=false,color=C.navy){
 const sh=s.shapes.add({name,geometry:'textbox',position:pos(x,y,w,h),fill:'none',line:invisible});sh.text=value;sh.text.style={typeface:'Arial',fontSize:sz+'pt',bold,color,alignment:'left',verticalAlignment:'top',autoFit:'none',wrap:'square',insets:0};return sh;
}
async function blob(s,file,alt,x,y,w,h){const b=await fs.readFile(file);s.images.add({name:alt,blob:b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),contentType:'image/png',alt,fit:'contain',position:pos(x,y,w,h)})}
async function formula(s,key,x,y,w,h,scale=null,center=false){
 const q=meta[key],sc=scale??Math.min(w/q.width,h/q.height),ww=q.width*sc,hh=q.height*sc;
 await blob(s,path.resolve(q.file),q.latex,x+(center?(w-ww)/2:0),y+(h-hh)/2,ww,hh);
}
{
 const s=slides[3],a=await rec(3),m=a.filter(r=>r.kind==='image'&&r.position.top<150);
 if(m.length!==1)throw Error('state image mismatch');rm(m);
 await formula(s,'state',400,102,795,47);
}
{
 const s=slides[4],a=await rec(4);
 rm(a.filter(r=>r.position.top>=165&&r.position.top<650));
 text(s,'Panel heading','Четыре оценки производных',62,172,615,40,22,true,C.blue);
 const sc=Math.min(585/Math.max(...['k1','k2','k3','k4'].map(k=>meta[k].width)),64/Math.max(...['k1','k2','k3','k4'].map(k=>meta[k].height)));
 for(let i=0;i<4;i++){await formula(s,'k'+(i+1),65,218+i*70,600,63,sc)}
 rect(s,62,503,615,77,C.navy);await formula(s,'rk4',75,508,589,66,null,true);
 text(s,'Уточнение шага','На границах режимов и при отделениях шаг дополнительно делится.',62,592,620,60,17,false,C.muted);
 await blob(s,path.join(work,'formulas2','screenshot.png'),'Функция simulate() из physics.py',700,158,518,490);
}
{
 const s=slides[10],a=await rec(10),m=a.filter(r=>r.kind==='image');
 if(m.length!==1)throw Error('thrust image mismatch');rm(m);
 await formula(s,'recover',830,474,380,61);
}
const draft=path.join(work,'candidate2.pptx');await (await PresentationFile.exportPptx(d)).save(draft);
const destDir=path.resolve('output/presentation/revision2');await fs.mkdir(destDir,{recursive:true});
const final=path.join(destDir,'VARKT_Columbia_STS-1_Защита.pptx');
const python=path.join(path.dirname(runtime),'python','python.exe');
process.env.RUNTIME_NODE_MODULES=path.join(runtime,'node_modules');process.env.RUNTIME_PYTHON=python;
const nativeLink=fs.link;fs.link=async(a,b)=>{try{return await nativeLink(a,b)}catch(e){if(e.code!=='EPERM')throw e;return await fs.copyFile(a,b,fs.constants.COPYFILE_EXCL)}};
const res=await helper.finalizePresentation({workspaceDir:root,candidatePath:draft,finalPath:final,pythonExecutable:python,integrityValidatorPath:path.join(skill,'container_tools','inspect_presentation_package_integrity.py'),layoutValidatorPath:path.join(skill,'container_tools','inspect_presentation_layout_geometry.py'),layoutArgs:['--expected-slide-size-emu','12192000,6858000','--cover-role','preserve'],sourcePresentationPath:original,explicitTotalSlideCount:14,requiredNativeTableOwnerSlides:[],requiredNativeChartOwnerSlides:[],fontPolicy:{basis:'design',families:['Arial']},verifyArtifactToolImport:true,receiptPath:path.join(work,'validation-revision2.json')});
console.log('Finalized',res.finalPath,res.packageIntegrity.status,res.presentationLayout.finding_count);
const reopened=await PresentationFile.importPptx(await FileBlob.load(final));
const rd=path.join(work,'render2');await fs.mkdir(rd,{recursive:true});
for(let i=0;i<reopened.slides.items.length;i++){const png=await reopened.export({slide:reopened.slides.items[i],format:'png',scale:1});await fs.writeFile(path.join(rd,'slide-'+String(i+1).padStart(2,'0')+'.png'),new Uint8Array(await png.arrayBuffer()))}
console.log('Reopened and rendered',reopened.slides.items.length);
