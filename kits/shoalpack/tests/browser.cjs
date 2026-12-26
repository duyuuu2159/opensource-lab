#!/usr/bin/env node
/* Validate an actual extracted collection. No HTTP server. */
'use strict';
const {chromium}=require('playwright-core');
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const {pathToFileURL,fileURLToPath}=require('node:url');
const base=path.resolve(process.argv[2]),out=path.resolve(process.argv[3]||'.qa');
const spec=JSON.parse(fs.readFileSync(path.join(base,'MANIFEST.json'),'utf8'));
const widths=[320,360,375,390,420,421,460,540,660,661,720,800,920,921,990,1030,1220,1440,1680];
(async()=>{
  fs.mkdirSync(out,{recursive:true});
  const b=await chromium.launch({executablePath:process.env.BROWSER_EXE||undefined,headless:true});
  try{
    const p=await b.newPage({locale:'zh-CN',offline:true,viewport:{width:1366,height:900}});
    const errors=[],network=[];
    p.on('pageerror',e=>errors.push(e.message));
    p.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
    p.on('request',r=>{if(/^https?:/.test(r.url()))network.push(r.url())});
    await p.goto(pathToFileURL(path.join(base,'index.html')).href);
    const links=await p.locator('a').evaluateAll(nodes=>nodes.map(node=>node.href));
    for(const url of links){
      const f=fileURLToPath(url);
      a.ok(f.startsWith(base+path.sep) && fs.statSync(f).isFile(),url);
    }
    a.equal(await p.locator('article').count(),spec.projects.length);
    for(const lang of ['zh-CN','en']){
      a.equal(await p.getAttribute('html','lang'),lang);
      await p.setViewportSize({width:1366,height:900});
      await p.screenshot({path:path.join(out,'desktop-'+lang+'.png')});
      for(const width of widths){
        await p.setViewportSize({width,height:840});
        const report=await p.evaluate(()=>[document.body.scrollWidth-innerWidth,
          ...[...document.querySelectorAll('article,.line,.actions,nav,.measures,h1,.controls,.wrap')].map(n=>n.scrollWidth-n.clientWidth).filter(v=>v>2)]);
        a.deepEqual(report,[0],width+' '+report.join(','));
        if(width===390)await p.screenshot({path:path.join(out,'phone-'+lang+'.png')});
      }
      await p.click('#language');
    }
    const item=spec.projects[0].name;
    for(const key of ['bytes','files','name']){
      await p.selectOption('#order',key);
      const expected=spec.projects.slice();
      if(key!=='name')expected.sort((a,b)=>b[key]-a[key]);
      a.deepEqual(await p.locator('article').evaluateAll(ns=>ns.map(n=>n.dataset.name)),expected.map(d=>d.name));
    }
    await p.keyboard.press('/');
    a.ok(await p.locator('#search').evaluate(n=>n===document.activeElement));
    await p.fill('#search',spec.projects[0].commit.toUpperCase());
    a.ok(await p.locator('article:visible').count()>=1);
    await p.keyboard.press('Escape');a.equal(await p.locator('#search').inputValue(),'');
    a.equal(await p.locator('article:visible').count(),spec.projects.length);
    await p.fill('#search',item.toUpperCase());
    a.ok(await p.locator('article:visible').count()>=1);
    await p.fill('#search','///');a.ok(await p.isVisible('#empty'));
    await p.fill('#search','');a.equal(await p.locator('article:visible').count(),spec.projects.length);
    a.deepEqual(errors,[]);a.deepEqual(network,[]);
    console.log('PASS:',spec.projects.length,'projects,',links.length,'local links,',widths.length,'widths in both languages; name/commit search, keyboard, three sorts, zero HTTP or browser errors.');
  }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
