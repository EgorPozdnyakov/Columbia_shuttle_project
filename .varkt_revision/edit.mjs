import fs from 'node:fs/promises';import path from 'node:path';import {pathToFileURL} from 'node:url';
const root=process.cwd(),work=path.resolve('.varkt_revision'),runtime=path.dirname(path.dirname(process.execPath));
const {PresentationFile,FileBlob}=await import(pathToFileURL(path.join(runtime,'node_modules/@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const skill='C:/Users/sprite/.codex/plugins/cache/openai-primary-runtime/presentations/26.1221.11919/skills/presentations';
const helper=await import(pathToFileURL(path.join(skill,'container_tools/artifact_tool_utils.mjs')).href);
const original=path.resolve('output/presentation/VARKT_Columbia_STS-1_Защита.pptx');
const d=await PresentationFile.importPptx(await FileBlob.load(original));
const old=d.slides.items.slice();const rec=[];
for(let i=0;i<old.length;i++){rec[i]=(await d.inspect({select:`$.slides[${i}].elements[*]`,include:['id','name','text','position','kind']})).records}
const C={navy:'#10253C',blue:'#2266A8',light:'#F3F6F9',muted:'#50677D',line:'#CBD8E3',orange:'#D67A2B',white:'#FFFFFF'};
const pos=(left,top,width,height)=>({left,top,width,height});
const invisible={style:'solid',fill:'none',width:0};
function text(s,name,value,x,y,w,h,sz=18,bold=false,color=C.navy,align='left'){
const sh=s.shapes.add({name,geometry:'textbox',position:pos(x,y,w,h),fill:'none',line:invisible});sh.text=value;sh.text.style={typeface:'Arial',fontSize:sz+'pt',bold,color,alignment:align,verticalAlignment:'top',autoFit:'none',wrap:'square',insets:0};return sh}
function rect(s,x,y,w,h,fill){return s.shapes.add({name:'Фон формулы',geometry:'rect',position:pos(x,y,w,h),fill,line:invisible})}
const meta=JSON.parse(await fs.readFile(path.join(work,'formulas','meta.json'),'utf8'));
async function formula(s,key,x,y,w,h,align='left'){
const q=meta[key], b=await fs.readFile(path.resolve(q.file));const sc=Math.min(w/q.width,h/q.height);const ww=q.width*sc,hh=q.height*sc;
s.images.add({name:'LaTeX '+key,blob:b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),contentType:'image/png',alt:q.latex,fit:'contain',position:pos(x+(align==='center'?(w-ww)/2:0),y+(h-hh)/2,ww,hh)})}
function one(i,name){const a=rec[i].filter(r=>r.name===name);if(a.length!==1)throw Error('name mismatch '+name+' '+a.length);return a[0]}
function set(i,name,value){d.resolve(one(i,name).id).text=value}
function remove(records){d.delete(records.map(r=>r.id))}
const order=[0,1,5,6,7,10,11,12,3,4,8,9,13,14];
// Page numbering, source footers removed; sources retained in speaker notes.
for(let i=0;i<old.length;i++){if(i===2)continue;const source=rec[i].filter(r=>r.name==='Source');if(source.length)remove(source);const page=rec[i].filter(r=>r.name==='Page number');if(page.length)d.resolve(page[0].id).text=String(order.indexOf(i)+1).padStart(2,'0')}
text(old[1],'Subtitle','Реальная миссия STS-1: первый орбитальный полёт Space Shuttle, 12–14 апреля 1981 года',62,111,1156,33,16,false,C.muted);
d.resolve(rec[1].find(r=>r.text==='Историческая и игровая часть').id).text='Игровая реализация';
d.resolve(rec[1].find(r=>r.text?.startsWith('Изучить STS-1')).id).text='Воссоздать компоновку Columbia и провести выведение в KSP.';
// Physical model: remove all former diagram/body shapes, retain title/subtitle and borders.
{
const s=old[5];remove(rec[5].filter(r=>r.position&&r.position.top>=170&&r.position.top<650));
rect(s,62,174,1156,86,C.light);await formula(s,'newton',84,186,1112,60,'center');
text(s,'Panel heading','Тяготение',62,284,545,36,21,true);
await formula(s,'gravity',62,319,405,66);
text(s,'Описание силы','Направлено к центру Кербина.',62,393,545,32,17,false,C.muted);
text(s,'Panel heading','Тяга двигателей',665,284,550,36,21,true);
await formula(s,'thrust',665,319,495,66);
text(s,'Описание силы','Зависит от удельного импульса и расхода топлива.',665,393,550,53,17,false,C.muted);
text(s,'Panel heading','Атмосфера и аэродинамика',62,451,1156,39,21,true);
await formula(s,'density',62,491,345,54);
await formula(s,'aero',448,481,760,78);
text(s,'Допущения','Кербин и воздух неподвижны. Выше 70 км плотность равна нулю. Вращение корпуса и боковое движение не учитываются.',62,589,1156,59,17,false,C.muted);
}
// Mathematical system
{
const s=old[6];set(6,'Subtitle','Пять переменных состояния:');await formula(s,'state',400,108,350,34);
const eq=rec[6].filter(r=>r.name==='Уравнение');if(eq.length!==5)throw Error('equations '+eq.length);
const ys=[175,256,337,418,499], names=['dx','dy','dvx','dvy','dm'];remove(eq);
for(let i=0;i<5;i++)await formula(s,names[i],82,ys[i]+3,710,62);
remove([one(6,'Условие отделения')]);
text(s,'Условие отделения','При отделении ступени:',62,601,320,36,17,true,C.blue);
await formula(s,'sep',376,588,360,56);
text(s,'Условие непрерывности','Координаты и скорость непрерывны.',747,601,470,39,17,true,C.blue);
}
// RK4
{
const s=old[7];set(7,'Subtitle','Базовый шаг интегрирования');await formula(s,'step',410,109,200,34);
const evals=rec[7].filter(r=>r.name==='Оценка');const expr=rec[7].filter(r=>r.name==='Формула');if(evals.length!==4||expr.length!==4)throw Error('rk4 shapes mismatch');
remove([...evals,...expr,one(7,'Итоговая формула')]);
const xs=[105,390,675,960];for(let i=0;i<4;i++){await formula(s,'k'+(i+1),xs[i]+84,253,54,54,'center');await formula(s,'f'+(i+1),xs[i]-19,i===0?356:330,260,i===0?37:90,'center')}
await formula(s,'rk4',90,505,1100,70,'center');
}
// Code and orbital speed
{
const s=old[8];const f=rec[8].find(r=>r.text?.startsWith('T = ma'));remove([f]);d.resolve(rec[8].find(r=>r.text==='Угол тяги').id).text='Вектор тяги';await formula(s,'recover',830,474,380,61);
}
{
const s=old[9];remove([one(9,'Наведение')]);text(s,'Довыведение','Довыведение:',62,606,190,43,17,true,C.blue);
await formula(s,'visviva',249,585,340,65);
text(s,'Расчёт','Расчёт импульса и времени работы OMS.',590,606,620,43,17,true,C.blue);
}
d.slides.delete(2);d.slides.reorder(order.map(i=>old[i].id));
const draft=path.join(work,'candidate.pptx');await (await PresentationFile.exportPptx(d)).save(draft);
const destDir=path.resolve('output/presentation/verified');await fs.mkdir(destDir,{recursive:true});
const final=path.join(destDir,'VARKT_Columbia_STS-1_Защита.pptx');
const python=path.join(path.dirname(runtime),'python','python.exe');
process.env.RUNTIME_NODE_MODULES=path.join(runtime,'node_modules');process.env.RUNTIME_PYTHON=python;
const nativeLink=fs.link;fs.link=async(a,b)=>{try{return await nativeLink(a,b)}catch(e){if(e.code!=='EPERM')throw e;return await fs.copyFile(a,b,fs.constants.COPYFILE_EXCL)}};
const res=await helper.finalizePresentation({workspaceDir:root,candidatePath:draft,finalPath:final,pythonExecutable:python,integrityValidatorPath:path.join(skill,'container_tools','inspect_presentation_package_integrity.py'),layoutValidatorPath:path.join(skill,'container_tools','inspect_presentation_layout_geometry.py'),layoutArgs:['--expected-slide-size-emu','12192000,6858000'],explicitTotalSlideCount:14,requiredNativeTableOwnerSlides:[],requiredNativeChartOwnerSlides:[],fontPolicy:{basis:'design',families:['Arial']},verifyArtifactToolImport:true,receiptPath:path.join(work,'validation-final.json')});
console.log('Finalized',res.finalPath,res.packageIntegrity.status,res.presentationLayout.finding_count);
const reopened=await PresentationFile.importPptx(await FileBlob.load(final));
const rd=path.join(work,'render');await fs.mkdir(rd,{recursive:true});
for(let i=0;i<reopened.slides.items.length;i++){const png=await reopened.export({slide:reopened.slides.items[i],format:'png',scale:1});await fs.writeFile(path.join(rd,'slide-'+String(i+1).padStart(2,'0')+'.png'),new Uint8Array(await png.arrayBuffer()))}
console.log('Reopened and rendered',reopened.slides.items.length);

