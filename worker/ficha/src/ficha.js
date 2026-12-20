// **O leitor da ficha de jogo (`partido.asp`) em JavaScript** — 20/12/2026, Decisão 9 em
// `docs/02-arquitetura-e-stack.md`, segunda etapa.
//
// É a tradução de `scraper/src/hoquei/parsers/jogo.py` e `boletim.py`, função a função e pela mesma
// ordem, para a volta do ao vivo correr dentro do Durable Object sem contentor. **Dois leitores só
// são seguros se derem o mesmo**: o `teste.mjs` ao lado compara este com o de Python em cada ficha de
// `data-samples/fichas-esperadas/` (e nas fichas brutas que as voltas do DEV guardam), e qualquer
// diferença é uma falha. Por isso aqui não se melhora nada — um defeito do de Python copia-se, e
// corrige-se nos dois ao mesmo tempo.
//
// Ainda não entra em nenhum Worker publicado: vive em `worker/ficha/`, com a sua dependência, longe
// do `worker/raspador/` que os dois publicadores constroem.
// O `parse5` constrói a árvore pelas regras do HTML5, como o `lexbor` por baixo do `selectolax`, e
// isso importa: a APL fecha mais `</div>` do que abre antes do boletim, e um leitor que não recupere
// como um browser perde-o (medido a 20/12/2026 com o `node-html-parser`: sem boletim em 3 das 5).
import { parse } from 'parse5';

const MESES = { janeiro: 1, fevereiro: 2, 'março': 3, abril: 4, maio: 5, junho: 6,
  julho: 7, agosto: 8, setembro: 9, outubro: 10, novembro: 11, dezembro: 12 };
const ESTADOS = ['Jogo Terminado', 'Jogo Suspendido', 'Jogo Adiado', 'Jogo sem começar', 'Jogo não iniciado'];
const FECHADO = ['Jogo Terminado', 'Jogo Suspendido', 'Jogo Adiado', 'Jogo sem começar', 'Jogo não iniciado'];
const MOMENTOS = ['1ª parte', '2ª parte', 'Prolongamento 1ª parte', 'Prolongamento 2ª parte',
  'Desempate g.p.', 'Resultado final'];
/** `scraper/src/hoquei/nomes.py`, `ALIAS` */
const ALIAS = { 'HC LOURINHA': 'HC LOURINHÃ', 'A STRUART HCM': 'A STUART HCM' };
const VAZIOS = new Set(['area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr']);

// ─── o que o `selectolax` faz, com as mesmas regras ───

const eElemento = (no) => !!no.tagName;
/** `tag#id.classe`, e listas com vírgulas — só o que este leitor usa */
function corresponde(no, seletor) {
  return seletor.split(',').some((parte) => {
    const m = /^([a-z0-9]*)(?:#([\w-]+))?(?:\.([\w-]+))?$/i.exec(parte.trim());
    if (!m) throw new Error(`seletor que o leitor não conhece: ${parte}`);
    const [, tag, id, classe] = m;
    if (tag && no.tagName !== tag.toLowerCase()) return false;
    const attr = (n) => no.attrs.find((a) => a.name === n)?.value;
    if (id && attr('id') !== id) return false;
    if (classe && !(attr('class') ?? '').split(/\s+/).includes(classe)) return false;
    return true;
  });
}
/** os descendentes que correspondem, pela ordem do documento (o `css()` do `selectolax`) */
function todos(no, seletor, fora = []) {
  for (const f of no?.childNodes ?? []) {
    if (!eElemento(f)) continue;
    if (corresponde(f, seletor)) fora.push(f);
    todos(f, seletor, fora);
  }
  return fora;
}
const primeiro = (no, seletor) => todos(no, seletor)[0] ?? null;

/** o `strip()` do Python sem argumentos: espaços Unicode, como o `trim()` */
const tirar = (s) => s.trim();
const colapsar = (s) => s.replace(/\s+/gu, ' ').trim();

/** os nós de texto debaixo de `no`, pela ordem do documento, já com as entidades lidas */
function textos(no, fora = []) {
  for (const f of no.childNodes ?? []) {
    if (f.nodeName === '#text') fora.push(f.value);
    else if (eElemento(f)) textos(f, fora);
  }
  return fora;
}
/** `no.text(separator=" ")` e o `_texto` do `jogo.py` */
const texto = (no) => (no ? colapsar(textos(no).join(' ')) : '');
/** `no.text(strip=True)`: cada pedaço aparado, colados sem nada */
const textoAparado = (no) => textos(no).map(tirar).join('');

/** o `.html` do `selectolax` (lexbor): etiquetas em minúsculas, e o texto escapado como ele o escreve */
function html(no) {
  if (no.nodeName === '#text') {
    return no.value.replace(/&/g, '&amp;').replace(/\u00a0/g, '&nbsp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  if (!eElemento(no)) return '';
  const tag = no.tagName;
  const dentro = (no.childNodes ?? []).map(html).join('');
  if (!tag) return dentro;
  return VAZIOS.has(tag) ? `<${tag}>` : `<${tag}>${dentro}</${tag}>`;
}

const inteiro = (v) => (/^\d+$/.test(v) ? Number(v) : null);
const canonico = (nome) => (nome ? (ALIAS[nome.trim()] ?? nome) : nome);

export function emCurso(situacao) {
  if (!situacao) return false;
  const s = situacao.trim();
  return !FECHADO.some((f) => s.startsWith(f)) && !s.toLowerCase().includes('come');
}

// ─── cronologia ───

function classificar(t) {
  t = t.trim();
  let m;
  if (/^jogo terminado/i.test(t)) return ['fim_jogo', null, null];
  if (/^jogo n[ãa]o iniciado/i.test(t)) return ['por_iniciar', null, null];
  if ((m = /^in[íi]cio d[ae]\s*(\d+)/i.exec(t))) return ['inicio_parte', null, Number(m[1])];
  if ((m = /^final d[ae]\s*(\d+)/i.exec(t))) return ['fim_parte', null, Number(m[1])];
  if ((m = /^falta\s+(\d+)\s+para/i.exec(t))) return ['falta_equipa', null, Number(m[1])];
  if (/^desconto de tempo/i.test(t)) return ['desconto_tempo', null, null];
  if (/^golo para/i.test(t)) {
    const variante = /de livre direto/i.test(t) ? 'livre_direto' : /de pen[áa]lti/i.test(t) ? 'penalti' : null;
    return ['golo', variante, null];
  }
  if ((m = /^(?:(\d+)[ºo°]\s*)?cart[ãa]o\s+(amarelo|azul|vermelho)/i.exec(t))) {
    return ['cartao', m[2].toLowerCase(), m[1] ? Number(m[1]) : null];
  }
  if (/^pen[áa]lti para/i.test(t)) return ['penalti_falhado', 'penalti', null];
  if (/^livre direto para/i.test(t)) return ['livre_direto_falhado', 'livre_direto', null];
  return ['desconhecido', null, null];
}

function equipaDoTexto(t) {
  t = t.trim();
  let m;
  if ((m = /\bpara\s+(.+?)(?:\s+de (?:Livre Direto|Pen[áa]lti))?$/iu.exec(t))) return m[1].trim() || null;
  if ((m = /cart[ãa]o\s+[\p{L}\p{N}_]+\s*-\s*(.+)$/iu.exec(t))) return m[1].trim() || null;
  return null;
}

export function cronologia(arvore) {
  const bloco = primeiro(arvore, 'div#desarrollo');
  if (!bloco) return [];
  const cruas = [];
  for (const linha of todos(bloco, 'tr')) {
    const celulas = todos(linha, 'td');
    if (celulas.length !== 3) continue;
    const relogio = texto(primeiro(celulas[0], 'span.box_tiempo')) || null;
    let resultado = null;
    const caixa = primeiro(celulas[1], 'div.box_result');
    if (caixa) {
      const m = /(\d+)\s*-\s*(\d+)/.exec(texto(caixa));
      if (m) resultado = [Number(m[1]), Number(m[2])];
    }
    const partes = html(celulas[2]).split(/<br\s*\/?>/)
      .map((p) => colapsar(p))
      .map((p) => p.replace(/<[^>]+>/g, ' ').trim())
      .filter((p) => p.trim())
      .map((p) => colapsar(p));
    cruas.push([relogio, partes.join(' | '), resultado]);
  }
  cruas.reverse();

  const eventos = [];
  let parteAtual = null, duracaoAtual = null, decorridoAntes = 0;
  cruas.forEach(([relogio, t, resultado], i) => {
    const corte = t.indexOf(' | ');
    const cabeca = corte < 0 ? t : t.slice(0, corte);
    const cauda = corte < 0 ? '' : t.slice(corte + 3);
    const [tipo, variante, numero] = classificar(cabeca);
    let segundos = null, m;
    if (relogio && (m = /^(\d+):(\d{2})$/.exec(relogio))) segundos = Number(m[1]) * 60 + Number(m[2]);
    if (tipo === 'inicio_parte') {
      if (parteAtual !== null && duracaoAtual !== null) decorridoAntes += duracaoAtual;
      parteAtual = numero; duracaoAtual = segundos;
    }
    let minuto = null;
    if (segundos !== null && duracaoAtual !== null) minuto = Math.floor((decorridoAntes + Math.max(0, duracaoAtual - segundos)) / 60);
    let jogador = null, assistencia = null;
    if (cauda) {
      if ((m = /assist[êe]ncia por\s+(.+)$/i.exec(cauda))) assistencia = m[1].trim();
      let primeiro = cauda.split(' | ')[0];
      primeiro = primeiro.replace(/^(?:marcado|falhado|defendido) por\s+/i, '');
      if (!/^assist[êe]ncia por/i.test(primeiro)) jogador = primeiro.trim() || null;
    }
    const equipa = canonico(equipaDoTexto(cabeca) ?? (tipo === 'desconto_tempo' && cauda ? cauda.split(' | ')[0].trim() : null));
    if (tipo === 'desconto_tempo') jogador = null;
    eventos.push({
      ordem: i, tipo, relogio, parte: tipo !== 'inicio_parte' ? parteAtual : numero, minuto,
      equipa, jogador, assistencia, variante,
      numero: tipo === 'falta_equipa' || tipo === 'cartao' ? numero : null,
      golos_casa: resultado ? resultado[0] : null, golos_fora: resultado ? resultado[1] : null, texto: t,
    });
  });
  return eventos;
}

// ─── cabeçalho e equipas ───

const doisDigitos = (n) => String(n).padStart(2, '0');

function competicaoDoTexto(bruto, estado, equipaFora) {
  const m = /\d{1,2} de [a-zç]+ de \d{4}/i.exec(bruto);
  if (!m) return null;
  let antes = bruto.slice(0, m.index);
  antes = antes.replace(/^.*?\d+[ªa]\s*[Pp]arte\s*\(\d{1,2}:\d{2}\)/s, '');
  for (const ancora of [estado, equipaFora]) {
    if (ancora && antes.includes(ancora)) antes = antes.slice(antes.lastIndexOf(ancora) + ancora.length);
  }
  antes = antes.replace(/\s*(?:\d+[ªa]\s*feira|segunda|ter[çc]a|quarta|quinta|sexta|s[áa]bado|domingo)(?:-feira)?\s*,\s*$/i, '');
  return antes.replace(/^[ |]+|[ |]+$/g, '') || null;
}

function cabecalho(arvore, equipaFora) {
  const bloco = primeiro(arvore, 'div#resultado');
  const bruto = texto(bloco);
  const d = { estado: ESTADOS.find((e) => bruto.includes(e)) ?? null };
  let m;
  if ((m = /(\d+)\s*-\s*(\d+)/.exec(bruto))) { d.golos_casa = Number(m[1]); d.golos_fora = Number(m[2]); }
  if ((m = /(\d{1,2}) de ([a-zç]+) de (\d{4})/i.exec(bruto))) {
    const mes = MESES[m[2].toLowerCase()];
    if (mes) d.data = `${m[3]}-${doisDigitos(mes)}-${doisDigitos(m[1])}`;
  }
  if ((m = /de \d{4}\s*\|?\s*(\d{1,2})[.:](\d{2})/.exec(bruto)) || (m = /\b(\d{1,2})[.:](\d{2})\b/.exec(bruto))) {
    d.hora = `${doisDigitos(m[1])}:${m[2]}:00`;
  }
  if ((m = /Recinto:\s*(.+?)\s*(?:[ÁA]rbitros?:|$)/.exec(bruto))) d.recinto = m[1].trim() || null;
  if ((m = /[ÁA]rbitros?:\s*(.+)$/.exec(bruto))) {
    const lista = m[1].split(/FICHA DE JOGO|BOLETIM DE JOGO/)[0];
    d.arbitros = lista.split(',').map((a) => a.trim()).filter(Boolean);
  }
  const faltas = todos(bloco, 'div.box_faltas').map(texto).filter((f) => /^\d+$/.test(f)).map(Number);
  d.faltas = faltas.length >= 2 ? faltas.slice(0, 2) : [null, null];
  const spans = todos(bloco, 'span').map(textoAparado);
  if (spans.length >= 5) {
    d.situacao = spans[3] || null;
    d.competicao = spans[4] || null;
  } else {
    d.competicao = competicaoDoTexto(bruto, d.estado, equipaFora);
  }
  const sit = d.situacao;
  if (sit) {
    if ((m = /(\d+[ªa]\s*[Pp]arte)\s*\((\d{1,2}:\d{2})\)/.exec(sit))) { d.periodo = m[1]; d.relogio = m[2]; }
    else if (emCurso(sit)) d.periodo = sit;
  }
  return d;
}

export function equipasFicha(arvore) {
  const bloco = primeiro(arvore, 'div#jugadores');
  if (!bloco) return [];
  const equipas = [];
  for (const tabela of todos(bloco, 'table')) {
    const linhas = todos(tabela, 'tr');
    if (!linhas.length) continue;
    const actual = { nome: canonico(texto(linhas[0])) || '', jogadores: [] };
    for (const linha of linhas.slice(1)) {
      const c = todos(linha, 'td').map(texto);
      let numero, marca, nome, est, cartoes, papel;
      if (c.length === 12) { [numero, marca, nome] = [c[0], c[1], c[3]]; est = c.slice(4, 9); cartoes = c.slice(9, 12); papel = null; }
      else if (c.length === 11) { [numero, marca, nome] = [null, '', c[2]]; est = Array(5).fill('--'); cartoes = c.slice(8, 11); papel = c[0] || null; }
      else continue;
      if (!nome || nome === '--' || nome === 'Nome' || nome.toLowerCase().startsWith('total')) continue;
      const int = (v) => inteiro(v.trim());
      actual.jogadores.push({
        numero: numero || null, nome: nome.replaceAll('©', '').trim(), titular: marca.toUpperCase() === 'X',
        golos: int(est[0]), assistencias: int(est[1]), defesas: int(est[2]),
        penalidades: est[3] !== '--' ? est[3] : null, livres_diretos: est[4] !== '--' ? est[4] : null,
        cartoes_amarelos: int(cartoes[0]) || 0, cartoes_azuis: int(cartoes[1]) || 0, cartoes_vermelhos: int(cartoes[2]) || 0,
        papel,
      });
    }
    if (actual.jogadores.length) equipas.push(actual);
  }
  return equipas;
}

// ─── boletim ───

const celulas = (tr) => todos(tr, 'td,th').map((c) => textoAparado(c).replaceAll('\u00a0', ' ').trim());
const numeroDoBoletim = (v) => (/^\d+$/.test(v) ? Number(v) : null);

function oficiais(tabela) {
  const fora = {};
  for (const tr of todos(tabela, 'tr')) {
    const c = celulas(tr);
    if (c.length >= 2 && c[0].endsWith(':') && c[1]) fora[c[0].replace(/:+$/, '').trim()] = c[1];
  }
  return fora;
}

function parciais(tabela) {
  const valores = (marca) => {
    for (const tr of todos(tabela, 'tr')) {
      const c = celulas(tr);
      const i = c.lastIndexOf(marca);
      if (i >= 0 && c.length > i + 6) return c.slice(i + 1, i + 7).map(numeroDoBoletim);
    }
    return [];
  };
  const casa = valores('Visitada'), fora = valores('Visitante');
  if (!casa.length || !fora.length) return [];
  const n = Math.min(MOMENTOS.length, casa.length, fora.length);
  const saida = [];
  for (let i = 0; i < n; i++) {
    if (casa[i] !== null || fora[i] !== null) saida.push({ nome: MOMENTOS[i], casa: casa[i], fora: fora[i] });
  }
  return saida;
}

function horas(tabela, rotulo) {
  for (const tr of todos(tabela, 'tr')) {
    const c = celulas(tr);
    const i = c.indexOf(rotulo);
    if (i >= 0) return c.slice(i + 1).filter((x) => /^\d{1,2}:\d{2}$/.test(x));
  }
  return [];
}

function faltasPorParte(tabela) {
  const linhas = todos(tabela, 'tr').map(celulas);
  for (let i = 0; i < linhas.length; i++) {
    const c = linhas[i];
    if (c.some((x) => x.startsWith('TOTAL DE FALTAS')) && c.includes('TEMPO NORMAL')) {
      const primeira = c.slice(c.indexOf('TEMPO NORMAL') + 1);
      const saida = [];
      // o `primeira[i + 1]` do Python rebenta se "1ª PARTE" for a última célula; aqui dava `undefined`
      if (primeira.includes('1ª PARTE')) saida.push(numeroDoBoletim(primeira[primeira.indexOf('1ª PARTE') + 1] ?? ''));
      const seguinte = linhas[i + 1] ?? [];
      if (seguinte.includes('2ª PARTE')) saida.push(numeroDoBoletim(seguinte[seguinte.indexOf('2ª PARTE') + 1] ?? ''));
      return saida.filter((x) => x !== null);
    }
  }
  return [];
}

function capitao(tabela) {
  for (const tr of todos(tabela, 'tr')) {
    const c = celulas(tr);
    if (c.length >= 4 && c[2] === 'C' && c[1]) return c[1];
  }
  return null;
}

export function boletim(arvore) {
  const acta = primeiro(arvore, '#acta');
  if (!acta) return null;
  const t = todos(acta, 'table');
  if (t.length < 4) return null;
  return {
    oficiais: oficiais(t[0]), parciais: parciais(t[1]),
    faltas_casa: faltasPorParte(t[2]), faltas_fora: faltasPorParte(t[3]),
    inicio: horas(t[1], 'Hora/inicio'), termo: horas(t[1], 'Hora/termo'),
    capitao_casa: capitao(t[2]), capitao_fora: capitao(t[3]),
  };
}

// ─── a ficha ───

/** `ficha(html, id)` do `jogo.py`, já como o `para_dicionario` a escreve */
export function ficha(pagina, id) {
  const arvore = parse(pagina);
  const equipas = equipasFicha(arvore);
  const cab = cabecalho(arvore, equipas.length > 1 ? equipas[1].nome : null);
  return {
    id, competicao: cab.competicao ?? null,
    casa: equipas[0]?.nome ?? '', fora: equipas[1]?.nome ?? '',
    golos_casa: cab.golos_casa ?? null, golos_fora: cab.golos_fora ?? null,
    estado: cab.estado ?? null, data: cab.data ?? null, hora: cab.hora ?? null,
    recinto: cab.recinto ?? null, arbitros: cab.arbitros ?? [], faltas: cab.faltas ?? [null, null],
    situacao: cab.situacao ?? null, periodo: cab.periodo ?? null, relogio: cab.relogio ?? null,
    equipas, cronologia: cronologia(arvore), boletim: boletim(arvore),
  };
}
