// Optional browser regression test. Run after npm install --no-save playwright.
const {chromium} = require('playwright')
const {pathToFileURL} = require('node:url')
const assert = require('node:assert/strict')
async function main(){
  const browser = await chromium.launch({channel:'chrome'})
  try {
    const p = await browser.newPage()
    const errors = []
    p.on('pageerror',e=>errors.push(e.message))
    p.setDefaultTimeout(4000)
    await p.goto(pathToFileURL('demo/index.html').href)
    for(const width of [1440,1024,820,768,390,320]){
      await p.setViewportSize({width,height:900})
      await p.screenshot({path:'output/playwright/'+width+'.png'})
      assert(await p.evaluate(()=>document.body.scrollWidth <= innerWidth),'overflow '+width)
    }
    const button = name=>p.getByRole('button',{name,exact:true})
    await button('app.py').click()
    assert.match(await p.locator('dialog').innerText(),/make_response/)
    await button('关闭').click()
    await button('50 次').click()
    await p.getByRole('combobox').selectOption({label:'Requests'})
    await button('文件分析').click()
    await p.getByRole('searchbox').fill('models')
    assert.equal(await p.locator('main tbody tr').count(),1)
    assert.match(await p.locator('main tbody').innerText(),/189/)
    const wait = p.waitForEvent('download')
    await p.locator('#export').click()
    const csv = require('node:fs').readFileSync(await (await wait).path(),'utf8')
    assert.match(csv,/models.py/)
    assert(!csv.includes('sessions.py'))
    await button('协作关系').click()
    assert(await p.locator('main table').count()===2)
    await button('实验对比').click()
    assert.equal(await p.locator('main table').first().locator('tbody tr').count(),6)
    await button('指标说明').click()
    assert(await p.locator('dialog').isVisible())
    assert.deepEqual(errors,[])
    console.log('PASS Chrome offline regression')
  } finally {await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})

