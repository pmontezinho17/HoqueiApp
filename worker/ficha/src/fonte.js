// **A ida à APL buscar uma ficha, de dentro do Durable Object** — 20/12/2026, passo 2b.2 da Decisão 9
// em `docs/02-arquitetura-e-stack.md`.
//
// A tradução do que o `Fonte.jogo` de `scraper/src/hoquei/fonte.py` faz no ao vivo: **um pedido por
// ficha, 10 s de espera, sem repetir** (19/12/2026: a volta seguinte, 30 s depois, já é a repetição), o
// mesmo `User-Agent` identificável com contacto, e a mesma divisão entre "esta página falhou" e "a
// fonte inteira está mal" — que é o que faz a volta parar de pedir.

/** `fonte.BASE` com o tenant da APL */
export const BASE_APL = 'https://aplisboa.assyssoftware.es/intranet/web/';
/** `agente.ua("hoqueiAPP/0.1")`: o prefixo é o que o contador de produção reconhece como nosso */
export const UA = 'hoqueiAPP/0.1 (+https://hoquei.pages.dev)';
/** `cli.FICHA_AO_VIVO_S` */
export const FICHA_AO_VIVO_MS = 10 * 1000;
/** `fonte.REPETIR`: as respostas em que a fonte inteira está mal, e não só esta página */
const REPETIR = new Set([429, 500, 502, 503, 504]);

// O `partido.asp` vem em Windows-1252 (`fonte.descodificar`). Os bytes 0x80–0x9F são os únicos que
// não coincidem com o Latin-1; o resto é o próprio código. Escrito aqui, e não pedido ao
// `TextDecoder`, porque a documentação dos Workers não garante as codificações além do UTF-8.
const CP1252 = {
  0x80: 0x20ac, 0x82: 0x201a, 0x83: 0x0192, 0x84: 0x201e, 0x85: 0x2026, 0x86: 0x2020, 0x87: 0x2021,
  0x88: 0x02c6, 0x89: 0x2030, 0x8a: 0x0160, 0x8b: 0x2039, 0x8c: 0x0152, 0x8e: 0x017d, 0x91: 0x2018,
  0x92: 0x2019, 0x93: 0x201c, 0x94: 0x201d, 0x95: 0x2022, 0x96: 0x2013, 0x97: 0x2014, 0x98: 0x02dc,
  0x99: 0x2122, 0x9a: 0x0161, 0x9b: 0x203a, 0x9c: 0x0153, 0x9e: 0x017e, 0x9f: 0x0178,
};

/** Os bytes de uma página em Windows-1252, como o `bytes.decode("cp1252", errors="replace")` */
export function deCp1252(bytes) {
  let fora = '';
  for (let i = 0; i < bytes.length; i += 8192) {
    const parte = bytes.subarray(i, i + 8192);
    fora += String.fromCharCode(...Array.from(parte, (b) => (b >= 0x80 && b <= 0x9f ? (CP1252[b] ?? 0xfffd) : b)));
  }
  return fora;
}

/** Um erro de uma ficha, com o motivo numa frase e se a fonte inteira está mal */
function falha(motivo, fonteMal) {
  const e = new Error(motivo);
  e.fonteMal = fonteMal;
  return e;
}

/**
 * A ficha de um jogo, em texto. Lança um erro com `fonteMal` e uma frase que diz o motivo — o
 * `/estado` mostra-a ao lado do jogo que ficou por ler (até 20/12/2026 só se via o número do jogo).
 */
export async function pedirFicha(id, { buscar = fetch, espera = FICHA_AO_VIVO_MS } = {}) {
  let r;
  try {
    r = await buscar(`${BASE_APL}partido.asp?id=${id}`, {
      headers: { 'User-Agent': UA }, redirect: 'follow', signal: AbortSignal.timeout(espera),
    });
  } catch (e) {
    const tempo = e?.name === 'TimeoutError' || e?.name === 'AbortError';
    throw falha(tempo ? `tempo esgotado aos ${espera / 1000} s` : `rede: ${e?.message ?? e}`, true);
  }
  if (r.status >= 400) {
    await r.body?.cancel();
    throw falha(`HTTP ${r.status}`, REPETIR.has(r.status));
  }
  return deCp1252(new Uint8Array(await r.arrayBuffer()));
}
