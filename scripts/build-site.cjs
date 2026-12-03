// Publish only the approved public page and government notice data.
// Cloudflare Pages: build `node scripts/build-site.cjs`, output `_site`.
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const output = path.join(root, '_site');
const data = JSON.parse(fs.readFileSync(path.join(root, 'data/notices.json'), 'utf8'));
if (!Array.isArray(data.items)) throw new Error('Invalid notice data');
fs.mkdirSync(path.join(output, 'data'), { recursive: true });
for (const file of ['index.html', 'data/notices.json', '_routes.json']) {
  fs.copyFileSync(path.join(root, file), path.join(output, file));
}
console.log(`Prepared public site: ${data.items.length} preserved records`);
