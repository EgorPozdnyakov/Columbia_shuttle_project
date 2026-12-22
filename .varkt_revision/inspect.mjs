import fs from 'node:fs/promises';import path from 'node:path';import {pathToFileURL} from 'node:url';
const {PresentationFile,FileBlob}=await import(pathToFileURL(path.join(path.dirname(path.dirname(process.execPath)),'node_modules/@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const d=await PresentationFile.importPptx(await FileBlob.load(path.resolve('output/presentation/VARKT_Columbia_STS-1_Защита.pptx')));
for(const i of [1,5,6,7,8,9]){
const r=await d.inspect({select:`$.slides[${i}].elements[*]`,include:['id','name','text','position','kind']});
console.log(i+1,JSON.stringify(r.records));
}

