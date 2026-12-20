// **A volta em JavaScript escreve o mesmo que a de Python** (20/12/2026, passo 2b da Decisão 9 no
// `docs/02`). Cada caso de `data-samples/voltas-esperadas/` foi gerado pelo `cli aovivo` verdadeiro
// (`scripts/voltas_esperadas.py`): a árvore de partida, as fichas que a APL deu, a hora, e o que
// ficou escrito. Aqui corre-se a `volta` de `src/volta.js` sobre o mesmo, e exige-se **os mesmos
// ficheiros, byte a byte, e as mesmas linhas**. Uma diferença é uma falha, e diz-se onde está.
//
//     cd worker/ficha && npm ci && node teste-volta.mjs
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { volta } from './src/volta.js';

const raiz = new URL('../../', import.meta.url).pathname;
const pasta = join(raiz, 'data-samples/voltas-esperadas');
/** `fonte.REPETIR`: as respostas que dizem que a fonte inteira está mal */
const REPETIR = new Set([429, 500, 502, 503, 504]);

function pagina(p) {
  // o partido.asp vem em Windows-1252, e as amostras estão como vieram
  let html = new TextDecoder('windows-1252').decode(readFileSync(join(raiz, 'data-samples/paginas', p.amostra)));
  for (const [antes, depois] of p.trocas || []) html = html.replaceAll(antes, depois);
  return html;
}

/** a primeira linha onde dois textos diferem */
function onde(a, b) {
  const la = a.split('\n');
  const lb = b.split('\n');
  for (let i = 0; i < Math.max(la.length, lb.length); i++) {
    if (la[i] !== lb[i]) return `linha ${i + 1}: JavaScript ${JSON.stringify(la[i])?.slice(0, 140)} ≠ Python ${JSON.stringify(lb[i])?.slice(0, 140)}`;
  }
  return '(iguais)';
}

const casos = readdirSync(pasta).filter((f) => f.endsWith('.json')).sort();
let falhas = 0;
console.log(`a volta em JavaScript contra a de Python (${casos.length} casos)`);
for (const f of casos) {
  const c = JSON.parse(readFileSync(join(pasta, f), 'utf8'));
  const pedir = async (id) => {
    const p = c.paginas[String(id)];
    if (!p || p.falha !== undefined) {
      const e = new Error(`a ficha ${id} falhou (${p?.falha ?? 404})`);
      e.fonteMal = p?.falha === 'rede' || REPETIR.has(Number(p?.falha));
      throw e;
    }
    return pagina(p);
  };
  const ler = async (k) => c.antes[k] ?? null;
  const r = await volta({ ler, pedir, agora: Date.parse(c.agora),
    opcoes: { ronda: c.opcoes.ronda, so: c.opcoes.so_jogos } });
  const erros = [];
  // só conta o que mudou: o Python reescreve o calendário com o mesmo texto, e isso não é diferença
  const mudados = Object.fromEntries(Object.entries(r.escritos).filter(([k, v]) => c.antes[k] !== v));
  for (const k of new Set([...Object.keys(mudados), ...Object.keys(c.depois)])) {
    if (!(k in mudados)) erros.push(`${k}: o Python escreveu, o JavaScript não`);
    else if (!(k in c.depois)) erros.push(`${k}: o JavaScript escreveu, o Python não`);
    else if (mudados[k] !== c.depois[k]) erros.push(`${k}, ${onde(mudados[k], c.depois[k])}`);
  }
  for (const k of new Set([...Object.keys(r.linhas), ...Object.keys(c.linhas)])) {
    if (r.linhas[k] !== c.linhas[k]) erros.push(`linha ${k}=: JavaScript ${JSON.stringify(r.linhas[k])} ≠ Python ${JSON.stringify(c.linhas[k])}`);
  }
  if (erros.length) { falhas++; console.log(`  FALHA ${f}\n       ${erros.join('\n       ')}`); }
  else console.log(`  ok   ${f}`);
}
if (!casos.length) { console.log('  FALHA sem casos para comparar'); process.exit(1); }
if (falhas) { console.log(`\n${falhas} de ${casos.length} diferente(s)`); process.exit(1); }
console.log('\ntudo igual');
