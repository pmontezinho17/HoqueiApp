// **O ensaio de avarias com as voltas dentro do objecto** — 22/12/2026.
//
// O ensaio de 20/12 (`scripts/ensaio_avarias.py`, `scraper/src/hoquei/avarias.py`) injecta as avarias
// no Python do contentor, e por isso, quando as voltas passaram para dentro do objecto (passo 2b.2 da
// Decisão 9), continuou a ensaiar o caminho que produção deixa de usar: o `despertarVoltas` desviava
// qualquer ensaio para o contentor. Visto a 22/12/2026, ao listar o que faltava para produção passar
// para as voltas. Este módulo é a metade JavaScript do mesmo ensaio — a APL simulada, o balde noutro
// prefixo e as avarias da volta —, com as mesmas regras que o `avarias.py`, para os dois darem o mesmo
// jogo ao mesmo relógio.
//
// **Zero pedidos à APL**: a ficha sai daqui, e não do `fetch`. Funções puras ou com as dependências
// passadas por quem chama, para o `teste.mjs` as correr sem Cloudflare.
import { emLisboa } from '../../ficha/src/lisboa.js';
import { FICHA_AO_VIVO_MS } from '../../ficha/src/fonte.js';
import { pyjson } from '../../ficha/src/pyjson.js';

const MIN = 60 * 1000;

/**
 * `avarias.prefixo_do_ensaio`: cada ensaio no seu prefixo do balde de testes. O site de testes não o
 * serve; o site do ensaio serve o do ensaio mais recente, pelo `PONTEIRO_DO_ENSAIO`.
 */
export function prefixoDoEnsaio(config) {
  return `ensaio-avarias/${String(config.t0).slice(0, 16).replace(':', '')}/`;
}

/** `avarias.activas`: as avarias deste tipo cuja janela [de, ate) contém `agora` */
export function activas(config, agora, tipo) {
  const t0 = Date.parse(config.t0);
  return (config.avarias ?? []).filter((a) => a.tipo === tipo
    && agora >= t0 + a.de_min * MIN && agora < t0 + (a.ate_min ?? a.de_min + 1) * MIN);
}

/**
 * `avarias.estado_do_jogo`, à letra: metade do jogo para cada parte, o último minuto da 1.ª é o
 * intervalo, golos certos no tempo (casa de 4 em 4 min, fora de 6 em 6). O relógio do jogo muda a cada
 * leitura, e por isso cada volta que lê um jogo escreve-o — é o pior caso para o balde.
 */
export function estadoDoJogo(jogo, agora) {
  const inicio = Date.parse(jogo.inicio);
  const dur = Number(jogo.duracao_min ?? 30);
  const passou = (agora - inicio) / MIN;
  // **antes do apito, `estado` diz "sem começar"**, ao contrário do `avarias.py` (que o deixa `None`):
  // é o que faz a volta pedir a ficha de 5 em 5 min, e não em todas as voltas (`valeAFicha`), como com
  // a APL verdadeira. Com `None`, 15 jogos por começar pediam-se todos de 30 em 30 s, e o ensaio media
  // uma volta que produção não tem
  if (passou < 0) return { estado: 'Jogo sem começar', situacao: 'Jogo sem começar', periodo: null, relogio: null, golos: [0, 0] };
  const jogado = Math.min(passou, dur);
  const golos = [Math.floor(jogado / 4), Math.floor(jogado / 6)];
  if (passou >= dur) return { estado: 'Jogo Terminado', situacao: 'Jogo Terminado', periodo: null, relogio: null, golos };
  const meia = dur / 2;
  if (meia - 1 <= passou && passou < meia) return { estado: null, situacao: 'Intervalo', periodo: 'Intervalo', relogio: null, golos };
  const [parte, fim] = passou < meia ? ['1ª Parte', meia - 1] : ['2ª Parte', dur];
  const falta = Math.max(0, Math.floor((fim - passou) * 60));
  const relogio = `${Math.floor(falta / 60)}:${String(falta % 60).padStart(2, '0')}`;
  return { estado: null, situacao: `${parte} (${relogio})`, periodo: parte, relogio, golos };
}

/** A "página" simulada de um jogo: já é o estado, em JSON, como a do `avarias.fonte_simulada` */
export function paginaSimulada(jogo, agora) {
  return JSON.stringify({ ...estadoDoJogo(jogo, agora), data: emLisboa(Date.parse(jogo.inicio)).dia,
    casa: jogo.casa ?? null, fora: jogo.fora ?? null });
}

/**
 * `avarias.ficha_simulada`: o leitor da ficha no ensaio. Os campos são os que o `ficha()` verdadeiro
 * devolve e a volta usa; o leitor de HTML não entra aqui, e não precisa — é o `teste-volta.mjs` que o
 * compara com o Python.
 */
export function fichaSimulada(pagina, id) {
  const e = JSON.parse(pagina);
  // **sem equipas, `""`, como a ficha verdadeira de um jogo sem convocatória** (23/12/2026): a volta
  // põe-lhe os nomes do calendário (`nomesDoCalendario`). Era `'CASA'` e `'FORA'`, e no site do
  // ensaio a ficha de cada jogo dizia "CASA 3 – 2 FORA"
  //
  // **E com a forma toda, listas vazias incluídas**, pela ordem do `FichaJogo` do Python (24/12/2026): a
  // ficha de jogo da app percorre `equipas`, `cronologia` e companhia sem perguntar se existem — o
  // contrato diz que existem —, e no site do ensaio a ficha de cada jogo abria um ecrã em branco com
  // "e is not iterable" na consola. O `ficha_simulada` do Python nunca teve isto: o `FichaJogo` põe
  // as listas por omissão.
  return { id, competicao: e.prova ?? null, casa: e.casa || '', fora: e.fora || '',
    golos_casa: e.golos[0], golos_fora: e.golos[1], estado: e.estado, data: e.data, hora: null, recinto: null,
    arbitros: [], faltas: [null, null], situacao: e.situacao, periodo: e.periodo, relogio: e.relogio,
    equipas: [], cronologia: [], boletim: null };
}

/** um erro como o do `pedirFicha` verdadeiro: a frase do motivo, e se a fonte inteira está mal */
function falha(motivo, fonteMal) {
  return Object.assign(new Error(motivo), { fonteMal });
}

/**
 * **A ida à APL no ensaio**, com as avarias dela. Devolve um `pedir(id)` igual ao do objecto.
 *
 * - `volta_morre`: o objecto morre a meio de uma volta (o `ctx.abort`), uma vez — é o "processo
 *   morto" do ensaio de 20/12, que nas voltas do objecto não tem processo;
 * - `apl_em_baixo`, `ficha_lenta` (de um jogo, e leva os seguintes), `ficha_erro` (só desse jogo).
 *
 * @param {object} config a configuração do ensaio
 * @param {{agora: () => number, dormir: (ms: number) => Promise<void>, umaVez: (a: object) => Promise<boolean>,
 *   abortar: (a: object) => Promise<void>}} d
 */
export function fonteDoEnsaio(config, { agora, dormir, umaVez, abortar }) {
  const jogos = new Map(config.jogos.map((j) => [Number(j.id), j]));
  const doJogo = (tipo, t, id) => activas(config, t, tipo).some((a) => Number(a.jogo) === id);
  return async (id) => {
    const t = agora();
    for (const a of activas(config, t, 'volta_morre')) if (await umaVez(a)) await abortar(a);
    if (activas(config, t, 'apl_em_baixo').length) throw falha('rede: simulado pelo ensaio: a APL não responde', true);
    if (doJogo('ficha_lenta', t, id)) {
      await dormir(FICHA_AO_VIVO_MS);
      throw falha(`tempo esgotado aos ${FICHA_AO_VIVO_MS / 1000} s (simulado pelo ensaio)`, true);
    }
    if (doJogo('ficha_erro', t, id) || !jogos.has(id)) throw falha('HTTP 404 (simulado pelo ensaio)', false);
    return paginaSimulada(jogos.get(id), t);
  };
}

/**
 * **O balde dos dados no ensaio**: as chaves debaixo do prefixo dele, e as avarias do R2.
 *
 * - `r2_falha`: o PUT das chaves que acabam em `chave` recusa, como um 500 do R2;
 * - `r2_encrava`: uma leitura fica `segundos` sem responder, uma vez — o "ciclo encravado" do ensaio
 *   de 20/12. O `fetch` da ficha tem o seu tempo esgotado; uma leitura do R2 não tem, e é o que
 *   resta que pode prender uma volta.
 */
export function baldeDoEnsaio(balde, config, prefixo, { agora, dormir, umaVez }) {
  return {
    async get(k) {
      for (const a of activas(config, agora(), 'r2_encrava')) if (await umaVez(a)) await dormir((a.segundos ?? 420) * 1000);
      return balde.get(prefixo + k);
    },
    async put(k, v, o) {
      for (const a of activas(config, agora(), 'r2_falha')) {
        if (k.endsWith(a.chave ?? '')) throw new Error(`PUT ${k}: 500 simulado pelo ensaio (${a.nome})`);
      }
      return balde.put(prefixo + k, v, o);
    },
  };
}

/**
 * `avarias.semear`, para os ficheiros soltos que a volta do objecto lê: a agenda do DEV com os jogos do
 * ensaio marcados para hoje às horas da configuração, sem resultado nem marca de "a decorrer", e a
 * lista das provas deles (o `comp/<id>.json` copia-se tal e qual). As fichas não se copiam: cada jogo
 * do ensaio começa sem ela. Lança um erro se algum jogo não estiver na agenda.
 */
export function semearAgenda(agenda, config) {
  const porId = new Map(config.jogos.map((j) => [Number(j.id), j]));
  const comps = new Set();
  let marcados = 0;
  for (const j of agenda.jogos) {
    const c = porId.get(j.id);
    if (!c) continue;
    const l = emLisboa(Date.parse(c.inicio));
    Object.assign(j, { data: l.dia, hora: l.hm, gc: null, gf: null });
    for (const k of ['ao_vivo', 'fase', 'minuto', 'periodo', 'relogio', 'situacao']) delete j[k];
    if (j.comp) comps.add(j.comp);
    marcados += 1;
  }
  if (marcados !== porId.size) throw new Error(`só ${marcados} de ${porId.size} jogos do ensaio estão na agenda do DEV`);
  // a agenda escreve-se compacta, como o Python a escreve (`json.dumps` sem `indent`)
  return { texto: pyjson(agenda), comps: [...comps].sort((a, b) => a - b), marcados };
}

/**
 * **Onde o site do ensaio vai buscar os dados** (23/12/2026): o prefixo do ensaio mais recente, escrito
 * no balde do DEV por quem o começa. A mesma chave está no `web/src/lib/v1.js`, que a lê; o `teste.mjs`
 * prova que são iguais.
 *
 * Nasceu do pedido do dono para acompanhar na app a simulação de 9/01/2027: sem isto o ensaio escrevia
 * num prefixo que site nenhum servia, e a prova só se via no relatório.
 */
export const PONTEIRO_DO_ENSAIO = 'ensaio-avarias/actual.json';

export function ponteiroDoEnsaio(config) {
  return { prefixo: prefixoDoEnsaio(config), t0: config.t0, jogos: config.jogos.length };
}

/**
 * O calendário de uma prova (`comp/<id>.json`) com os jogos do ensaio à hora dele e sem resultado, como
 * a agenda do `semearAgenda`. Sem isto, no site do ensaio, a página da prova mostrava os jogos de hoje
 * na data verdadeira deles (9/01, num ensaio de 23/12), com o resultado ao vivo por cima.
 */
export function semearCalendario(comp, config) {
  const porId = new Map(config.jogos.map((j) => [Number(j.id), j]));
  for (const j of comp.jogos ?? []) {
    const c = porId.get(j.id);
    if (!c) continue;
    const l = emLisboa(Date.parse(c.inicio));
    Object.assign(j, { data: l.dia, hora: `${l.hm}:00`, golos_casa: null, golos_fora: null, ao_vivo: false });
  }
  // escreve-se como a volta o escreve (`pyjson(..., 1)`)
  return pyjson(comp, 1);
}
