import fs from 'node:fs/promises';import path from 'node:path';import {pathToFileURL} from 'node:url';
const root=process.cwd(),work=path.resolve('.varkt_revision'),runtime=path.dirname(path.dirname(process.execPath));
const {PresentationFile,FileBlob}=await import(pathToFileURL(path.join(runtime,'node_modules/@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const skill='C:/Users/sprite/.codex/plugins/cache/openai-primary-runtime/presentations/26.1221.11919/skills/presentations';
const helper=await import(pathToFileURL(path.join(skill,'container_tools/artifact_tool_utils.mjs')).href);
const original=path.resolve('output/presentation/VARKT_Columbia_STS-1_Защита.pptx');
const d=await PresentationFile.importPptx(await FileBlob.load(original));
const slides=d.slides.items.slice();
const meta=JSON.parse(await fs.readFile(path.join(work,'formulas3','meta.json'),'utf8'));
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
// Update force formulas and mass derivative.
{
 const s=slides[2],a=await rec(2);
 d.resolve(a.find(r=>r.name==='Title').id).text='Основные физические силы';
 d.resolve(a.find(r=>r.name==='Subtitle').id).text='Уравнение Мещерского для тела переменной массы';
 const imgs=a.filter(r=>r.kind==='image'&&r.position.top>465&&r.position.top<585);
 if(imgs.length!==2)throw Error('aero formulas mismatch '+imgs.length);
 rm(imgs);
 await formula(s,'density',62,488,600,62);
 await formula(s,'drag',693,485,525,70);
 const limit=a.find(r=>r.name==='Ограничения'||r.text?.startsWith('Кербин и воздух'));
 if(!limit)throw Error('missing assumptions');
 rm([limit]);
 text(s,'Атмосфера','При h ≥ 70 км плотность равна нулю. Подъёмная сила перпендикулярна скорости.',62,585,1156,58,17,false,C.muted);
}
{
 const s=slides[3],a=await rec(3);
 d.resolve(a.find(r=>r.name==='Title').id).text='Система дифференциальных уравнений';
 const m=a.filter(r=>r.kind==='image'&&r.position.top>490&&r.position.top<575);
 if(m.length!==1)throw Error('mass derivative mismatch');rm(m);
 await formula(s,'dm',82,502,710,62);
 const label=a.find(r=>r.text?.startsWith('Расход топлива по тяге'));
 if(label)d.resolve(label.id).text='Суммарный расход топлива';
}
// Renumber existing pages in advance of insertion.
for(let i=2;i<slides.length;i++){
 const a=await rec(i),n=a.find(r=>r.name==='Page number');
 if(n)d.resolve(n.id).text=String(i+2).padStart(2,'0');
}
// New coordinate geometry slide. Native circle, lines and labels remain editable.
const g=d.slides.add();g.background.fill='#FFFFFF';
rect(g,0,0,1280,12,C.navy);rect(g,0,12,215,5,'#D67A2B');
text(g,'Title','Система координат и геометрия',62,43,1155,60,32,true);
text(g,'Subtitle','Плоскость xOy, начало координат в центре неподвижного Кербина',63,111,1155,48,17,false,C.muted);
rect(g,62,657,1156,1,C.line);
const pg=text(g,'Page number','03',1150,667,68,31,12,false,C.muted);pg.text.style={typeface:'Arial',fontSize:'12pt',alignment:'right',color:C.muted,insets:0};
const circle=g.shapes.add({name:'Кербин',geometry:'ellipse',position:pos(155,266,280,280),fill:'#EDF3F8',line:{style:'solid',fill:'#8FA9BF',width:2}});
function line(s,name,x1,y1,x2,y2,color,width=2){
 const l=Math.min(x1,x2),t=Math.min(y1,y2),w=Math.max(1,Math.abs(x2-x1)),h=Math.max(1,Math.abs(y2-y1));
 return s.shapes.add({name,geometry:'custom',position:pos(l,t,w,h),fill:'none',line:{style:'solid',fill:color,width},customPaths:[{width:w,height:h,commands:[{moveTo:{x:x1-l,y:y1-t}},{lineTo:{x:x2-l,y:y2-t}}]}]});
}
const ox=295,oy=406,px=470,py=226,dist=Math.hypot(px-ox,py-oy),ix=ox+(px-ox)*140/dist,iy=oy+(py-oy)*140/dist;
line(g,'Ось x',94,oy,545,oy,'#849CB1',2);line(g,'Ось y',ox,569,ox,186,'#849CB1',2);
line(g,'Стрелка x',545,oy,534,oy-6,'#849CB1',2);line(g,'Стрелка x',545,oy,534,oy+6,'#849CB1',2);
line(g,'Стрелка y',ox,186,ox-6,197,'#849CB1',2);line(g,'Стрелка y',ox,186,ox+6,197,'#849CB1',2);
line(g,'Радиус R',ox,oy,ix,iy,C.blue,4);line(g,'Высота h',ix,iy,px,py,'#D67A2B',4);
g.shapes.add({name:'Точка P',geometry:'ellipse',position:pos(px-6,py-6,12,12),fill:C.navy,line:invisible});
g.shapes.add({name:'Центр O',geometry:'ellipse',position:pos(ox-4,oy-4,8,8),fill:C.navy,line:invisible});
text(g,'Метка x','x',552,390,40,32,18,true,C.muted);text(g,'Метка y','y',307,175,40,32,18,true,C.muted);
text(g,'Метка O','O',260,420,40,32,18,true,C.navy);
text(g,'Точка','P(x, y)',478,201,125,36,19,true,C.navy);
text(g,'Радиус','Rₖ',305,324,60,36,20,true,C.blue);
text(g,'Высота','h',440,277,50,32,20,true,'#D67A2B');
text(g,'Метка схемы','Кербин (схема не в масштабе)',92,586,465,40,16,false,C.muted);
rect(g,627,185,1,438,C.line);
text(g,'Panel heading','Расстояние от центра',670,188,548,42,22,true);
await formula(g,'radius',670,232,525,78);
text(g,'Panel heading','Высота над поверхностью',670,341,548,42,22,true);
await formula(g,'h',670,385,525,74);
await formula(g,'planetRadius',670,462,525,55);
text(g,'Допущения','Кербин и воздух неподвижны. Вращение корпуса и боковое движение не учитываются.',670,539,548,94,17,false,C.muted);
g.speakerNotes.text=helper.makeSpeakerNotesParagraphs({cues:['Радиус-вектор определяет расстояние от центра Кербина. Высота равна разности этого расстояния и радиуса планеты.'],sources:['model/physics.py: snapshot(), derivatives(); model/data.py: R.']});
const ids=slides.map(s=>s.id);ids.splice(2,0,g.id);d.slides.reorder(ids);

const draft=path.join(work,'candidate3.pptx');await (await PresentationFile.exportPptx(d)).save(draft);
const destDir=path.resolve('output/presentation/revision3-final');await fs.mkdir(destDir,{recursive:true});
const final=path.join(destDir,'VARKT_Columbia_STS-1_Защита.pptx');
const python=path.join(path.dirname(runtime),'python','python.exe');
process.env.RUNTIME_NODE_MODULES=path.join(runtime,'node_modules');process.env.RUNTIME_PYTHON=python;
const nativeLink=fs.link;fs.link=async(a,b)=>{try{return await nativeLink(a,b)}catch(e){if(e.code!=='EPERM')throw e;return await fs.copyFile(a,b,fs.constants.COPYFILE_EXCL)}};
const res=await helper.finalizePresentation({workspaceDir:root,candidatePath:draft,finalPath:final,pythonExecutable:python,integrityValidatorPath:path.join(skill,'container_tools','inspect_presentation_package_integrity.py'),layoutValidatorPath:path.join(skill,'container_tools','inspect_presentation_layout_geometry.py'),layoutArgs:['--expected-slide-size-emu','12192000,6858000','--cover-role','preserve'],sourcePresentationPath:original,explicitTotalSlideCount:15,requiredNativeTableOwnerSlides:[],requiredNativeChartOwnerSlides:[],fontPolicy:{basis:'design',families:['Arial']},verifyArtifactToolImport:true,receiptPath:path.join(work,'validation-revision3-final.json')});
console.log('Finalized',res.finalPath,res.packageIntegrity.status,res.presentationLayout.finding_count);
const reopened=await PresentationFile.importPptx(await FileBlob.load(final));
const rd=path.join(work,'render3');await fs.mkdir(rd,{recursive:true});
for(let i=0;i<reopened.slides.items.length;i++){const png=await reopened.export({slide:reopened.slides.items[i],format:'png',scale:1});await fs.writeFile(path.join(rd,'slide-'+String(i+1).padStart(2,'0')+'.png'),new Uint8Array(await png.arrayBuffer()))}
console.log('Reopened and rendered',reopened.slides.items.length);
