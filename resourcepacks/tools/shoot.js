const { chromium } = require('playwright'); const fs=require('fs'); const path=require('path');
const RP=__dirname+'/../equinox-armory-resourcepack/assets/equinox';
const d=p=>'data:image/png;base64,'+fs.readFileSync(path.join(RP,p)).toString('base64');
const out=process.argv[2];
(async()=>{ const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']}); const pg=await b.newPage({viewport:{width:600,height:760}});
  pg.on('console',m=>console.log('console:',m.text())); pg.on('pageerror',e=>console.log('err:',e.message));
  await pg.goto('http://localhost:8765/index.html'); await pg.waitForFunction('window.ready');
  const sets={voidreaper:[0x7a4ae0,0x2fa88a,false,null],gravewarden:[0x5e34c8,0xc23a3a,true,'gravewarden_hood'],corsair:[0xb3262e,0x2a63c8,true,'corsair_hat']};
  for(const [s,[col,alt,h3,helm]] of Object.entries(sets)){
    const armor={hu:d(`textures/entity/equipment/humanoid/${s}.png`),huDye:d(`textures/entity/equipment/humanoid/${s}_cloth.png`),
      lg:d(`textures/entity/equipment/humanoid_leggings/${s}.png`),lgDye:d(`textures/entity/equipment/humanoid_leggings/${s}_cloth.png`),helm3d:h3};
    if(h3){ armor.helmTex=d(`textures/item/${helm}_3d.png`); armor.helmModel=JSON.parse(fs.readFileSync(path.join(RP,`models/item/${helm}_3d.json`))); }
    for(const [v,c] of [['front',col],['back',col],['side',col],['dyed',alt]]){
      await pg.evaluate(cfg=>window.render(cfg),{armor,color:c,view:v==='dyed'?'front':v});
      await pg.locator('#c').screenshot({path:`${out}/${s}_${v}.png`}); } }
  await pg.evaluate(cfg=>window.renderItem(cfg),{tex:d('textures/item/void_glaive_3d.png'),model:JSON.parse(fs.readFileSync(path.join(RP,'models/item/void_glaive_3d.json'))),rz:-0.6});
  await pg.locator('#c').screenshot({path:`${out}/glaive.png`});
  await b.close(); })();
