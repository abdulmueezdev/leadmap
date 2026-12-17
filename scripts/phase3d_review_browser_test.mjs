import path from 'node:path';
import fs from 'node:fs/promises';
import os from 'node:os';
import { pathToFileURL } from 'node:url';
import puppeteer from 'puppeteer';

const root = process.cwd();
const chrome = process.env.PUPPETEER_EXECUTABLE_PATH || await puppeteer.executablePath();
const html = pathToFileURL(path.join(root, 'docs/engineering/review/phase3d-reviewer.html')).href;
const fixture = path.join(root, 'tests/fixtures/phase3d/review-packet.json');
const suppressedFixture = path.join(root, 'tests/fixtures/phase3d/suppressed-only-packet.json');
const browser = await puppeteer.launch({
  executablePath: chrome,
  headless: true,
  args: ['--no-first-run', '--disable-background-networking'],
});
try {
  const page = await browser.newPage();
  const requests = [];
  page.on('request', request => { if (!request.url().startsWith('file:') && !request.url().startsWith('blob:')) requests.push(request.url()); });
  await page.goto(html, {waitUntil: 'load'});
  const file = await page.$('#packet-file');
  await file.uploadFile(fixture);
  await page.waitForSelector('#review-layout:not(.hidden)');
  const caseButtons = await page.$$('#case-list button');
  if (caseButtons.length !== 2) throw new Error(`policy filtering expected 2 cases, got ${caseButtons.length}`);
  if (await page.$eval('#classification', el => el.value) !== '') throw new Error('review label was auto-created');
  if (!(await page.$eval('#case-view', el => el.innerText.includes('fixture.booking.unknown')))) throw new Error('evidence viewing did not render original observation');
  if (!(await page.$eval('#case-view a[href="https://example.org/fixture-home"]', el => el.rel.includes('noopener')))) throw new Error('permitted source link is not safely rendered');
  if (await page.$('#case-view a[href="https://10.0.0.1/admin"]')) throw new Error('private IP source link was rendered');

  await page.select('#cohort-filter', 'challenge');
  if (await page.$$eval('#case-list button', nodes => nodes.length) !== 1) throw new Error('cohort filter mixed review strata');
  await page.click('#case-list button');
  if (!(await page.$eval('#case-view', el => el.innerText.includes('Stale evidence warning')))) throw new Error('stale evidence warning was missing');
  await page.select('#cohort-filter', 'representative');
  await page.click('#case-list button');
  await page.$eval('#policy-confirm', el => { el.checked = true; el.dispatchEvent(new Event('change', {bubbles:true})); });
  await page.select('#classification', 'positive');
  await page.select('#reviewer-role', 'independent_reviewer');
  await page.select('#judgment-source', 'website_observation');
  await page.$eval('#reviewer-id', el => { el.value = '=formula-attacker'; el.dispatchEvent(new Event('input', {bubbles:true})); });
  await page.$eval('#rationale', el => { el.value = '=1+1 is fixture text, not a spreadsheet formula'; el.dispatchEvent(new Event('input', {bubbles:true})); });
  await page.click('#save-review');
  if (!(await page.$eval('#message', el => el.innerText.includes('saved locally')))) throw new Error('human review was not saved');
  if (!(await page.$eval('#case-view', el => el.innerText.includes('Local edit history (1 events)')))) throw new Error('recorded review was not appended to history');

  await page.select('#classification', 'ambiguous');
  await page.$eval('#rationale', el => { el.value = 'Identity remains uncertain after checking the permitted page.'; el.dispatchEvent(new Event('input', {bubbles:true})); });
  await page.click('#save-review');
  if (!(await page.$eval('#case-view', el => el.innerText.includes('Local edit history (2 events)') && el.innerText.includes('positive → ambiguous')))) throw new Error('review edit was not audited');

  await page.evaluate(() => {
    window.__downloads = [];
    URL.createObjectURL = blob => { blob.text().then(text => window.__downloads.push({text})); return 'blob:fixture'; };
    URL.revokeObjectURL = () => {};
    HTMLAnchorElement.prototype.click = function () { window.__downloads.push({name:this.download,clicked:true}); };
  });
  await page.click('#export-csv');
  await page.waitForFunction(() => window.__downloads.some(x => x.text?.includes("'=formula-attacker")));
  const csv = await page.evaluate(() => window.__downloads.find(x => x.text)?.text);
  if (!csv.includes("'=formula-attacker")) throw new Error('formula-like spreadsheet cells were not neutralized');
  if (!csv.startsWith('"case_id","cohort","automated_classification","prediction_frozen_at","independent_reviewer_classification"')) throw new Error('CSV export does not match the metrics evaluator schema');
  if (!csv.includes('"review_event_count","metrics_eligible"') || !csv.split('\r\n')[1].includes('"false"')) throw new Error('diagnostic queue eligibility was not preserved in CSV');
  await page.click('#export-json');
  await page.waitForFunction(() => window.__downloads.some(x => x.text?.includes('review_history')));
  const exported = await page.evaluate(() => window.__downloads.find(x => x.text?.includes('review_history'))?.text);
  if (!exported.includes('"classification": "ambiguous"') || !exported.includes('"metrics_eligible": false')) throw new Error('JSON packet export lost review state or diagnostic-only flag');
  if (requests.length) throw new Error('offline review interface made an unexpected network request');

  await page.reload({waitUntil:'load'});
  await (await page.$('#packet-file')).uploadFile(fixture);
  await page.waitForSelector('#review-layout:not(.hidden)');
  await page.select('#cohort-filter', 'representative');
  await page.click('#case-list button');
  if (!(await page.$eval('#case-view', el => el.innerText.includes('Local edit history (2 events)')))) throw new Error('browser storage did not preserve review edits');

  const newEvaluation = JSON.parse(await fs.readFile(fixture, 'utf8'));
  newEvaluation.evaluation_id = 'synthetic-evaluation-v2';
  const revisedPath = path.join(os.tmpdir(), `leadmap-review-new-evaluation-${process.pid}.json`);
  await fs.writeFile(revisedPath, JSON.stringify(newEvaluation));
  await (await page.$('#packet-file')).uploadFile(revisedPath);
  await page.waitForFunction(() => document.querySelector('#packet-state')?.textContent.includes('synthetic-evaluation-v2'));
  await page.select('#cohort-filter', 'representative');
  await page.click('#case-list button');
  if (await page.$eval('#classification', el => el.value) !== '') throw new Error('prior evaluation label leaked into a new evaluation id');
  await fs.unlink(revisedPath);

  await (await page.$('#packet-file')).uploadFile(suppressedFixture);
  await page.waitForFunction(() => document.querySelector('#message').innerText.includes('No cases passed'));
  console.log('PASS | offline review evidence, freeze, cohort separation, suppression gate, stale warning, manual labels, edit audit, local persistence, formula-safe export');
} finally {
  await browser.close();
}
