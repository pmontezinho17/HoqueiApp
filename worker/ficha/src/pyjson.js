// **O `json.dumps` do Python, em JavaScript** — e o `json.loads` que o deixa sair igual (20/12/2026).
// Saiu do `volta.js` para o Worker do contentor o usar sem levar o leitor da ficha e o `parse5`: o
// objecto aplica os remendos do fecho (passo 2b.3) com ele, e escreve-os como o Python os escreveria.

/**
 * **Um número como o Python o escreveu** (`2.75`, `0.0`, `1e-07`), guardado em texto para sair igual.
 *
 * 20/12/2026: 36 dos 57 calendários publicados tinham o `racio` da classificação em decimal, e o
 * `pyjson` só sabia escrever inteiros — a volta rebentava em cada jogo dessas provas ao reescrever o
 * calendário, e o jogo ficava sem directo. Converter não chega: o `JSON.parse` lê `0.0` como `0`, e
 * o Python escreve `0.0`; e `1e-07` em JavaScript é `1e-7`. Por isso guarda-se o texto que lá estava
 * (`lerJson`), e só de números com ponto ou expoente — os inteiros, que são os golos e os ids,
 * continuam números para as contas.
 */
export class NumeroPy {
  constructor(texto) { this.texto = texto; }
  valueOf() { return Number(this.texto); }
}

/** Se este motor dá o texto de cada número ao `JSON.parse` (a proposta "JSON.parse source text"). */
const COM_TEXTO = (() => {
  let ok = false;
  JSON.parse('1', (k, v, c) => { ok = typeof c?.source === 'string'; return v; });
  return ok;
})();

/** O `JSON.parse` que guarda os decimais como o Python os escreveu (ver `NumeroPy`). */
export function lerJson(texto) {
  if (!COM_TEXTO) {
    // sem isto não se escreve o mesmo que o Python; é melhor falhar alto do que mudar os ficheiros
    throw new Error('este motor de JavaScript não dá o texto dos números ao JSON.parse');
  }
  return JSON.parse(texto, (k, v, c) => (typeof v === 'number' && /[.eE]/.test(c.source) ? new NumeroPy(c.source) : v));
}

export function pyjson(v, indent = null, nivel = 0) {
  if (v === null || v === undefined) return 'null';
  if (v instanceof NumeroPy) return v.texto;
  if (typeof v === 'boolean') return v ? 'true' : 'false';
  if (typeof v === 'number') {
    if (!Number.isInteger(v)) throw new Error(`pyjson: número não inteiro ${v}`);
    return String(v);
  }
  if (typeof v === 'string') return JSON.stringify(v);
  const fora = indent === null ? '' : `\n${' '.repeat(indent * nivel)}`;
  const dentro = indent === null ? '' : `\n${' '.repeat(indent * (nivel + 1))}`;
  const sep = indent === null ? ', ' : ',';
  if (Array.isArray(v)) {
    if (!v.length) return '[]';
    return `[${dentro}${v.map((x) => pyjson(x, indent, nivel + 1)).join(sep + dentro)}${fora}]`;
  }
  const chaves = Object.keys(v);
  if (!chaves.length) return '{}';
  return `{${dentro}${chaves.map((k) => `${JSON.stringify(k)}: ${pyjson(v[k], indent, nivel + 1)}`).join(sep + dentro)}${fora}}`;
}
