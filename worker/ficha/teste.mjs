// **O leitor da ficha em JavaScript dá o mesmo que o de Python** (20/12/2026, Decisão 9 no
// `docs/02`). Para cada ficha da APL gravada, o resultado tem de ser igual, campo a campo, ao que
// `scripts/fichas_esperadas.py` escreveu a partir do leitor de Python. Uma diferença é uma falha,
// e diz-se onde está.
//
//     cd worker/ficha && npm ci && node teste.mjs   # as de data-samples/
//     node teste.mjs PASTA_HTML PASTA_JSON          # fichas brutas (.html.gz) e o que o Python deu
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { join, relative } from 'node:path';
import { isDeepStrictEqual } from 'node:util';
import { ficha } from './src/ficha.js';

const raiz = new URL('../../', import.meta.url).pathname;
const [pastaHtml, pastaJson] = process.argv.slice(2);

/** o primeiro sítio onde dois valores diferem, como um caminho legível */
function diferenca(a, b, caminho = '') {
  if (isDeepStrictEqual(a, b)) return null;
  if (a && b && typeof a === 'object' && typeof b === 'object' && Array.isArray(a) === Array.isArray(b)) {
    const chaves = [...new Set([...Object.keys(a), ...Object.keys(b)])];
    for (const k of chaves) {
      const d = diferenca(a[k], b[k], `${caminho}.${k}`);
      if (d) return d;
    }
  }
  return `${caminho || '(raiz)'}: JavaScript ${JSON.stringify(a)?.slice(0, 160)} ≠ Python ${JSON.stringify(b)?.slice(0, 160)}`;
}

const casos = [];
if (pastaHtml) {
  const andar = (d) => readdirSync(d).flatMap((f) => (statSync(join(d, f)).isDirectory() ? andar(join(d, f)) : [join(d, f)]));
  for (const f of andar(pastaHtml).filter((f) => f.endsWith('.html.gz')).sort()) {
    const nome = relative(pastaHtml, f).replaceAll('/', '__').replace(/\.html\.gz$/, '');
    casos.push([nome, gunzipSync(readFileSync(f)).toString('utf8'), join(pastaJson, `${nome}.json`)]);
  }
} else {
  const amostras = join(raiz, 'data-samples/paginas');
  for (const f of readdirSync(amostras).filter((f) => f.startsWith('apl-ficha-')).sort()) {
    // o partido.asp vem em Windows-1252, e as amostras estão como vieram
    const html = new TextDecoder('windows-1252').decode(readFileSync(join(amostras, f)));
    casos.push([f.replace(/\.html$/, ''), html, join(raiz, 'data-samples/fichas-esperadas', f.replace(/\.html$/, '.json'))]);
  }
}

let falhas = 0;
console.log(`o leitor da ficha em JavaScript contra o de Python (${casos.length} fichas)`);
for (const [nome, html, esperada] of casos) {
  const d = diferenca(ficha(html, 0), JSON.parse(readFileSync(esperada, 'utf8')));
  if (d) { falhas++; console.log(`  FALHA ${nome}\n       ${d}`); }
  else console.log(`  ok   ${nome}`);
}
if (!casos.length) { console.log('  FALHA sem fichas para comparar'); process.exit(1); }
if (falhas) { console.log(`\n${falhas} de ${casos.length} diferente(s)`); process.exit(1); }
console.log('\ntudo igual');
