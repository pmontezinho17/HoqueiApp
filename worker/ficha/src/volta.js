// **Uma volta do ao vivo em JavaScript** — 20/12/2026, passo 2b da Decisão 9 em
// `docs/02-arquitetura-e-stack.md`.
//
// É a tradução do `comando_aovivo` de `scraper/src/hoquei/cli.py`, pela mesma ordem e com os mesmos
// contadores, para a volta correr dentro do Durable Object sem contentor. O objecto só pede fichas à
// APL, uma por jogo a decorrer; com o que cada ficha traz escreve os três ficheiros que a app lê
// para esse jogo — a ficha (`match/<id>.json`), a lista do dia (`agenda.json`) e a linha do
// calendário da prova (`comp/<id>.json`) — e o `meta.json`. **Zero pedidos a mais**: a agenda e o
// calendário saem da mesma ficha.
//
// **Fica de fora o fecho do jogo** — a tabela da fonte, a nossa tabela calculada e os marcadores
// quando uma prova fecha. Decisão do dono a 20/12/2026 (opção 2 do passo 2b): isso continua no
// contentor, que o objecto liga uns minutos quando um jogo acaba. A volta devolve as provas a fechar
// em `provasTocadas`.
//
// **Duas voltas só são seguras se escreverem o mesmo, byte a byte**: o objecto decide se troca um
// ficheiro comparando o texto, como o Python. O `teste-volta.mjs` corre esta volta sobre os casos de
// `data-samples/voltas-esperadas/`, que o `scripts/voltas_esperadas.py` gera com o `cli aovivo`
// verdadeiro, e exige os mesmos ficheiros e as mesmas linhas. Por isso aqui não se melhora nada:
// um defeito do Python copia-se, e corrige-se nos dois ao mesmo tempo.
//
// Sem rede e sem R2: quem chama dá o `ler` (o texto de um ficheiro da árvore, ou `null`) e o `pedir`
// (a ficha de um jogo, ou um erro com `fonteMal` quando a APL inteira não responde).
import { ficha, emCurso } from './ficha.js';

export const TERMINADO = 'Jogo Terminado';
/** `cli.SEM_COMECAR` */
export const SEM_COMECAR = 'Jogo sem começar';
/** `cli.PARADOS` */
const PARADOS = ['Jogo Adiado', 'Jogo Suspendido'];
/** `modelos.POR_COMECAR` */
const POR_COMECAR = ['Jogo sem começar', 'Jogo não iniciado'];
/** `cli.PREJOGO_CADA`: de 10 em 10 voltas de 30 s, 5 min */
export const PREJOGO_CADA = 10;
/** `cli.TOLERANCIA_DO_APITO`, em minutos */
const TOLERANCIA_DO_APITO = 15;
/** os valores por omissão do `cli aovivo`: `--antes`, `--janela`, `--cada-atraso`, `--atraso-max` */
export const POR_OMISSAO = { antes: 25, janela: 3, cadaAtraso: 10, atrasoMax: 8 };

// ─── o `json.dumps` do Python, porque os ficheiros se comparam byte a byte ───

/**
 * O texto que o `json.dumps(valor, ensure_ascii=False, indent=...)` do Python daria. Sem `indent`
 * separa com ", " e ": " (a `agenda.json`), e com ele cada valor vai numa linha. As cadeias
 * escapam-se como no Python com `ensure_ascii=False`: aspas, barra e os caracteres de controlo, o que
 * o `JSON.stringify` também faz. **Números só inteiros**: nestes ficheiros não há outros, e um `1.0`
 * do Python não se distingue de um `1` em JavaScript.
 */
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

// ─── o relógio de Lisboa ───

/**
 * O dia, a hora e os minutos desde a meia-noite em Lisboa, de um instante. Os jogos estão marcados
 * em hora de Lisboa, e o Python compara instantes (`datetime.combine(hoje, hora, LISBOA)`); aqui
 * compara-se em minutos do mesmo dia, o que dá o mesmo excepto na noite em que a hora muda — e a
 * essa hora não há jogos.
 */
export function emLisboa(ms) {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Europe/Lisbon', year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
  }).formatToParts(new Date(ms)).map((x) => [x.type, x.value]));
  return {
    dia: `${p.year}-${p.month}-${p.day}`,
    hm: `${p.hour}:${p.minute}`,
    minutos: Number(p.hour) * 60 + Number(p.minute) + Number(p.second) / 60 + (ms % 1000) / 60000,
  };
}

/** `datetime.strptime(hora[:5], "%H:%M")`, em minutos; `null` se não se lê */
function minutosDe(hora) {
  const m = /^(\d{1,2}):(\d{1,2})$/.exec(String(hora).slice(0, 5));
  if (!m || Number(m[1]) > 23 || Number(m[2]) > 59) return null;
  return Number(m[1]) * 60 + Number(m[2]);
}

const nulo = (v) => v === null || v === undefined;

// ─── `modelos.py` ───

/** `modelos.por_comecar` */
export function porComecar(situacao) {
  return !!situacao && POR_COMECAR.some((p) => situacao.trim().startsWith(p));
}

/** `modelos.ficha_de_outro_dia`: a ficha é anterior ao jogo, e o jogo é hoje ou mais tarde */
export function fichaDeOutroDia(dataDaFicha, dataDoJogo, hoje) {
  const dia = (v) => (v && /^\d{4}-\d{2}-\d{2}/.test(String(v)) ? String(v).slice(0, 10) : null);
  const f = dia(dataDaFicha);
  const j = dia(dataDoJogo);
  return f !== null && j !== null && f < j && j >= hoje;
}

// ─── `cli.py` ───

/** `cli._convocatoria_completa`: cinco jogadores em pista de cada lado, sem a equipa técnica */
function convocatoriaCompleta(guardada) {
  const equipas = guardada.equipas || [];
  return equipas.length === 2
    && equipas.every((e) => (e.jogadores || []).filter((p) => !p.papel).length >= 5);
}

/** `cli._vale_a_ficha`: se esta volta pede a ficha de um jogo que está na janela ao vivo */
export function valeAFicha(guardada, inicio, agora, ronda) {
  if (guardada === null) return true;
  const estado = guardada.estado;
  if (estado === TERMINADO) return false;
  const deVez = PREJOGO_CADA <= 1 || ronda % PREJOGO_CADA === 1;
  if (PARADOS.includes(estado)) return deVez;
  if (estado !== SEM_COMECAR) return true;
  if (agora < inicio) return deVez && !convocatoriaCompleta(guardada);
  if (agora - inicio <= TOLERANCIA_DO_APITO) return true;
  return deVez;
}

/** `cli._marcar_em_curso`: a marca de "a decorrer" numa entrada da agenda, a partir da ficha */
export function marcarEmCurso(entrada, dados) {
  if (!entrada) return;
  if (emCurso(dados.situacao)) {
    entrada.ao_vivo = true;
    for (const k of ['periodo', 'relogio', 'situacao']) if (dados[k]) entrada[k] = dados[k];
  } else {
    for (const k of ['ao_vivo', 'periodo', 'relogio', 'situacao']) delete entrada[k];
  }
}

/** `cli._nomes_do_calendario`: uma ficha sem equipas fica com os nomes do calendário */
function nomesDoCalendario(dados, casa, fora) {
  if (!dados.casa && casa) dados.casa = casa;
  if (!dados.fora && fora) dados.fora = fora;
}

/** `cli._contexto_da_ficha`: o escalão, a série e a jornada, que a página da fonte não traz */
function contextoDaFicha(entrada, antigo, comp) {
  const contexto = {
    competicao_id: entrada.comp ?? null,
    categoria: entrada.cat ?? null,
    grupo_id: entrada.grupo_id ?? null,
    grupo_nome: entrada.grupo_nome ?? null,
    serie: entrada.serie ?? null,
  };
  for (const k of Object.keys(contexto)) if (!nulo(antigo[k])) contexto[k] = antigo[k];
  let jornada = antigo.jornada ?? null;
  if (jornada === null && entrada.comp) {
    const j = (comp?.jogos || []).find((x) => x.id === entrada.id);
    jornada = j ? (j.jornada ?? null) : null;
  }
  contexto.jornada = jornada;
  return contexto;
}

/** `cli._actualizar_calendario`: o resultado na linha do jogo, no ficheiro da competição */
function actualizarCalendario(comp, jogo, gc, gf, aoVivo) {
  for (const j of comp.jogos) {
    if (j.id === jogo.id) {
      j.golos_casa = gc;
      j.golos_fora = gf;
      if (aoVivo) j.ao_vivo = true;
      else delete j.ao_vivo;
    }
  }
}

/** `rondas.acumular_pedidos`: os pedidos desta volta somados ao total do dia */
function acumularPedidos(meta, porTipo, dia) {
  const anterior = meta.pedidos_dia || {};
  const total = { ...(anterior.dia === dia ? anterior.por_tipo || {} : {}) };
  for (const [tipo, n] of Object.entries(porTipo)) total[tipo] = (total[tipo] ?? 0) + n;
  return { dia, por_tipo: total, total: Object.values(total).reduce((a, b) => a + b, 0) };
}

/** `cli._proxima_hora`: a hora do próximo jogo de hoje que ainda não começou */
function proximaHora(agenda, hoje, hm) {
  const horas = agenda.filter((j) => j.data === hoje && j.hora && j.hora.slice(0, 5) > hm)
    .map((j) => j.hora.slice(0, 5)).sort();
  return horas[0] ?? null;
}

/**
 * **Uma volta**: o `comando_aovivo`, sem o fecho do jogo.
 *
 * @param {object} p
 * @param {(caminho: string) => Promise<string|null>} p.ler o texto de um ficheiro da árvore
 *   (`agenda.json`, `match/1001.json`, …), ou `null` se não existe
 * @param {(id: number) => Promise<string>} p.pedir a ficha da APL; um erro com `fonteMal: true`
 *   quando a falha é da fonte inteira (rede, tempo esgotado, 429, 5xx) e não só desta página
 * @param {number} p.agora o instante, em ms
 * @param {{ronda?: number, so?: number[]|null, todos?: boolean}} [p.opcoes]
 * @returns {Promise<{escritos: Record<string,string>, linhas: Record<string,string>,
 *   pedidos: number, falhados: number, porTipo: Record<string,number>, provasTocadas: number[],
 *   motivos: Record<string,string>}>}
 */
export async function volta({ ler, pedir, agora, opcoes = {} }) {
  const o = { ...POR_OMISSAO, ronda: 1, so: null, todos: false, ...opcoes };
  const lx = emLisboa(agora);
  const hoje = lx.dia;
  const escritos = {};
  const actual = async (c) => (c in escritos ? escritos[c] : ler(c));
  const agenda = lerJson(await ler('agenda.json')).jogos;
  const so = new Set(o.so || []);
  const escolhido = so.size ? (j) => so.has(j.id) : () => true;

  /** `guardada`: a ficha publicada; uma de outro dia conta como "sem começar" */
  const guardada = async (id, dataDoJogo = null) => {
    let g;
    try {
      const t = await actual(`match/${id}.json`);
      if (t === null) return null;
      g = lerJson(t);
    } catch {
      return null;
    }
    if (g.estado === TERMINADO && dataDoJogo && fichaDeOutroDia(g.data, dataDoJogo, hoje)) {
      return { ...g, estado: SEM_COMECAR, situacao: SEM_COMECAR, equipas: [] };
    }
    return g;
  };

  /** `na_janela`: começou, ou começa daqui a `antes` minutos, e ainda não passou a `janela` */
  const naJanela = (j) => {
    if (j.data !== hoje || !j.id || !j.hora || !escolhido(j)) return null;
    const inicio = minutosDe(j.hora);
    if (inicio === null) return null;
    return lx.minutos - o.janela * 60 <= inicio && inicio <= lx.minutos + o.antes ? inicio : null;
  };

  /** `em_atraso`: hoje, fora da janela, e ainda sem resultado */
  const emAtraso = async (j) => {
    if (j.data !== hoje || !j.id || !j.hora || !escolhido(j)) return false;
    const inicio = minutosDe(j.hora);
    if (inicio === null) return false;
    if (inicio >= lx.minutos - o.janela * 60) return false;
    if (lx.minutos - inicio > o.atrasoMax * 60) return false;
    const g = await guardada(j.id, j.data);
    if (g !== null && g.estado === SEM_COMECAR) return false;
    return nulo(j.gc) || !!j.ao_vivo;
  };

  const acorda = [];
  let emEspera = 0;
  for (const j of agenda) {
    const inicio = naJanela(j);
    if (inicio === null) continue;
    const g = await guardada(j.id, j.data);
    if (o.todos || valeAFicha(g, inicio, lx.minutos, o.ronda)) acorda.push(j);
    else if (g === null || g.estado !== TERMINADO) emEspera += 1;
  }
  if (o.cadaAtraso <= 1 || o.ronda % o.cadaAtraso === 1) {
    const vistos = new Set(acorda.map((j) => j.id));
    for (const j of agenda) if (!vistos.has(j.id) && (await emAtraso(j))) acorda.push(j);
  }
  const porVir = agenda.filter((j) => j.data === hoje && j.hora && escolhido(j) && j.hora.slice(0, 5) > lx.hm).length;
  const proximo = proximaHora(agenda.filter(escolhido), hoje, lx.hm) ?? '';
  const resultado = { escritos, pedidos: 0, falhados: 0, porTipo: {}, provasTocadas: [], motivos: {} };

  if (!acorda.length) {
    return { ...resultado, linhas: { a_decorrer: String(emEspera), por_vir: String(porVir), proximo } };
  }

  const porId = new Map(agenda.map((j) => [j.id, j]));
  const comps = new Map();
  /** o ficheiro da competição, lido uma vez por volta e escrito no fim de cada jogo que lhe mexe */
  const comp = async (id) => {
    if (!comps.has(id)) {
      const t = await actual(`comp/${id}.json`);
      comps.set(id, t === null ? null : lerJson(t));
    }
    return comps.get(id);
  };
  const escreverComp = (id) => { escritos[`comp/${id}.json`] = pyjson(comps.get(id), 1); };
  const tocadas = new Set();
  let mudou = 0;
  let porFechar = emEspera;
  const porLer = [];
  // o motivo de cada ficha que fica por ler, numa frase, para o `/estado` (20/12/2026): o Python
  // escreve-o no stderr, que o contentor deita fora
  const motivos = {};

  for (const [n, j] of acorda.entries()) {
    let pagina;
    resultado.pedidos += 1;
    resultado.porTipo.ficha = (resultado.porTipo.ficha ?? 0) + 1;
    try {
      pagina = await pedir(j.id);
    } catch (e) {
      resultado.falhados += 1;
      porLer.push(j.id);
      porFechar += 1;
      motivos[j.id] = String(e?.message ?? e);
      if (e?.fonteMal) {
        // a APL não está a responder: os jogos seguintes ficam para a volta seguinte, sem lhe pedir
        // mais nada nesta
        const resto = acorda.slice(n + 1).map((x) => x.id);
        porLer.push(...resto);
        porFechar += resto.length;
        for (const i of resto) motivos[i] = 'não se pediu: a APL não respondeu à anterior';
        break;
      }
      continue;
    }
    try {
      const fx = ficha(pagina, j.id);
      const alvo = `match/${j.id}.json`;
      const antigoTexto = await actual(alvo);
      const antigo = antigoTexto === null ? {} : lerJson(antigoTexto);
      if (fx.estado === TERMINADO && !emCurso(antigo.situacao) && fichaDeOutroDia(fx.data, j.data, hoje)) {
        // a APL ainda serve a ficha de quando o jogo estava marcado: não é deste jogo
        porFechar += 1;
        continue;
      }
      if (fx.estado !== TERMINADO) porFechar += 1;
      if (nulo(fx.golos_casa)) continue;
      const comecou = !porComecar(fx.situacao || fx.estado);
      const dados = { ...fx };
      if (!comecou) { dados.golos_casa = null; dados.golos_fora = null; }
      Object.assign(dados, contextoDaFicha(j, antigo, j.comp ? await comp(j.comp) : null));
      nomesDoCalendario(dados, j.casa, j.fora);
      // o Mérito e a grelha vêm do boletim, que só chega depois do apito: ficam os da ronda completa
      if ('merito' in antigo) dados.merito = antigo.merito;
      if ('em_pista' in antigo) dados.em_pista = antigo.em_pista;
      const novo = pyjson(dados, 1);
      const entrada = porId.get(j.id);
      const resultadoMudou = () => (entrada.gc ?? null) !== (fx.golos_casa ?? null)
        || (entrada.gf ?? null) !== (fx.golos_fora ?? null);
      const calendario = async () => {
        const c = await comp(j.comp);
        if (c === null) return;
        actualizarCalendario(c, j, fx.golos_casa, fx.golos_fora, fx.estado !== TERMINADO);
        escreverComp(j.comp);
      };
      if (antigoTexto !== null && antigoTexto === novo) {
        // a ficha não mudou, mas a marca da agenda e o resultado da lista podem ter ficado para trás
        const antes = entrada.ao_vivo ?? null;
        marcarEmCurso(entrada, dados);
        if (comecou && resultadoMudou()) {
          entrada.gc = fx.golos_casa;
          entrada.gf = fx.golos_fora;
          await calendario();
          if (fx.estado === TERMINADO) tocadas.add(j.comp);
          mudou += 1;
        } else if ((entrada.ao_vivo ?? null) !== antes) {
          mudou += 1;
        }
        continue;
      }
      escritos[alvo] = novo;
      if (comecou) { entrada.gc = fx.golos_casa; entrada.gf = fx.golos_fora; }
      marcarEmCurso(entrada, dados);
      if (comecou) await calendario();
      if (fx.estado === TERMINADO && antigo.estado !== TERMINADO) tocadas.add(j.comp);
      mudou += 1;
    } catch (e) {
      // uma ficha estranha não pára os outros jogos
      porLer.push(j.id);
      porFechar += 1;
      motivos[j.id] = `não se tratou: ${e?.message ?? e}`;
    }
  }

  if (mudou) {
    escritos['agenda.json'] = pyjson({ jogos: agenda });
    const meta = lerJson(await actual('meta.json'));
    meta.generated_at = `${new Date(agora).toISOString().slice(0, 19)}+00:00`;
    meta.ao_vivo = true;
    meta.pedidos_fonte = resultado.pedidos;
    meta.pedidos_falhados = resultado.falhados;
    meta.pedidos_por_tipo = Object.fromEntries(Object.entries(resultado.porTipo).sort());
    meta.pedidos_dia = acumularPedidos(meta, resultado.porTipo, hoje);
    // `tabelas_incompletas` fica: só muda quando uma tabela muda, e isso é o fecho, no contentor
    escritos['meta.json'] = pyjson(meta, 1);
  }
  resultado.provasTocadas = [...tocadas].sort((a, b) => a - b);
  resultado.motivos = motivos;
  return {
    ...resultado,
    linhas: {
      a_decorrer: String(porFechar),
      por_ler: porLer.join(','),
      lidos: acorda.filter((j) => !porLer.includes(j.id)).map((j) => j.id).join(','),
      por_vir: String(porVir),
      proximo,
    },
  };
}

/**
 * `contentor._terminados`: dos jogos dados, os que a ficha publicada dá por terminados — **e do dia
 * do jogo** (uma ficha de outro dia não conta, ver `fichaDeOutroDia`). É o que diz ao despertador que
 * um jogo saiu do bloco. Zero pedidos: lê a árvore.
 */
export async function terminadosDe(ids, ler, agora) {
  const hoje = emLisboa(agora).dia;
  const fora = [];
  let datas = null;
  for (const i of ids) {
    let f;
    try {
      const t = await ler(`match/${i}.json`);
      if (t === null) continue;
      f = lerJson(t);
    } catch {
      continue;
    }
    if (f.estado !== TERMINADO) continue;
    if (datas === null) {
      try {
        datas = new Map(lerJson(await ler('agenda.json')).jogos.map((j) => [j.id, j.data]));
      } catch {
        datas = new Map();
      }
    }
    if (fichaDeOutroDia(f.data, datas.get(i), hoje)) continue;
    fora.push(i);
  }
  return fora;
}
