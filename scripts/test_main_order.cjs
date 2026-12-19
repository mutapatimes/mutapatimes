const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(__dirname + '/../js/config.js', 'utf8');
const week = 7 * 86400000;
const context = { Date: {now: () => week * 2, parse: Date.parse}, FEED_MAX_AGE_MS: week, _activeSort: 'newest' };
vm.runInNewContext(source.slice(source.indexOf('function recentMainStory'), source.indexOf('function filterByCategory')), context);
const story = (age, original) => ({
  publishedAt: new Date(week * 2 - age).toISOString(), isCmsArticle: original, featured: original
});
const items = [story(week,true), story(week,false), story(3000,false), story(2000,true),
  story(-1,true), story(1000,false), {publishedAt:'invalid'}].filter(context.recentMainStory);
context.sortArticles(items);
assert.deepEqual(items.map(x => x.isCmsArticle), [false,true,false]);
