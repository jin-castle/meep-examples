import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmdirSync, unlinkSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = dirname(fileURLToPath(import.meta.url));
const target = process.argv[2];
if (!target) throw new Error('Pass the destination directory for the public site.');
const output = resolve(target);
mkdirSync(output, { recursive: true });

const stage = mkdtempSync(join(root, '.pages-build-'));
const stageName = basename(stage);

const assets = (name, contents) => {
  const digest = createHash('sha256').update(contents).digest('hex').slice(0, 12);
  const filename = name.replace('.', '.' + digest + '.');
  writeFileSync(join(output, filename), contents);
  return filename;
};

let script;
try {
  const result = spawnSync(
    'esbuild ui/widget.mjs --bundle --splitting --platform=browser --format=esm --target=es2022 '
    + '--define:MEEP_HELPER_STATIC=true --minify --legal-comments=eof --entry-names=[name].[hash] '
    + '--chunk-names=[name].[hash] --outdir=' + stageName + ' --metafile=' + stageName + '/bundle.json',
    { cwd: root, shell: true },
  );
  if (result.status !== 0) {
    throw new Error(result.stderr?.toString() || result.error?.message || 'Could not bundle Meep Helper.');
  }

  const { outputs } = JSON.parse(readFileSync(join(stage, 'bundle.json'), 'utf8'));
  const packages = new Set();
  for (const [file, info] of Object.entries(outputs)) {
    const name = basename(file);
    if (info.entryPoint === 'ui/widget.mjs') script = name;
    copyFileSync(join(stage, name), join(output, name));
    for (const [input, inclusion] of Object.entries(info.inputs)) {
      const packageName = input.match(/^node_modules\/((?:@[^/]+\/)?[^/]+)\//)?.[1];
      if (packageName && inclusion.bytesInOutput) packages.add(packageName);
    }
  }
  if (!script) throw new Error('Widget script missing from browser build.');

  const notices = [...packages].sort().map(packageName => {
    const folder = join(root, 'node_modules', packageName);
    const { version, license } = JSON.parse(readFileSync(join(folder, 'package.json'), 'utf8'));
    const files = readdirSync(folder).filter(name => /^(?:licen[sc]e|notice|copying)(?:[._-]|$)/i.test(name));
    const content = files.length
      ? files.map(name => readFileSync(join(folder, name), 'utf8')).join('\n\n')
      : readFileSync(join(root, 'licenses', packageName.replace('/', '_') + '@' + version + '.txt'), 'utf8');
    return packageName + ' ' + version + ' (' + license + ')\n\n' + content;
  });
  writeFileSync(join(output, 'third-party-notices.txt'), notices.join('\n\n--------------------\n\n'));
} finally {
  for (const file of readdirSync(stage)) unlinkSync(join(stage, file));
  rmdirSync(stage);
}

const style = assets('widget.css', readFileSync(join(root, 'ui/widget.css')));
const html = readFileSync(join(root, 'ui/index.html'), 'utf8')
  .replace('Local preview of the Material Agenteer Meep Helper chat for the silicon waveguide FDTD tutorial.',
    'Find the right grid resolution and interpret waveguide FDTD results with Meep Helper and official Meep sources.')
  .replace('  <meta name="robots" content="noindex, nofollow">\n', '')
  .replace('Meep Helper · Material Agenteer Preview', 'Meep Helper · Material Agenteer')
  .replace('    <span class="preview-note">Local preview</span>\n', '')
  .replace('Local preview · This tab remembers the conversation', 'This conversation stays in your browser tab.')
  .replace('href="widget.css"', 'href="' + style + '"')
  .replace('src="widget.mjs"', 'src="' + script + '"');

writeFileSync(join(output, 'index.html'), html);
console.log('Published asset names:', script, style);
