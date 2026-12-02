// Exercise the staged center-ray picker against transparent consumables and barriers.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {execFileSync} = require('node:child_process');

const stage = path.resolve(process.argv[2]);
const esbuild = require(require.resolve('esbuild', {paths:[stage]}));
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'flex-focus-'));
const test = `
import assert from 'node:assert/strict';
import * as T from 'three';
import {sceneFocus} from './scene-focus.js';
const ui = () => ({classList:{contains:()=>false,toggle(){}}, textContent:'', hidden:true});
globalThis.document = {body:ui(),querySelector:ui};
const world = new T.Scene(), root = new T.Group(), camera = new T.PerspectiveCamera(50,1,.01,10);
world.add(root);
const targets = new Map();
function part(z,assetId,transmission,type) {
  const mesh = new T.Mesh(new T.PlaneGeometry(.1,.1),new T.MeshPhysicalMaterial({transmission}));
  mesh.position.z=z;root.add(mesh);
  if(assetId)targets.set(mesh,{assetId,object:mesh,title:assetId,[type]:{}});
  return mesh;
}
const pane=part(-.2,null,1), bottle=part(-.4,'clear-bottle',1,'entry'), rack=part(-.7,'rack',0,'entry');
const focus=sceneFocus({world,root,camera,resolveTarget:m=>targets.get(m),onSelect(){},onUse(){},actionFor:()=>'',titleFor:m=>m.title});
function hit(expected){focus.refresh();assert.equal(focus.inspect().target,expected);}
hit('clear-bottle');focus.choose();assert.equal(focus.inspect().selected,'clear-bottle');
bottle.visible=false;hit('rack');
targets.set(pane,{object:pane,assetId:'front-door',title:'door',rig:{}});hit('front-door');
targets.delete(pane);pane.material.transmission=0;hit(null);
console.log('4 center-ray cases passed');
`;
try {
  const out = path.join(temp,'focus.cjs');
  esbuild.buildSync({stdin:{contents:test,resolveDir:path.join(stage,'ui')},bundle:true,platform:'node',outfile:out,logLevel:'silent'});
  execFileSync(process.execPath,[out],{stdio:'inherit'});
} finally { fs.rmSync(temp,{recursive:true,force:true}); }
