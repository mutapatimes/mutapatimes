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
context.isReputableSource = source => source === 'Verified publisher';
const wire = {...story(4000,false),source:'Verified publisher'};
const mixed = [...items, wire];
assert.deepEqual(mixed.filter(context.isOriginalStory),[items[1]]);
assert.deepEqual(mixed.filter(context.isVerifiedStory),[items[1],wire]);
context._activeSort = 'verified';
context.sortArticles(mixed);
assert.deepEqual(mixed,[items[1],wire,items[0],items[2]]);
context._activeSort = 'newest';
context.sortArticles(mixed);
assert.deepEqual(mixed,[...items,wire]);
