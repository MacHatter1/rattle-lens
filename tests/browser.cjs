'use strict'
const {before,after,test}=require('node:test')
const assert=require('node:assert/strict')
const path=require('node:path')
const {readFile}=require('node:fs/promises')
const {pathToFileURL}=require('node:url')
const {AxeBuilder}=require('@axe-core/playwright')
const {chromium,webkit,firefox}=require('playwright')

const engine=process.env.LENS_BROWSER || 'chromium'
const file=pathToFileURL(path.resolve(__dirname,'../demo.html')).href
const btn=(page,name)=>page.getByRole('button',{name,exact:typeof name==='string'})
const heading=(page,name)=>page.getByRole('heading',{name,exact:true})
const region=(page,name)=>page.getByRole('region',{name,exact:true})
const project=page=>page.getByRole('combobox',{name:'Project'})
let browser

before(async()=>{
  const options=engine==='chromium' && process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{}
  browser=await ({chromium,webkit,firefox})[engine].launch(options)
})
after(async()=>{await browser?.close()})

async function open(t,width=1320) {
  const context=await browser.newContext({offline:true,viewport:{width,height:840},reducedMotion:'reduce',hasTouch:width<800})
  const errors=[]
  t.after(async()=>{
    await context.close()
    assert.deepEqual(errors,[])
  })
  const page=await context.newPage()
  page.setDefaultTimeout(6500)
  page.on('pageerror',err=>errors.push(err.message))
  page.on('request',r=>{if (/^https?:/.test(r.url())) errors.push(r.url())})
  await page.goto(file)
  await btn(page,/duotone.*Show details/i).waitFor()
  return page
}
async function accessible(page) {
  // The stylesheet is embedded in the report. Do not issue a second XHR
  // against a user's local file through axe's CSS preloader.
  const report=await new AxeBuilder({page}).options({preload:false}).analyze()
  assert.deepEqual(report.violations.map(v=>[v.id,v.nodes[0].target]),[])
}

test('follow calls and proof inputs, inspect source and navigate history',async t=>{
  const p=await open(t)
  const map=region(p,'Inferred relationships')
  await heading(p,'duotone').waitFor()
  await btn(map,/adjust/i).click()
  await heading(p,'adjust').waitFor()
  await btn(map,/brighten/i).waitFor()
  await btn(map,/darken/i).waitFor()
  await btn(map,/spec.*adjusted/i).click()
  await heading(p,'adjusted').waitFor()
  await btn(p,'View source').click()
  const modal=p.getByRole('dialog')
  await modal.getByText(/adjusted x up down = min/).waitFor()
  await modal.getByRole('combobox',{name:'Jump to symbol'}).selectOption({label:'blend · 8'})
  await heading(p,'kernels/specs/Lib.antt').waitFor()
  await btn(p,'On map').click()
  await heading(p,'blend').waitFor()
  await btn(p,'Previous symbol').click()
  await heading(p,'adjusted').waitFor()
  await btn(p,'Next symbol').click()
  await heading(p,'blend').waitFor()
  await btn(p,'Zoom in').click()
  await btn(p,/Reset zoom.*110%/).click()
  await btn(p,/Reset zoom.*100%/).waitFor()
  await btn(p,'Fit graph').click()
})

test('review shortest paths, project markers and attached evidence',async t=>{
  const p=await open(t)
  await btn(p,/^Evidence/).click()
  await p.getByText(/Bazel success message/).waitFor()
  await p.getByText('Read artifact text').click()
  await p.getByText(/Checking the verdict of/).waitFor()
  await p.keyboard.press('Escape')
  await btn(p,'Impact').click()
  const list=region(p,'Impact')
  await list.getByText('main → render → pixel → duotone',{exact:true}).waitFor()
  await btn(list,'Depends on').click()
  await list.getByText('duotone → adjust → brighten',{exact:true}).waitFor()
  assert.equal(await list.getByText('default_tactic').count(),0)
  await project(p).selectOption({label:'Meter fixture'})
  await btn(p,/Trust.*5/).click()
  await heading(p,'Trust review').waitFor()
  await btn(p,/Excluded module/).waitFor()
  await btn(p,/Allowed axiom/).waitFor()
  await btn(p,/Foreign import/).click()
  await heading(p,'read_raw').waitFor()
  await p.getByText('Foreign import',{exact:true}).waitFor()
  await btn(p,/^Evidence/).click()
  await heading(p,'Compiler evidence').waitFor()
  await p.getByText(/No build log or verdict artifact/).waitFor()
  await p.keyboard.press('Escape')
  await btn(p,/^Source map/).click()
  await heading(p,'Reading this map').waitFor()
})

test('keyboard search, filters and empty states',async t=>{
  const p=await open(t)
  await p.keyboard.press('/')
  const search=p.getByRole('searchbox')
  assert.ok(await search.evaluate(node=>node===document.activeElement))
  await search.fill('not a symbol')
  await btn(p,'Clear filters').click()
  await p.getByRole('combobox',{name:'Filter symbols'}).selectOption('missing')
  const rail=p.getByRole('complementary',{name:'Symbols'})
  assert.equal(await rail.getByRole('button').count(),8)
  await search.fill('coordinate')
  await btn(rail,/coordinate/).click()
  await heading(p,'coordinate').waitFor()
  await p.getByText(/No explicit clauses/).waitFor()
})

test('download, validate and reopen local JSON without evaluating source text',async t=>{
  const p=await open(t)
  const waiting=p.waitForEvent('download')
  await btn(p,'Save JSON').click()
  const download=await waiting
  const snapshot=JSON.parse(await readFile(await download.path(),'utf8'))
  assert.equal(snapshot.schema,'rattle-lens/1')
  assert.equal(snapshot.items[snapshot.focus].name,'duotone')
  await btn(p,'Open scan').click()
  const input=p.getByLabel('Choose a scan JSON')
  await input.setInputFiles({name:'bad.json',mimeType:'application/json',buffer:Buffer.from('{"schema":"unknown"}')})
  await p.getByRole('alert').waitFor()
  snapshot.name='From disk'
  snapshot.items[snapshot.focus].name='<img src=x onerror=alert(1)>'
  await input.setInputFiles({name:'map.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(snapshot))})
  await heading(p,snapshot.items[snapshot.focus].name).waitFor()
  assert.equal(await p.locator('img').count(),0)
  await project(p).selectOption({label:'Image pipeline'})
  await heading(p,'duotone').waitFor()
})

test('small screens, touch and panels',async t=>{
  const p=await open(t,390)
  for (const width of [320,390,820,1024,1360,390]) {
    await p.setViewportSize({width,height:800})
    await btn(p,/duotone.*Show details/i).waitFor()
    const dimensions=await p.evaluate(()=>[document.documentElement.scrollWidth,innerWidth])
    assert.equal(dimensions[0],dimensions[1])
  }
  await btn(p,'Symbols').tap()
  await btn(p,/Function brighten/i).tap()
  await btn(p,'Details').tap()
  await heading(p,'brighten').waitFor()
  await btn(p,'View source').tap()
  await p.getByRole('dialog').waitFor()
  await btn(p,'Close').tap()
  await btn(p,'Explore').tap()
  await btn(p,/brighten.*Show details/i).waitFor()
})

test('accessibility on map, source, evidence, impact, trust and mobile panels',async t=>{
  const p=await open(t)
  await accessible(p)
  await btn(p,'View source').click()
  await accessible(p)
  await p.keyboard.press('Escape')
  await btn(p,/^Evidence/).click()
  await accessible(p)
  await p.keyboard.press('Escape')
  await btn(p,'Impact').click()
  await accessible(p)
  await project(p).selectOption({label:'Meter fixture'})
  await btn(p,/Trust.*5/).click()
  await accessible(p)
  await p.setViewportSize({width:390,height:844})
  for(const panel of ['Symbols','Details','Explore']) {
    await btn(p,panel).click()
    await accessible(p)
  }
})
