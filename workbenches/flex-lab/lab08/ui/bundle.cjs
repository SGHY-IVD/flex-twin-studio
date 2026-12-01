const fs = require('node:fs');
const path = require('node:path');
const esbuild = require('esbuild');
const dir = __dirname;
let source = fs.readFileSync(path.join(dir, 'app.js'), 'utf8');
if (process.argv.includes('--review')) {
  const hook = fs.readFileSync(path.join(dir, '../review/hook.js'), 'utf8');
  source = source.replace('window.flexReview=', hook + '\nwindow.flexReview=');
}
esbuild.buildSync({
  stdin:{contents:source,sourcefile:'app.js',resolveDir:dir},
  format:'iife', bundle:true, minify:true, legalComments:'inline',
  outfile:process.argv[2]
});
