// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Trent Nelson

import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { createContext, runInContext } from 'node:vm';

const production = 'https://trent.me';
const loader = readFileSync('site-analytics.js', 'utf8');
assert.equal(readFileSync('docs/site-analytics.js', 'utf8'), loader);

let pages = 0;
for (const page of readdirSync('docs', { recursive: true })) {
  if (!page.endsWith('.html')) continue;
  const html = readFileSync('docs/' + page, 'utf8');
  if (page !== 'index.html' && existsSync('static/' + page)) {
    assert.equal(html, readFileSync('static/' + page, 'utf8'), page);
  }
  assert.doesNotMatch(html, /googletagmanager\.com|google-analytics\.com|\bgtag\(/, page);
  const tags = [...html.matchAll(/<script\b[^>]*\bsrc="([^"]*site-analytics\.js)"/g)];
  if (/<meta\b[^>]*http-equiv="refresh"/i.test(html) ||
      page === 'site_libs/revealjs/plugin/notes/speaker-view.html') {
    assert.equal(tags.length, 0, page);
    continue;
  }
  assert.equal(tags.length, 1, page);
  const url = new URL(tags[0][1], production + '/' + page);
  assert.equal(url.href, production + '/site-analytics.js', page);
  pages++;
}
assert.ok(pages > 0);

function visit(origin, framed = false) {
  const scripts = [];
  const document = { createElement: () => ({}), head: { append: s => scripts.push(s.src) } };
  const context = createContext({ location: { origin }, document });
  context.window = context;
  context.top = framed ? {} : context;
  runInContext(loader, context);
  runInContext(loader, context); // A duplicate include must not submit a second page view.
  if (origin === production && !framed) {
    assert.deepEqual(scripts, ['https://www.googletagmanager.com/gtag/js?id=G-8RPR4XKPEW']);
    assert.equal(context.dataLayer.length, 2);
    assert.equal(context.dataLayer[0][0], 'js');
    assert.deepEqual([...context.dataLayer[1]], ['config', 'G-8RPR4XKPEW']);
  } else {
    assert.deepEqual(scripts, []);
    assert.equal(context.dataLayer, undefined);
  }
}

visit(production);
visit(production, true);
for (const origin of ['http://localhost:8080', 'http://127.0.0.1:8080', 'https://nv1.trent.me',
                      'https://trent.me:9999', 'https://trent.me.example.org', 'null']) {
  visit(origin);
}
console.log(`Checked ${pages} content pages and the production origin guard.`);
