// As decisões do Worker do contentor, sem nada da Cloudflare, para se testarem em Node.

/**
 * Só quem tem a chave lança o contentor. O Worker está num endereço público, e cada arranque
 * custa tempo de instância; na 2c há-de custar pedidos à APL.
 *
 * Compara-se o resumo SHA-256 das duas, byte a byte e sempre até ao fim: uma comparação que
 * pára no primeiro byte diferente diz, pelo tempo que demora, quantos bytes estavam certos.
 */
export async function autorizado(cabecalho, chave) {
  if (!chave || typeof cabecalho !== 'string' || !cabecalho.startsWith('Bearer ')) return false;
  const resumo = async (t) => new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(t)));
  const [a, b] = await Promise.all([resumo(cabecalho.slice(7)), resumo(chave)]);
  let diferenca = 0;
  for (let i = 0; i < a.length; i++) diferenca |= a[i] ^ b[i];
  return diferenca === 0;
}

/**
 * O que fica guardado no fim de uma corrida. O `monitor()` resolve quando o processo sai com 0 e
 * rejeita com um erro que traz `exitCode` quando sai com outro (documentação dos Containers, lida
 * a 03/12/2026).
 */
export function fimDaCorrida(inicio, fim, erro) {
  const segundos = Math.round((Date.parse(fim) - Date.parse(inicio)) / 100) / 10;
  if (erro === undefined) return { estado: 'acabou', codigo: 0, inicio, fim, segundos };
  const codigo = typeof erro?.exitCode === 'number' ? erro.exitCode : null;
  return { estado: 'falhou', codigo, inicio, fim, segundos, erro: String(erro?.message ?? erro) };
}

/**
 * O que a tarefa mediu, lido da última linha que ela escreve — um objecto JSON.
 *
 * Lê-se aqui, e não no painel, porque o painel não o mostrou. Medido a 04/12/2026, na primeira
 * corrida que acabou bem: os registos do contentor só tinham os eventos do Worker, e as métricas
 * de uma instância que viveu 9 s marcavam 0,88 MiB de memória e 0 % de CPU — menos do que o
 * Python precisa para arrancar. Sem esta linha, um código 0 não distingue a ronda inteira de um
 * programa que saiu cedo.
 */
export function medidaDoEnsaio(saida) {
  const linhas = String(saida ?? '').trim().split('\n').reverse();
  for (const l of linhas) {
    try {
      const m = JSON.parse(l);
      if (m && typeof m === 'object' && !Array.isArray(m)) return m;
    } catch { /* uma linha que não é JSON: segue-se para a anterior */ }
  }
  return null;
}

// O `exec` pode não herdar o ambiente da imagem, e a documentação não o diz: vai o mínimo, escrito.
const BASE = { PATH: '/usr/local/bin:/usr/bin:/bin', LANG: 'C.UTF-8', HOME: '/tmp' };

/**
 * **Os dois ambientes, e o que cada um pode tocar** (12/12/2026, "A fase 2 em produção" no
 * `docs/02`). O mesmo código corre no Worker de DEV e no de produção, e a configuração só diz qual
 * é (`OBJECTO`, nas `vars` do `wrangler.toml` e do `wrangler.producao.toml`). **O resto está aqui,
 * junto, e não espalhado pelos dois ficheiros:** um balde de produção com a origem `testes`, ou
 * ao contrário, punha os pedidos de um ambiente na conta do outro, ou os dados de testes no site
 * de toda a gente. E a chave do R2 que cada Worker recebe só chega ao balde dele, por isso um
 * `OBJECTO` trocado falha a escrever, em vez de escrever no sítio errado.
 */
export const AMBIENTES = {
  dev: {
    R2_BALDE: 'ok4sticks-dados-testes', ORIGEM_RONDA: 'testes', intervalo: 2, todos: false,
    ENDERECO: 'https://ok4sticks-raspador-dev.torneiopa.workers.dev',
    // **o ao vivo em voltas curtas** (20/12/2026, ver `TAREFAS.volta`): só no DEV até passar o
    // ensaio de avarias; produção continua no ciclo longo
    voltas: true,
    // **e a volta dentro do objecto, sem contentor** (20/12/2026, passo 2b.2 da Decisão 9): o objecto
    // pede as fichas e escreve no balde pela ligação `BALDE`, que só o `wrangler.toml` do DEV tem
    voltaNoObjecto: true,
  },
  producao: {
    R2_BALDE: 'ok4sticks-dados', ORIGEM_RONDA: 'producao', intervalo: 1, todos: true,
    ENDERECO: 'https://ok4sticks-raspador.torneiopa.workers.dev',
    voltas: false,
    voltaNoObjecto: false,
  },
};

/** O ambiente deste Worker; sem um `OBJECTO` conhecido, nada arranca. */
export function ambiente(env) {
  const a = AMBIENTES[env?.OBJECTO];
  if (!a) throw new Error(`OBJECTO desconhecido: ${env?.OBJECTO}`);
  return { ...a, nome: env.OBJECTO };
}

/** A consola: é a ela que se diz quantos pedidos se fizeram à APL (`scraper/src/hoquei/registo.py`). */
export const OBSERVADOR = 'https://hoquei-observador.torneiopa.workers.dev';

/** O que a ronda e o ao vivo levam: a chave do balde deste ambiente e a da consola. */
const DA_FONTE = (env) => {
  const a = ambiente(env);
  return {
    ...BASE,
    R2_CONTA: env.R2_CONTA, R2_CHAVE_ID: env.R2_CHAVE_ID, R2_CHAVE_SEGREDO: env.R2_CHAVE_SEGREDO,
    R2_BALDE: a.R2_BALDE,
    OBSERVADOR,
    CHAVE_RONDAS: env.CHAVE_RONDAS, ORIGEM_RONDA: a.ORIGEM_RONDA,
  };
};

/**
 * O que o contentor sabe fazer, e o que cada coisa custa à APL.
 *
 * * `ensaio` — uma ronda contra páginas gravadas, com a internet fechada. **0 pedidos.**
 * * `ronda` — a ronda normal do site de testes (etapa 2c, 04/12/2026), escrita no balde de testes.
 *   **~40 pedidos** fora de jornada (medido a 30/10/2026), a um por segundo, contados na consola
 *   como os do botão do site de testes. A internet abre, porque a fonte e o R2 estão lá fora.
 * * `aovivo` — no DEV, o piloto (05/12/2026): só os jogos escolhidos pelo dono, a um pedido de 2
 *   em 2 s. Em produção, todos os jogos do dia a um por segundo, como o `aovivo.sh`. **~95 a 135
 *   pedidos por jogo** (medido a 08/12/2026).
 *
 * `tecto` é o `sleep` em que o contentor arranca, e `inactividade` o que se dá ao
 * `setInactivityTimeout`: os dois só servem se tudo o resto falhar, e o ao vivo dura horas.
 */
export const TAREFAS = {
  ensaio: {
    internet: false, tecto: 1800, inactividade: 20 * 60 * 1000,
    comando: () => ['.venv/bin/python', '-m', 'hoquei.ensaio', '--destino', '/tmp/ensaio-v1'],
    ambiente: () => ({ ...BASE }),
  },
  ronda: {
    internet: true, tecto: 1800, inactividade: 20 * 60 * 1000,
    // `noite`: a das 23:30 do modo automático, com os boletins e o Mérito a rever
    comando: ({ noite } = {}) => ['.venv/bin/python', '-m', 'hoquei.contentor', 'ronda', ...(noite ? ['--noite'] : [])],
    // desde 19/12 a ronda também avisa o Worker: o pulso, e o plano no aviso final
    ambiente: (env) => ({ ...DA_FONTE(env), WORKER: ambiente(env).ENDERECO, CHAVE: env.CHAVE }),
  },
  aovivo: {
    internet: true, tecto: 6 * 3600, inactividade: 6 * 3600 * 1000,
    // `rondas`: o modo automático — a agenda da fonte no arranque e a ficha de cada jogo até ao
    // boletim (17/12/2026; até aí era uma ronda completa 40 min depois dos jogos)
    // no DEV, só os escolhidos a meio ritmo; em produção, todos os do dia a um pedido por segundo
    comando: ({ jogos, rondas }, env) => {
      const a = ambiente(env);
      return ['.venv/bin/python', '-m', 'hoquei.contentor', 'aovivo', '--jogos', jogos.join(','),
        '--intervalo', String(a.intervalo), ...(a.todos ? ['--todos'] : []), ...(rondas ? ['--rondas'] : [])];
    },
    // o contentor avisa o Worker do progresso de cada volta, com a mesma chave que o lança
    ambiente: (env) => ({ ...DA_FONTE(env), WORKER: ambiente(env).ENDERECO, CHAVE: env.CHAVE }),
  },
  /**
   * **Uma volta do ao vivo, e sai** (20/12/2026, Decisão 9 no `docs/02`). O despertador lança uma
   * de 30 em 30 s, por `exec`, num contentor que fica de pé entre elas a dormir. O mesmo custo à APL
   * do ciclo longo: é o mesmo `cli aovivo`, uma ficha por jogo a decorrer.
   *
   * O `timeout` do sistema é o tecto da volta, e mata-a mesmo que o objecto já não exista para
   * esperar por ela — que é precisamente o caso que o ensaio de avarias apanhou.
   */
  // **o fecho dos jogos que acabaram, quando as voltas são do objecto** (20/12/2026, passo 2b.3):
  // arranca, faz, e sai. O tecto é largo para um sábado com muitas provas a fechar ao mesmo tempo.
  fecho: {
    internet: true, tecto: 15 * 60, inactividade: 15 * 60 * 1000,
    comando: ({ provas, fichas, acabados }, env) => ['/usr/bin/timeout', '-k', '10', String(FECHO_TECTO_S),
      '.venv/bin/python', '-m', 'hoquei.contentor', 'fecho', '--provas', provas.join(','), '--fichas', fichas.join(','),
      '--acabados', acabados.join(','), '--intervalo', String(ambiente(env).intervalo)],
    ambiente: (env) => ({ ...DA_FONTE(env), WORKER: ambiente(env).ENDERECO, CHAVE: env.CHAVE }),
  },
  volta: {
    internet: true, tecto: 6 * 3600, inactividade: 6 * 3600 * 1000,
    comando: ({ jogos, rondas, tecto_s }, env) => {
      const a = ambiente(env);
      return ['/usr/bin/timeout', '-k', '10', String(tecto_s), '.venv/bin/python', '-m', 'hoquei.contentor', 'volta',
        '--jogos', jogos.join(','), '--intervalo', String(a.intervalo),
        ...(a.todos ? ['--todos'] : []), ...(rondas ? ['--rondas'] : [])];
    },
    ambiente: (env) => ({ ...DA_FONTE(env), WORKER: ambiente(env).ENDERECO, CHAVE: env.CHAVE }),
  },
};

const MIN = 60 * 1000;
/** a convocatória aparece ~25 min antes (medido a 04/10); o contentor arranca 5 min antes disso */
export const ANTES_MS = 30 * MIN;
/** a janela do `cli aovivo`: um jogo pode ter começado há 3 h e ainda contar */
export const DEPOIS_MS = 3 * 60 * MIN;
/** o pulso do despertador enquanto o contentor corre: vê se ele ainda está vivo */
export const PULSO_MS = 10 * MIN;

/**
 * **O vigia do ao vivo: de minuto a minuto, e não de 10 em 10** (19/12/2026).
 *
 * No sábado, 19/12, as 6 corridas do ao vivo morreram sem fim e o despertador, de 10 em 10 min,
 * só as relançou 12 a 21 min depois: 13 dos 19 jogos do dia tiveram esse buraco, a meio ou no
 * apito inicial. O despertador de 10 min via só se o contentor estava de pé; um processo parado
 * dentro de um contentor de pé passava por vivo até ao `tecto` de 6 h.
 */
export const VIGIA_MS = MIN;
/** sem aviso nem pulso há mais do que isto, o contentor está morto ou mudo (o pulso é de 30 s) */
export const SEM_SINAL_MS = 150 * 1000;
/**
 * o pulso diz há quanto tempo o processo não pede nada à fonte nem acaba uma volta; uma volta são
 * 30 s e a ronda depois dos jogos pede de segundo a segundo, por isso 5 min parado é encravado
 */
export const PARADO_S = 300;
/** o arranque (abrir o arquivo do R2 e a primeira volta) não se julga */
export const ARRANQUE_MS = 5 * MIN;

/**
 * **Se o ao vivo deixou de trabalhar, e porquê** — `null` quando está bem ou não é para julgar.
 * Os sinais só contam se forem desta corrida. Função pura: a decisão testa-se com a linha do
 * tempo de 19/12 sem contentor nenhum.
 */
export function vigiar(ultimo, progresso, pulso, agora) {
  if (ultimo?.estado !== 'a correr' || ultimo.tarefa !== 'aovivo') return null;
  const inicio = Date.parse(ultimo.inicio ?? '');
  if (!(agora - inicio > ARRANQUE_MS)) return null;
  const desta = (x) => (x?.em && x.em > ultimo.inicio ? Date.parse(x.em) : null);
  const sinal = Math.max(inicio, desta(progresso) ?? 0, desta(pulso) ?? 0);
  if (agora - sinal > SEM_SINAL_MS) {
    return { motivo: `sem sinal de vida há ${Math.round((agora - sinal) / 1000)} s`,
      ultimo_sinal: new Date(sinal).toISOString() };
  }
  if (desta(pulso) && pulso.parado_s > PARADO_S) {
    return { motivo: `o contentor responde mas o ciclo está parado há ${pulso.parado_s} s`,
      ultimo_sinal: new Date(sinal).toISOString() };
  }
  return null;
}

/**
 * **Uma corrida que trabalhou e acabou relança-se já; só a que saiu logo espera** (20/12/2026).
 * Devolve o instante antes do qual não se relança, ou 0.
 *
 * A pausa de 10 min existe para um contentor que sai ao arrancar — sem arquivo, um erro no
 * arranque — não ser relançado de 5 em 5 s a noite inteira. Até 20/12 apanhava toda a corrida do
 * ao vivo que acabasse, e por isso um processo morto, uma corrida que desistia depois de 10 voltas
 * a falhar, ou o tecto das 5 h deixavam os jogos que ainda decorriam 10 min sem ninguém. Visto a
 * ler o código para o ensaio de avarias, antes de acontecer num jogo.
 */
export const CORRIDA_CURTA_MS = 3 * MIN;
export function pausaAntesDeRelancar(ultimo) {
  if (ultimo?.tarefa !== 'aovivo' || !ultimo.fim || ultimo.fechada_por === 'vigia') return 0;
  const durou = Date.parse(ultimo.fim) - Date.parse(ultimo.inicio ?? '');
  if (durou >= CORRIDA_CURTA_MS) return 0;
  return Date.parse(ultimo.fim) + PULSO_MS;
}

/** o arranque do contentor não tem promessa; antes disto, `running` a falso ainda pode ser o arranque */
export const ARRANCAR_MS = 2 * MIN;

/**
 * **Uma corrida "a correr" sem contentor é uma corrida morta, e fecha-se logo** (19/12/2026).
 * Devolve a linha do histórico, ou `null` se não há nada a fechar.
 *
 * Na noite de 19/12 a corrida das 19:45 morreu às 20:30 e ficou "a correr" no `/estado` três horas
 * depois, sem contentor nenhum. Às 22:47 o "PRODUÇÃO · Publicar o contentor" leu isso e recusou
 * publicar a reparação — e há mais seis guardas, nos workflows e no `producao_a_pedir.py`, que
 * procuram o mesmo texto. Só se fechava quando alguém lançava outra tarefa. Corrigir aqui corrige
 * as sete de uma vez: o `/estado` deixa de mentir.
 */
export function corridaMorta(ultimo, progresso, contentorVivo, agora) {
  if (ultimo?.estado !== 'a correr' || contentorVivo) return null;
  if (!(agora - Date.parse(ultimo.inicio ?? '') > ARRANCAR_MS)) return null;
  return { ...corridaPerdida(ultimo, progresso), fechada_por: 'sem contentor' };
}

/** A linha do histórico de uma corrida que o vigia parou: a mesma de uma perdida, com o motivo. */
export function corridaParada(ultimo, progresso, v, agora) {
  return { ...corridaPerdida(ultimo, progresso), fim: new Date(agora).toISOString(),
    estado: 'parada pelo vigia', fechada_por: 'vigia', erro: v.motivo, ultimo_sinal: v.ultimo_sinal };
}

/**
 * O plano do piloto ao vivo: os jogos escolhidos, cada um com a hora de início.
 * Recusa-se o que não for isso, em vez de se adivinhar.
 */
export function planoValido(corpo, maximo = 20) {
  const jogos = corpo?.jogos;
  if (!Array.isArray(jogos) || jogos.length === 0 || jogos.length > maximo) {
    throw new Error(`jogos: uma lista de 1 a ${maximo} jogos`);
  }
  return jogos.map((j) => {
    const id = Number(j?.id), inicio = Date.parse(j?.inicio);
    if (!Number.isInteger(id) || id <= 0 || Number.isNaN(inicio)) {
      throw new Error(`jogo inválido: ${JSON.stringify(j)}`);
    }
    return { id, inicio: new Date(inicio).toISOString() };
  });
}

/**
 * **O despertador: lançar o contentor agora, acordar mais tarde, ou dar o plano por acabado.**
 *
 * Um jogo está activo de 30 min antes do início a 3 h depois, enquanto não terminar. Se houver um
 * activo, lança-se o contentor com todos os que ainda não terminaram — o `cli aovivo` só segue os
 * de hoje, dentro da janela. Se não, acorda-se 30 min antes do próximo. Esperar sem contentor
 * não custa um pedido nem um segundo de instância.
 */
export function decidir(jogos, terminados, agora) {
  const fora = new Set(terminados ?? []);
  const vivos = jogos.filter((j) => !fora.has(j.id));
  const activo = vivos.some((j) => {
    const t = Date.parse(j.inicio);
    return t - ANTES_MS <= agora && agora <= t + DEPOIS_MS;
  });
  if (activo) return { lancar: vivos.map((j) => j.id), acordar: agora + PULSO_MS };
  const depois = vivos.map((j) => Date.parse(j.inicio) - ANTES_MS).filter((t) => t > agora);
  return depois.length ? { lancar: null, acordar: Math.min(...depois) } : { lancar: null, acordar: null };
}

/** O fim de uma corrida feita com `exec`, com a medida e, se falhou, o fim do que disse. */
export function fimDoExec(inicio, fim, { exitCode, stdout, stderr }) {
  const erro = exitCode === 0 ? undefined : Object.assign(new Error(`saiu com ${exitCode}`), { exitCode });
  const r = { ...fimDaCorrida(inicio, fim, erro), medida: medidaDoEnsaio(stdout) };
  if (erro) r.saida = String(stderr ?? '').slice(-800);
  return r;
}

/** quantos jogos pode ter o plano que a ronda deixa: um sábado cheio tem ~40, e há folga */
export const PLANO_MAX = 150;

/**
 * **O plano que a ronda deixou**, no modo automático (06/12/2026): os jogos das próximas 36 h,
 * cada um com a hora de início, lidos da última linha da ronda. É o desenho do dono: uma ronda à
 * noite identifica os jogos, e o despertador acorda 30 min antes de cada um.
 *
 * `null` quando a ronda não deixou plano nenhum (falhou, ou é uma versão antiga do contentor) —
 * aí fica o que havia. Uma lista vazia quer dizer "amanhã não há jogos", e vale.
 */
/**
 * **A ronda das 07:00 só corre se a da noite não deixou plano** (19/12/2026). `visto` é a hora em
 * que uma ronda entregou o último plano — mesmo vazio, que é um dia sem jogos e vale. Até 19/12 uma
 * ronda da noite falhada deixava o plano de ontem, e o dia seguinte inteiro ficava sem ao vivo.
 * Custo: nenhum pedido nos dias em que a noite correu bem; nos outros, o de uma ronda da noite
 * (1 a ~80, medido de 15 a 18/12).
 */
export const PLANO_FRESCO_MS = 12 * 60 * MIN;
export function faltaPlano(visto, agora) {
  return !visto || !(agora - Date.parse(visto) < PLANO_FRESCO_MS);
}

export function planoDaRonda(medida) {
  return planoDaCorrida('ronda', medida);
}

/**
 * O plano que uma corrida deixou: o da ronda da noite, ou o do ao vivo quando a agenda da fonte, no
 * início do bloco, mudou alguma coisa hoje (17/12/2026, A3 em `docs/03-backlog.md`) — um jogo que
 * entrou passa a ser seguido, e um que saiu de hoje deixa de relançar o contentor.
 */
export function planoDaCorrida(nome, medida) {
  const plano = medida?.[nome]?.plano;
  if (!Array.isArray(plano)) return null;
  const bons = [];
  for (const j of plano.slice(0, PLANO_MAX)) {
    const id = Number(j?.id), inicio = Date.parse(j?.inicio);
    if (Number.isInteger(id) && id > 0 && !Number.isNaN(inicio)) bons.push({ id, inicio: new Date(inicio).toISOString() });
  }
  return bons;
}

/**
 * Os terminados acumulam-se de corrida para corrida.
 *
 * Até 06/12/2026 cada aviso de progresso substituía a lista, e cada corrida só conhecia os jogos
 * que lhe tinham dado. No piloto, a corrida das 15:00 de sábado deixou `[10100]`, e a das 20:00,
 * lançada com os outros nove, deixou os da manhã e os da noite — sem o 10100. O despertador
 * voltava a contar com jogos já acabados. Não custou pedidos, porque o `cli aovivo` não pede um
 * jogo terminado; mas o `/estado` mentia.
 */
export function juntarTerminados(antes, agora) {
  return [...new Set([...(antes ?? []), ...(agora ?? [])])].sort((a, b) => a - b);
}

/** quantas corridas o `/estado` lembra: um fim de semana inteiro cabe com folga */
export const HISTORICO_MAX = 40;

/**
 * O resumo de uma corrida para o histórico do `/estado`. Até 06/12/2026 só ficava a última, e as
 * corridas da tarde do piloto perderam-se debaixo das da noite: os pedidos e a memória delas não
 * se mediram.
 */
export function resumoDaCorrida(nome, r) {
  const m = r?.medida?.[nome] ?? {};
  // **O erro vai para o histórico** (16/12/2026). Até aqui só o `ultimo` o tinha, e a corrida
  // seguinte apagava-o dez minutos depois: das duas paragens dessa noite não se soube a causa.
  const erro = m.erro ?? r?.erro ?? ultimaLinha(r?.saida);
  return {
    tarefa: nome, inicio: r?.inicio, fim: r?.fim, estado: r?.estado, codigo: r?.codigo,
    pedidos: m.pedidos ?? null, por_tipo: m.por_tipo ?? null, memoria_pico_mib: m.memoria_pico_mib ?? null,
    ...(m.voltas !== undefined && { voltas: m.voltas }),
    ...(m.rondas_depois_dos_jogos !== undefined && { rondas_depois_dos_jogos: m.rondas_depois_dos_jogos }),
    // as leituras que seguem os jogos (17/12/2026, ver `scraper/src/hoquei/leituras.py`)
    ...(m.fichas_depois_dos_jogos !== undefined && { fichas_depois_dos_jogos: m.fichas_depois_dos_jogos }),
    ...(m.sem_boletim?.length && { sem_boletim: m.sem_boletim }),
    ...(m.leitura && { leitura: m.leitura }),
    ...(m.calendarios !== undefined && { calendarios: m.calendarios }),
    ...(m.inicio_do_bloco && { inicio_do_bloco: m.inicio_do_bloco }),
    ...(m.plano && { jogos_no_plano: m.plano.length }),
    ...(m.fim && { motivo: m.fim }),
    ...(m.falhas && { falhas: m.falhas }),
    ...(erro && { erro: String(erro).slice(0, ERRO_MAX) }),
    ...(m.onde && { onde: m.onde }),
    ...(r?.fechada_por && { fechada_por: r.fechada_por }),
    ...(r?.reinicios && { reinicios: r.reinicios, reinicio: r.reinicio }),
  };
}

/** o tamanho de um erro no histórico: a mensagem e o sítio; o rasto inteiro fica no arquivo */
export const ERRO_MAX = 400;

function ultimaLinha(texto) {
  const linhas = String(texto ?? '').trim().split('\n').filter(Boolean);
  return linhas.length ? linhas[linhas.length - 1] : undefined;
}

/**
 * **Uma corrida que acabou sem deixar registo** (16/12/2026). Se o objecto for despejado a meio,
 * ninguém recebe o fim do `exec`, e a corrida não chega ao histórico: a das 21:17 dessa noite
 * desapareceu assim, e só se soube que existiu pelos alertas. Quando a seguinte arranca e o
 * `ultimo` ainda diz "a correr", fica uma linha a dizê-lo, com o último aviso que ela mandou.
 */
export function corridaPerdida(ultimo, progresso) {
  if (ultimo?.estado !== 'a correr') return null;
  const p = progresso && (progresso.em ?? '') > (ultimo.inicio ?? '') ? progresso : null;
  return {
    tarefa: ultimo.tarefa, inicio: ultimo.inicio, fim: p?.em ?? null, estado: 'sem registo do fim',
    codigo: p?.codigo ?? null, pedidos: null, por_tipo: null, memoria_pico_mib: null,
    ...(p?.volta !== undefined && { voltas: p.volta }),
    ...(p?.fim && { motivo: p.fim }),
    ...(ultimo.reinicios && { reinicios: ultimo.reinicios, reinicio: ultimo.reinicio }),
    erro: p?.erro ? String(p.erro).slice(0, ERRO_MAX)
      : 'o objecto não recebeu o fim do exec; ver os erros e o medicoes/erros.jsonl do arquivo',
  };
}

/**
 * **A corrida fecha-se pelo aviso final, se ele chegar primeiro** (18/12/2026).
 *
 * Na noite de 17/12, 4 das 5 corridas do ao vivo — as 2 de produção e 2 das 3 do DEV — ficaram como "sem
 * registo do fim", sem pedidos, sem tipos e sem o início do bloco: a promessa do `exec` nunca
 * resolveu, enquanto o contentor continuava a mandar avisos de 30 em 30 s. A documentação da
 * Cloudflare, lida nesse dia, diz que um Durable Object pode reiniciar por actualização do runtime
 * ou decisão de onde o alojar, que o `waitUntil` e o `monitor()` só o seguram 15 min, e que uma
 * promessa em memória não sobrevive ao reinício; os avisos continuam a chegar porque cada um
 * acorda o objecto de novo. Não se apurou qual das causas foi — por isso o `/estado` passa a
 * contar os reinícios (`reinicios`).
 *
 * O aviso final já trazia o fim; desde 18/12 traz também os pedidos (`contentor.aovivo`). Com ele,
 * a corrida fecha-se como se o `exec` tivesse acabado, e o fim do `exec`, se ainda vier, já a
 * encontra fechada e não a repete. `null` quando não há o que fechar.
 */
export function fimPeloAviso(ultimo, p, em) {
  if (ultimo?.estado !== 'a correr' || p?.fim === undefined || !(em > (ultimo.inicio ?? ''))) return null;
  const codigo = typeof p.codigo === 'number' ? p.codigo : null;
  const erro = codigo === 0 ? undefined : Object.assign(new Error(`saiu com ${codigo}`), { exitCode: codigo });
  return {
    ...fimDaCorrida(ultimo.inicio, em, erro), medida: { [ultimo.tarefa]: p }, fechada_por: 'aviso final',
    ...(ultimo.reinicios && { reinicios: ultimo.reinicios, reinicio: ultimo.reinicio }),
  };
}

/**
 * **Quantas vezes o objecto reiniciou a meio da corrida**, e quando foi a primeira (18/12/2026).
 * Cada instância do objecto tem um `arranque` seu; a corrida guarda o da instância que a lançou, e
 * um aviso que chega a outra instância quer dizer que houve um reinício pelo meio. Devolve o
 * `ultimo` novo, ou `null` se nada mudou.
 */
export function reinicioDoObjecto(ultimo, arranque, em) {
  if (ultimo?.estado !== 'a correr' || !ultimo.objecto || ultimo.objecto === arranque) return null;
  return { ...ultimo, objecto: arranque, reinicios: (ultimo.reinicios ?? 0) + 1, reinicio: ultimo.reinicio ?? em };
}

/**
 * **Uma volta do objecto que outra instância deixou a meio** (22/12/2026). Função pura.
 *
 * Com as voltas dentro do objecto, a Cloudflare descarrega-o entre duas voltas, porque fica ~25 s
 * parado à espera do despertador — e isso é o normal, não um reinício. O `reinicioDoObjecto`, feito
 * para o contentor que avisava um objecto novo, contou cada uma: medido a 21/12, **377 "reinícios" em
 * 382 voltas**, e os 30 lugares da lista `erros` ficaram cheios deles, empurrando para fora tudo o que
 * lá estava antes das 22:33. O que interessa no objecto é outra coisa: a volta que começou noutra
 * instância e não chegou ao fim (a marca `volta_em_curso` ficou). Devolve o texto do erro, ou `null`.
 */
export function voltaInterrompida(emCurso, arranque) {
  if (!emCurso?.no_objecto || !emCurso.objecto || emCurso.objecto === arranque) return null;
  return `a volta do objecto que começou às ${String(emCurso.inicio).slice(11, 19)} não acabou: o objecto reiniciou a meio dela, e esta volta corre na instância nova`;
}

/** quantas falhas de volta o `/estado` guarda: um dia de jogos com problemas cabe lá */
export const ERROS_MAX = 30;

/** Um aviso de volta que falhou, como fica na lista `erros` do `/estado`. */
export function erroDaVolta(p, em) {
  if (p?.fim !== undefined) return null;               // o aviso final repete o último erro
  const porLer = Array.isArray(p?.por_ler) ? p.por_ler : [];
  const porEnviar = Array.isArray(p?.por_enviar) ? p.por_enviar : [];
  if (!p?.erro && (porLer.length || porEnviar.length)) {
    // a volta correu, mas houve fichas que não vieram (19/12/2026), ou ficheiros que o R2 recusou
    // (20/12/2026): uns e outros ficam para a volta seguinte, e aqui fica dito quais
    const partes = [
      // com o motivo de cada uma, quando a volta o deu (a do objecto, desde 20/12/2026): até aí o
      // `/estado` dizia "fichas por ler nesta volta: 10272" e o porquê ficava no stderr do contentor
      porLer.length && `fichas por ler nesta volta: ${porLer.slice(0, 20)
        .map((i) => (p.motivos?.[i] ? `${i} (${p.motivos[i]})` : i)).join(', ')}`,
      porEnviar.length && `ficheiros por enviar ao R2: ${porEnviar.slice(0, 5).join(', ')}${porEnviar.length > 5 ? ` e mais ${porEnviar.length - 5}` : ''}`,
    ].filter(Boolean);
    return { em, volta: p.volta ?? null, erro: partes.join('; '),
      onde: porLer.length ? 'cli aovivo' : 'contentor: envio ao R2', falhas_seguidas: null };
  }
  if (!p?.erro) return null;
  return { em, volta: p.volta ?? null, erro: String(p.erro).slice(0, ERRO_MAX), onde: p.onde ?? null,
    falhas_seguidas: p.falhas_seguidas ?? null };
}

// ─── o ensaio de avarias (20/12/2026) ─────────────────────────────────────────────────────────

/**
 * **O ensaio de avarias corre numa segunda instância do objecto do DEV, com este nome.** Tem o seu
 * despertador, o seu vigia e o seu contentor, e por isso corre ao lado dos jogos que o DEV esteja
 * a seguir, sem lhes tocar. O que muda está no contentor (`scraper/src/hoquei/avarias.py`): a APL
 * é simulada, e o balde tem outro prefixo. Em produção, o caminho não existe.
 */
export const ENSAIO_AVARIAS = 'ensaio-avarias';
/** quantos jogos pode ter um ensaio: o sábado tem 30, e um domingo cheio ~31 */
export const ENSAIO_JOGOS_MAX = 40;
/** quantas linhas o registo do ensaio guarda: uma hora de voltas e pulsos cabe com folga */
export const REGISTO_MAX = 2000;
const TIPOS_DE_AVARIA = new Set(['ficha_erro', 'ficha_lenta', 'apl_em_baixo', 'r2_falha', 'morrer', 'encravar',
  'destruir', 'reiniciar', 'perder_alarme',
  // as do ensaio com as voltas dentro do objecto (22/12/2026, `src/ensaio.js`): sem processo para matar
  // nem ciclo para encravar, o que morre é o objecto a meio da volta, e o que encrava é uma leitura do R2
  'volta_morre', 'r2_encrava']);

/** O ambiente da tarefa; no ensaio, com o endereço da instância dele e a configuração. */
export function ambienteDaTarefa(tarefa, env, ensaio) {
  const base = tarefa.ambiente(env);
  if (!ensaio) return base;
  const a = ambiente(env);
  if (a.nome === 'producao') throw new Error('o ensaio de avarias não corre em produção');
  return { ...base, WORKER: `${a.ENDERECO}/${ENSAIO_AVARIAS}`, ENSAIO_AVARIAS: JSON.stringify(ensaio) };
}

/** A configuração de um ensaio, ou um erro a dizer o que está mal. */
export function ensaioValido(corpo) {
  const t0 = Date.parse(corpo?.t0);
  if (Number.isNaN(t0)) throw new Error('t0: a hora de início do ensaio');
  // até 40 (22/12/2026): o perfil "sábado" tem 30 jogos, e o limite de 20 é o do plano feito à mão
  // pelo `/aovivo`, do piloto. Os planos da ronda da noite têm o deles, `PLANO_MAX`. O primeiro
  // ensaio sábado não arrancou por isto, às 18:51
  const jogos = planoValido({ jogos: corpo?.jogos }, ENSAIO_JOGOS_MAX).map((j, i) => {
    const d = Number(corpo.jogos[i].duracao_min ?? 30);
    if (!(d >= 4 && d <= 120)) throw new Error(`duracao_min do ${j.id}: de 4 a 120`);
    return { ...j, duracao_min: d };
  });
  const avarias = (corpo?.avarias ?? []).map((a) => {
    if (!TIPOS_DE_AVARIA.has(a?.tipo) || typeof a?.nome !== 'string' || !Number.isFinite(a?.de_min)
        || !Number.isFinite(a?.limite_s)) {
      throw new Error(`avaria inválida (tipo, nome, de_min e limite_s): ${JSON.stringify(a)}`);
    }
    return { ...a, ate_min: a.ate_min ?? a.de_min + 1 };
  });
  // **as voltas dentro do objecto** (22/12/2026): o caminho que produção vai usar. Sem isto o ensaio corre
  // as voltas no contentor, como o de 20/12. O `intervalo` é o espaçamento entre fichas: o de produção
  // é 1 s, e é ele que diz se 15 jogos à mesma hora cabem numa volta de 30 s
  const noObjecto = corpo?.no_objecto === true;
  const intervalo = corpo?.intervalo ?? null;
  if (intervalo !== null && !(Number.isFinite(intervalo) && intervalo >= 0.5 && intervalo <= 3)) {
    throw new Error('intervalo: de 0,5 a 3 s');
  }
  return { t0: new Date(t0).toISOString(), jogos, avarias,
    ...(noObjecto && { no_objecto: true }), ...(intervalo !== null && { intervalo }) };
}

/** Uma linha do registo do ensaio: o que cada volta leu e o que cada pulso disse. */
export function linhaDoRegisto(em, p) {
  if (p && 'parado_s' in p && !('volta' in p)) return { em, parado_s: p.parado_s };
  return { em, volta: p?.volta ?? null, lidos: p?.lidos ?? [], por_ler: p?.por_ler ?? [],
    por_enviar: p?.por_enviar ?? [], ...(p?.erro && { erro: String(p.erro).slice(0, 200) }),
    ...(p?.fim !== undefined && { fim: p.fim }), ...(p?.terminados && { terminados: p.terminados }) };
}

/**
 * **As avarias que o script pede ao objecto** (`/avaria`), e que por isso só acontecem se o pedido lá
 * chegar. A 24/12/2026 o portátil que corria o ensaio de 10/01 ficou sem rede das 17:15 às 21:43, e as
 * três não aconteceram: o veredicto dizia "sem rasto", que parecia defeito do ciclo. Agora diz "não
 * disparada".
 */
export const AVARIAS_DA_PLATAFORMA = new Set(['destruir', 'reiniciar', 'perder_alarme']);

/** o buraco que uma volta normal deixa: 30 s de compasso, mais a volta, mais folga */
export const BURACO_NORMAL_S = 75;

/**
 * **O veredicto do ensaio**, a partir do registo. Função pura: decide-se aqui, testa-se em Node.
 *
 * Para cada jogo, o buraco é o tempo entre duas voltas que o leram e o enviaram — do apito inicial
 * à primeira, e da última ao "terminado". Um buraco passa se for de até `BURACO_NORMAL_S`, ou até
 * ao `limite_s` de uma avaria cuja janela ele toque e que diga respeito ao jogo. E cada avaria tem
 * de ter deixado rasto no `/estado`, com o sítio e a hora: uma avaria que só se vê no buraco é uma
 * avaria que ninguém consegue explicar depois.
 */
export function veredictoDoEnsaio({ config, registo, historico, erros, plataforma }) {
  const t0 = Date.parse(config.t0);
  const janela = (a) => [t0 + a.de_min * MIN, t0 + (a.ate_min ?? a.de_min + 1) * MIN];
  const voltas = (registo ?? []).filter((r) => r.volta !== undefined && r.volta !== null && r.fim === undefined);
  const jogos = config.jogos.map((j) => {
    const inicio = Date.parse(j.inicio), fim = inicio + j.duracao_min * MIN;
    const chave = `match/${j.id}.json`;
    const lido = voltas.filter((r) => r.lidos?.includes(j.id) && !r.por_enviar?.some((k) => k.endsWith(chave)))
      .map((r) => Date.parse(r.em)).sort((a, b) => a - b);
    const depois = lido.filter((t) => t > inicio);
    const terminado = depois.find((t) => t >= fim);
    const pontos = [inicio, ...depois.filter((t) => t < fim), ...(terminado ? [terminado] : [])];
    let pior = { s: 0, de: null, ate: null, permitido_s: BURACO_NORMAL_S, culpa: null };
    let ok = !!terminado;
    for (let i = 1; i < pontos.length; i++) {
      const [a, b] = [pontos[i - 1], pontos[i]];
      const s = Math.round((b - a) / 1000);
      let permitido = BURACO_NORMAL_S, culpa = null;
      for (const av of config.avarias) {
        const [de, ate] = janela(av);
        // `todos`: a avaria é de um jogo, mas leva os outros com ela — uma ficha lenta é a APL a
        // não responder, e a volta salta o resto (`fonte.a_fonte_esta_mal`)
        if (av.jogo !== undefined && !av.todos && Number(av.jogo) !== j.id) continue;
        if (a < ate && b > de && av.limite_s > permitido) { permitido = av.limite_s; culpa = av.nome; }
      }
      if (s > permitido) ok = false;
      if (s - permitido > pior.s - pior.permitido_s) {
        pior = { s, de: new Date(a).toISOString(), ate: new Date(b).toISOString(), permitido_s: permitido, culpa };
      }
    }
    return { id: j.id, ok, terminado: !!terminado, voltas_que_o_leram: depois.length, pior_buraco: pior };
  });
  const rasto = (de, ate, f) => [...(erros ?? []).map((e) => ({ ...e, _t: Date.parse(e.em) })),
    ...(historico ?? []).map((h) => ({ ...h, _t: Date.parse(h.fim ?? h.inicio) }))]
    .filter((x) => x._t >= de && x._t <= ate && f(x));
  const ESPERADO = {
    ficha_erro: (x) => /fichas por ler/.test(x.erro ?? ''),
    ficha_lenta: (x) => /fichas por ler/.test(x.erro ?? ''),
    apl_em_baixo: (x) => /fichas por ler/.test(x.erro ?? ''),
    r2_falha: (x) => /ficheiros por enviar ao R2/.test(x.erro ?? ''),
    // nas voltas (20/12/2026) o rasto é o erro da volta que a avaria apanhou
    morrer: (x) => (x.tarefa === 'aovivo' && x.estado !== 'acabou') || /saiu com 137/.test(x.erro ?? ''),
    // nas voltas do objecto não há contentor durante os jogos: o que se destrói é o de um fecho
    destruir: (x) => (x.tarefa === 'aovivo' && x.estado !== 'acabou') || /saiu com 137|não correu|contentor novo|o fecho saiu com/.test(x.erro ?? ''),
    // só nas voltas do contentor: nas do objecto, o contador de reinícios é o das voltas interrompidas,
    // e o da F5 passava pela F7 (ver `AVARIAS_DA_PLATAFORMA`)
    reiniciar: (x) => !config.no_objecto && ((x.reinicios ?? 0) > 0 || /reiniciou/.test(x.erro ?? '')),
    perder_alarme: (x) => /despertador/.test(x.erro ?? ''),
    encravar: (x) => (x.fechada_por === 'vigia' && /parado/.test(x.erro ?? '')) || /passou dos/.test(x.erro ?? ''),
    volta_morre: (x) => (x.reinicios ?? 0) > 0 || /reiniciou a meio|não acabou/.test(x.erro ?? ''),
    r2_encrava: (x) => /passou dos/.test(x.erro ?? ''),
  };
  const avarias = config.avarias.map((av) => {
    const [de, ate] = janela(av);
    // **disparada**: as da plataforma só acontecem se o pedido do script chegar ao objecto, e ele
    // regista-as ao recebê-las. As outras dispara-as o próprio objecto, na janela delas
    const recebida = AVARIAS_DA_PLATAFORMA.has(av.tipo)
      ? (plataforma ?? []).find((p) => p.tipo === av.tipo && Date.parse(p.em) >= de - 30 * 1000 && Date.parse(p.em) <= ate + MIN)
      : null;
    const disparada = !AVARIAS_DA_PLATAFORMA.has(av.tipo) || !!recebida;
    if (av.tipo === 'reiniciar' && config.no_objecto) {
      // **nas voltas do objecto, um reinício entre voltas não deixa rasto, e não é defeito** (28/12/2026):
      // a Cloudflare descarrega o objecto entre quase todas as voltas (377 em 382, medido a 21/12), e uma
      // instância nova é o normal. A prova é a volta seguinte a horas, que os buracos dos jogos já medem;
      // o rasto é o registo do pedido. Até 28/12 contava aqui o reinício da F5, e a F7 do ensaio de 24/12
      // "deixou rasto" sem o script a ter conseguido disparar
      return { nome: av.nome, tipo: av.tipo, disparada, rasto: disparada,
        exemplo: recebida ? `reinício pedido às ${String(recebida.em).slice(11, 19)}; a volta seguinte é medida nos buracos` : null };
    }
    // o rasto de um reinício só se escreve quando a corrida acaba: procura-se até ao fim do ensaio
    const ateRasto = av.tipo === 'reiniciar' ? Infinity : ate + 10 * MIN;
    const achado = rasto(de - 30 * 1000, ateRasto, ESPERADO[av.tipo] ?? (() => false));
    return { nome: av.nome, tipo: av.tipo, disparada, rasto: disparada && achado.length > 0,
      exemplo: achado[0] ? (achado[0].erro ?? achado[0].estado ?? null) : null };
  });
  const parados = (registo ?? []).filter((r) => typeof r.parado_s === 'number' && !config.avarias.some((av) => {
    const [de] = janela(av);
    return av.tipo === 'encravar' && Date.parse(r.em) >= de && Date.parse(r.em) <= de + (av.limite_s ?? 0) * 1000;
  })).map((r) => r.parado_s);
  const apl = (erros ?? []).filter((e) => /não pede nada à APL/.test(e.erro ?? ''));
  return {
    passou: jogos.every((j) => j.ok) && avarias.every((a) => a.disparada && a.rasto) && apl.length === 0,
    jogos, avarias,
    // o maior "parado" de um pulso fora do encravamento: diz quanto se pode apertar o `PARADO_S`
    parado_max_s: parados.length ? Math.max(...parados) : null,
    pedidos_a_apl: apl.length,
  };
}

// ─── o ao vivo em voltas curtas (20/12/2026) ──────────────────────────────────────────────────

/** o compasso: uma volta de 30 em 30 s, como o `aovivo.sh` e o ciclo longo */
export const VOLTA_MS = 30 * 1000;
/** o tecto de uma volta normal: 15 jogos a 2 s, o envio e as fichas depois dos jogos cabem com folga */
export const VOLTA_TECTO_S = 150;
/** o da primeira volta de um bloco, que pode trazer a agenda da fonte e a ronda de uma prova */
export const VOLTA_BLOCO_TECTO_S = 600;
/**
 * **O tecto da volta dentro do objecto** (22/12/2026). Até aqui não tinha nenhum: o `fetch` de cada
 * ficha desiste aos 10 s, mas uma leitura do R2 que não responda prendia a volta, e com ela todas as
 * seguintes — a instância espera pela sua própria volta antes de lançar outra. Visto a preparar o
 * ensaio de avarias das voltas no objecto, antes de acontecer. 15 jogos à mesma hora a 1 s (produção)
 * são ~20 s de volta; a 2 s (DEV), ~35 s. Dois minutos dão folga e cabem no buraco de 240 s que o
 * ensaio admite a um encravamento.
 */
export const VOLTA_OBJECTO_TECTO_S = 120;
/** sem jogos a decorrer, mas com fichas por pedir à espera do boletim: estas são de 10 em 10 min */
export const FICHAS_MS = 5 * MIN;
/** o código com que uma volta sai quando outra ainda tem a árvore (`voltas.OCUPADO`) */
export const VOLTA_OCUPADA = 75;
/** quanto se espera para repetir uma volta que encontrou outra a correr (`depoisDeOcupada`) */
export const OCUPADA_REPETE_MS = 5 * 1000;

/**
 * **Uma volta que encontrou outra a correr repete daqui a 5 s, e não daqui a 30** (20/12/2026).
 * Função pura: devolve o novo alarme, ou `null` se o que lá está já é mais cedo.
 *
 * Só acontece depois de o objecto reiniciar a meio de uma volta: o `exec` morre com a instância
 * velha, mas o processo continua no contentor, com o trinco. A instância nova acorda, encontra o
 * trinco e, até aqui, esperava o compasso inteiro. Medido no ensaio de avarias das 10:42 (F7, o
 * reinício pedido às 11:14:09): **110 s** sem o jogo ser lido, com 105 permitidos — uma volta
 * perdida com a instância, a volta que deu com o trinco, e mais 30 s. Repetir aos 5 s não custa
 * pedidos à APL: o trinco é a primeira coisa que a volta vê.
 */
export function depoisDeOcupada(alarme, agora) {
  const repete = agora + OCUPADA_REPETE_MS;
  return alarme !== null && alarme !== undefined && alarme <= repete ? null : repete;
}

/**
 * **O que o despertador faz a seguir**, no modo de voltas. Função pura.
 *
 * `jogos`: os ids a ler nesta volta, ou `null` se não há volta a fazer. `proxima`: quando acorda
 * outra vez, ou `null` quando o plano acabou.
 */
export function proximaVolta(plano, progresso, agora) {
  const d = decidir(plano.jogos, progresso?.terminados, agora);
  if (d.lancar) return { jogos: d.lancar, proxima: agora + VOLTA_MS };
  // os jogos acabaram mas falta o boletim de algum: uma volta de 5 em 5 min, que só pede a ficha
  // desse (as voltas não pedem nada por jogos terminados)
  if (progresso?.fichas_por_fazer) return { jogos: plano.jogos.map((j) => j.id), proxima: agora + FICHAS_MS };
  return { jogos: null, proxima: d.acordar };
}

/** Uma volta é a primeira de um bloco se a corrente de voltas não está aberta (ver `blocoDeVoltas`). */
export function primeiraDoBloco(ultimo) {
  return !(ultimo?.modo === 'voltas' && ultimo.estado === 'a correr');
}

/**
 * **O que uma volta deixou**, a partir do fim do `exec`: o progresso para o `/estado`, e o erro, se
 * houve, com o sítio e uma frase que se perceba sem abrir o código. Função pura.
 */
export function resultadoDaVolta({ exitCode, stdout, stderr, erro }, tecto_s) {
  const m = medidaDoEnsaio(stdout)?.volta ?? null;
  const fimDoStderr = ultimaLinha(stderr);
  if (exitCode === VOLTA_OCUPADA) return { ocupada: true, medida: m, progresso: null, erro: null };
  let falha = null;
  if (exitCode === null || exitCode === undefined) {
    falha = { erro: `o exec da volta não correu: ${erro ?? 'sem resposta do contentor'}`, onde: 'Worker: exec da volta' };
  } else if (exitCode === 124) {
    falha = { erro: `a volta passou dos ${tecto_s} s e foi parada`, onde: 'contentor: volta' };
  } else if (exitCode === 137) {
    falha = { erro: 'a volta saiu com 137: morta (kill -9, memória, ou o contentor destruído)', onde: 'contentor: volta' };
  } else if (exitCode !== 0) {
    falha = { erro: m?.erro ?? `a volta saiu com ${exitCode}${fimDoStderr ? `: ${fimDoStderr}` : ''}`,
      onde: m?.onde ?? 'contentor: volta' };
  }
  const progresso = m && m.volta !== undefined ? {
    volta: m.volta, codigo: m.codigo, a_decorrer: m.a_decorrer, por_vir: m.por_vir, proximo: m.proximo,
    lidos: m.lidos ?? [], por_ler: m.por_ler ?? [], por_enviar: m.por_enviar ?? [], mudaram: m.mudaram,
    terminados: m.terminados ?? [], fichas_por_fazer: !!m.fichas_por_fazer, segundos: m.segundos,
    ...(m.motivos && { motivos: m.motivos }), ...(m.provas_a_fechar?.length && { provas_a_fechar: m.provas_a_fechar }),
    ...(m.a_frio && { a_frio: m.a_frio }),
    ...(m.inicio_do_bloco && { inicio_do_bloco: m.inicio_do_bloco }),
    ...(m.fichas_depois_dos_jogos && { fichas_depois_dos_jogos: m.fichas_depois_dos_jogos }),
  } : null;
  return { ocupada: false, medida: m, progresso, plano: Array.isArray(m?.plano) ? m.plano : undefined,
    erro: falha && { ...falha, erro: String(falha.erro).slice(0, ERRO_MAX) } };
}

/**
 * **A corrente de voltas de um bloco, como uma corrida no `/estado`** (20/12/2026). Enquanto há
 * jogos, o `ultimo` diz "a correr" — a vigia de fora e quem lê o `/estado` vêem o mesmo de sempre —,
 * e no fim do bloco fica uma linha no histórico com as contas dele.
 */
export function blocoDeVoltas(ultimo, r, agora, arranque) {
  const iso = new Date(agora).toISOString();
  const b = primeiraDoBloco(ultimo)
    ? { estado: 'a correr', tarefa: 'aovivo', modo: 'voltas', inicio: iso, objecto: arranque,
      voltas: 0, falhadas: 0, ocupadas: 0, a_frio: 0, pedidos: 0, por_tipo: {}, maior_volta_s: 0 }
    : { ...ultimo };
  if (r.ocupada) return { ...b, ocupadas: b.ocupadas + 1, ultima_volta: iso };
  const m = r.medida ?? {};
  const por_tipo = { ...b.por_tipo };
  for (const [k, v] of Object.entries(m.por_tipo ?? {})) por_tipo[k] = (por_tipo[k] ?? 0) + v;
  return { ...b, voltas: b.voltas + 1, falhadas: b.falhadas + (r.erro ? 1 : 0), a_frio: b.a_frio + (m.a_frio ? 1 : 0),
    pedidos: b.pedidos + (m.pedidos ?? 0), por_tipo, maior_volta_s: Math.max(b.maior_volta_s, m.segundos ?? 0),
    ultima_volta: iso };
}

/** A linha do histórico quando o bloco acaba. */
export function fimDoBloco(b, agora) {
  const fim = new Date(agora).toISOString();
  return { tarefa: 'aovivo', modo: 'voltas', inicio: b.inicio, fim, estado: 'acabou', codigo: 0,
    voltas: b.voltas, falhadas: b.falhadas, ocupadas: b.ocupadas, a_frio: b.a_frio, pedidos: b.pedidos,
    por_tipo: b.por_tipo, maior_volta_s: b.maior_volta_s,
    ...(b.reinicios && { reinicios: b.reinicios, reinicio: b.reinicio }),
    segundos: Math.round((agora - Date.parse(b.inicio)) / 100) / 10 };
}

/**
 * **O despertador perdido** (20/12/2026). Nas voltas é ele que faz tudo: sem ele, nada volta a
 * marcar a volta seguinte até à ronda das 07:00 ou das 23:30. Visto a ler o código para o ensaio de
 * avarias, antes de acontecer. O `cron` de minuto a minuto do DEV pergunta isto; o custo é uma
 * invocação do Worker por minuto, e nenhum pedido à APL.
 *
 * Devolve o motivo para o acordar, ou `null` se está bem. Uma volta longa em curso (a primeira de
 * um bloco pode levar até 10 min) deixa o despertador passar da hora sem estar perdido.
 */
export const DESPERTADOR_ATRASO_MS = 90 * 1000;
export function despertadorPerdido(plano, alarme, emCurso, agora) {
  if (!plano || plano.acabou) return null;
  if (emCurso && agora - Date.parse(emCurso.inicio) < (VOLTA_BLOCO_TECTO_S + 60) * 1000) return null;
  if (!alarme) return 'o despertador estava perdido com um plano em curso: marcado outra vez';
  if (agora - alarme > DESPERTADOR_ATRASO_MS) return `o despertador estava ${Math.round((agora - alarme) / 1000)} s atrasado: acordado agora`;
  return null;
}

// ─── a volta dentro do objecto (passo 2b.2 da Decisão 9, 20/12/2026) ───

/** Onde estão, no balde, os ficheiros que a volta lê e escreve (`contentor.PREFIXO`). */
export const PREFIXO_DADOS = 'v1/aplisboa/2026-27';

/**
 * **A volta feita no objecto, com a mesma medida que a do contentor.** O resto do Worker — o bloco
 * de voltas, o `/estado`, os erros, o despertador — lê a medida que o `hoquei.contentor volta`
 * escreve, e por isso a volta em JavaScript escreve-a igual: com `pedidos` e `por_tipo` para as
 * contas do bloco, `por_ler` com o `motivos` de cada ficha, e as provas que fecharam nesta volta
 * (`provas_a_fechar`), que são do contentor (passo 2b.3). Função pura.
 */
export function medidaDoObjecto({ volta, r, terminados = [], porEnviar = [], segundos, erro = null, porFazer = false }) {
  const lista = (v) => String(v ?? '').split(',').filter((x) => /^\d+$/.test(x)).map(Number);
  // `fichas_por_fazer`: o fecho de algum jogo ainda não acabou (2b.3) — o bloco não fecha, e o
  // despertador continua de 5 em 5 min (`proximaVolta`)
  const base = { volta, terminados, por_enviar: porEnviar, fichas_por_fazer: !!porFazer,
    segundos: Math.round(segundos * 10) / 10, pedidos: r?.pedidos ?? 0, por_tipo: r?.porTipo ?? {} };
  if (erro) return { ...base, codigo: 1, erro: String(erro.erro).slice(0, ERRO_MAX), onde: erro.onde };
  const l = r.linhas;
  return { ...base, codigo: 0, a_decorrer: Number(l.a_decorrer), por_vir: Number(l.por_vir), proximo: l.proximo,
    lidos: lista(l.lidos), por_ler: lista(l.por_ler), mudaram: Object.keys(r.escritos).length,
    ...(Object.keys(r.motivos ?? {}).length && { motivos: r.motivos }),
    ...(r.provasTocadas?.length && { provas_a_fechar: r.provasTocadas }) };
}

/** O resultado de uma volta do objecto, pelo mesmo caminho que o da do contentor. */
export function resultadoDoObjecto(medida) {
  return resultadoDaVolta({ exitCode: medida.codigo, stdout: JSON.stringify({ volta: medida }), stderr: '' }, VOLTA_TECTO_S);
}

/**
 * **Os ficheiros que o objecto escreveu e o arquivo ainda não tem.** O contentor parte do arquivo
 * (`estado/v1.tar.gz`) e reenvia para o balde o que lá estiver diferente: uma ronda depois de um dia
 * de voltas no objecto punha por cima as fichas velhas, e os resultados andavam para trás. Por isso o
 * objecto guarda a lista, a ronda vai buscar esses ficheiros ao balde antes de trabalhar
 * (`contentor.trazer_do_objecto`), e a lista só esvazia do que essa ronda levou. Função pura.
 */
export function juntarAoObjecto(lista, chaves) {
  return [...new Set([...(lista ?? []), ...chaves])].sort();
}
export function tirarDoObjecto(lista, levadas) {
  const fora = new Set(levadas);
  return (lista ?? []).filter((k) => !fora.has(k));
}

/**
 * **Os pedidos da volta, para a consola, de 10 em 10 min.** Uma linha por volta eram ~2 900 envios
 * por dia ao observador, que contam para os 100 000 pedidos diários da conta Workers — os mesmos que
 * se esgotaram a 13/10/2026 (`registo.ENVIO_HP_S`). Acumula-se, e manda-se quando passaram 10 min ou
 * quando o bloco acaba. A forma é a do `registo.carga`. Função pura.
 */
export const REGISTO_OBJECTO_MS = 10 * MIN;
export function registoDoObjecto(acumulado, porTipo, falhados, agora, origem, forcar = false) {
  const a = acumulado ?? { desde: agora, por_tipo: {}, falhados: 0 };
  const por_tipo = { ...a.por_tipo };
  for (const [k, n] of Object.entries(porTipo ?? {})) if (n) por_tipo[k] = (por_tipo[k] ?? 0) + n;
  const junto = { desde: a.desde, por_tipo, falhados: a.falhados + (falhados ?? 0) };
  const ha = Object.values(por_tipo).some((n) => n > 0);
  if (!ha || !(forcar || agora - a.desde >= REGISTO_OBJECTO_MS)) {
    return { acumulado: ha ? junto : { desde: agora, por_tipo: {}, falhados: 0 }, carga: null };
  }
  return { acumulado: { desde: agora, por_tipo: {}, falhados: 0 },
    carga: { origem, quando: `${new Date(agora).toISOString().slice(0, 19)}+00:00`, por_tipo,
      falhados: junto.falhados, corrida: null } };
}

/**
 * **Se o despertador se marca outra vez no fim de uma tarefa do contentor.** Função pura.
 *
 * Até 20/12/2026 só se marcava no fim do ao vivo, ou com a ronda da noite à espera. Nessa noite, às
 * 21:31, o bloco de voltas do DEV acabou, correu o ensaio que a publicação das 20:55 tinha deixado
 * para depois, e no fim dele o objecto ficou **sem despertador e com um plano aberto**. Quem o acordou
 * foi o `cron` de minuto a minuto (`despertadorPerdido`), um minuto depois — e esse `cron` só existe
 * no DEV. Em produção, o objecto ficava a dormir até às 07:00 ou às 23:30.
 *
 * A regra passa a ser: acorda-se sempre que há alguma coisa por fazer — um plano por acabar ou a ronda
 * da noite à espera — seja qual for a tarefa que acabou. Sem nada por fazer, não se acorda por acordar.
 */
export function despertarDepoisDe(nome, { plano, noitePendente } = {}) {
  return nome === 'aovivo' || !!noitePendente || !!(plano && !plano.acabou);
}

// ─── o fecho dos jogos, chamado pelo objecto (passo 2b.3 da Decisão 9, 20/12/2026) ───

/** quanto pode durar um fecho no contentor; passado isto, o objecto dá-o por perdido */
export const FECHO_TECTO_S = 10 * 60;
/** `leituras.FICHA_CADA_S` e `leituras.FICHA_TENTATIVAS`: a ficha à espera do boletim */
export const FICHA_CADA_MS = 10 * MIN;
export const FICHA_TENTATIVAS = 4;

const juntos = (a, b) => [...new Set([...(a ?? []), ...(b ?? [])])].sort((x, y) => x - y);

/**
 * **Quando o objecto arranca o contentor para fechar, e com o quê.** Função pura, chamada depois de
 * cada volta do objecto. É a tradução das contas que o `voltas.volta` fazia no contentor:
 *
 * - um jogo que se viu a decorrer e agora está terminado **acabou agora**: a prova dele fecha
 *   (`cli fechar`), e começa a contar o tempo para a ficha à espera do boletim. Um jogo que já vinha
 *   terminado do início do bloco não se fecha outra vez — outra corrida tratou dele (`ja`);
 * - de 10 em 10 min depois do fim, quatro vezes no máximo, a ficha desse jogo, até trazer o boletim
 *   (`leituras.fichas_devidas`) — só no modo automático, como no contentor;
 * - **um fecho de cada vez**: com um a correr, o que aparecer fica pendente para o seguinte. Um que
 *   passe do tecto dá-se por perdido, e diz-se.
 *
 * `estado` vive no armazenamento do objecto e recomeça em cada bloco.
 */
export function planoDoFecho(estado, { jogos, terminados, compDe, agora, automatico }) {
  const e = { vistos: [], ja: [], fins: {}, tentativas: {}, concluidos: [], provas: [], acabados: [], em_curso: null,
    ...(estado ?? {}) };
  const fins = { ...e.fins };
  const tentativas = { ...e.tentativas };
  const acabaram = new Set(terminados);
  const vistos = new Set(e.vistos);
  const ja = new Set(e.ja);
  let provas = [...e.provas];
  let acabados = [...e.acabados];
  for (const i of terminados) {
    if (fins[i] !== undefined || ja.has(i)) continue;
    if (!vistos.has(i)) { ja.add(i); continue; }
    fins[i] = agora;
    acabados = juntos(acabados, [i]);
    const c = compDe(i);
    if (c !== undefined && c !== null) provas = juntos(provas, [c]);
  }
  for (const i of jogos) if (!acabaram.has(i)) vistos.add(i);
  let perdido = null;
  let emCurso = e.em_curso;
  if (emCurso && agora - emCurso.inicio > (FECHO_TECTO_S + 60) * 1000) {
    perdido = `o fecho de ${new Date(emCurso.inicio).toISOString()} (provas ${emCurso.provas.join(', ') || '—'}, fichas ${emCurso.fichas.join(', ') || '—'}) não acabou em ${FECHO_TECTO_S / 60} min: dado por perdido, e os jogos dele voltam a fechar-se`;
    provas = juntos(provas, emCurso.provas);
    emCurso = null;
  }
  const concluidos = new Set(e.concluidos);
  const devidas = automatico ? Object.keys(fins).map(Number).filter((i) => !concluidos.has(i)
    && (tentativas[i] ?? 0) < FICHA_TENTATIVAS && agora >= fins[i] + FICHA_CADA_MS * ((tentativas[i] ?? 0) + 1)) : [];
  let lancar = null;
  if (!emCurso && (provas.length || devidas.length)) {
    lancar = { provas, fichas: devidas.sort((a, b) => a - b), acabados };
    for (const i of devidas) tentativas[i] = (tentativas[i] ?? 0) + 1;
    emCurso = { inicio: agora, provas, fichas: lancar.fichas };
    provas = [];
    acabados = [];
  }
  const novo = { vistos: [...vistos].sort((a, b) => a - b), ja: [...ja].sort((a, b) => a - b), fins, tentativas,
    concluidos: [...concluidos].sort((a, b) => a - b), provas, acabados, em_curso: emCurso };
  return { estado: novo, lancar, perdido, porFazer: fechoPorFazer(novo, automatico) };
}

/** Se ainda falta fechar alguma coisa — o bloco não acaba enquanto faltar. Função pura. */
export function fechoPorFazer(e, automatico) {
  if (!e) return false;
  if (e.em_curso || e.provas?.length) return true;
  const concluidos = new Set(e.concluidos ?? []);
  return !!automatico && Object.keys(e.fins ?? {}).map(Number)
    .some((i) => !concluidos.has(i) && (e.tentativas?.[i] ?? 0) < FICHA_TENTATIVAS);
}

/**
 * **Quantas vezes se repete o fecho de uma prova que falhou** (22/12/2026). Até aqui um fecho que
 * falhasse — o contentor destruído pela plataforma, o `exec` que não correu, o R2 a recusar — esquecia
 * as provas dele: o `planoDoFecho` tira-as da lista ao lançar, e ninguém as devolvia. A tabela e os
 * marcadores ficavam para a ronda da noite, horas depois. Visto a ler o código para o ensaio de
 * avarias das voltas no objecto, antes de acontecer.
 */
export const FECHO_REPETICOES = 2;

/**
 * O estado depois de um fecho acabar, bem ou mal. Função pura. Num fecho que falhou, as provas dele
 * voltam à lista para o seguinte, até `FECHO_REPETICOES` vezes cada; as que passam disso vêm em
 * `desistidas` (só então), para o objecto o dizer nos erros e não o guardar, e ficam para a ronda da
 * noite.
 */
export function depoisDoFecho(e, medida) {
  const base = { ...e, em_curso: null, concluidos: juntos(e?.concluidos, medida?.concluidos) };
  const provas = e?.em_curso?.provas ?? [];
  if ((medida && (medida.codigo ?? 0) === 0) || !provas.length) return base;
  const repeticoes = { ...(e?.repeticoes ?? {}) };
  const devolver = [], desistidas = [];
  for (const p of provas) {
    if ((repeticoes[p] ?? 0) < FECHO_REPETICOES) { repeticoes[p] = (repeticoes[p] ?? 0) + 1; devolver.push(p); }
    else desistidas.push(p);
  }
  return { ...base, provas: juntos(e?.provas, devolver), repeticoes, ...(desistidas.length && { desistidas }) };
}
