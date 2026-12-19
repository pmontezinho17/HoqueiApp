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
  },
  producao: {
    R2_BALDE: 'ok4sticks-dados', ORIGEM_RONDA: 'producao', intervalo: 1, todos: true,
    ENDERECO: 'https://ok4sticks-raspador.torneiopa.workers.dev',
  },
};

/** O ambiente deste Worker; sem um `OBJECTO` conhecido, nada arranca. */
export function ambiente(env) {
  const a = AMBIENTES[env?.OBJECTO];
  if (!a) throw new Error(`OBJECTO desconhecido: ${env?.OBJECTO}`);
  return { ...a, nome: env.OBJECTO };
}

/** O que a ronda e o ao vivo levam: a chave do balde deste ambiente e a da consola. */
const DA_FONTE = (env) => {
  const a = ambiente(env);
  return {
    ...BASE,
    R2_CONTA: env.R2_CONTA, R2_CHAVE_ID: env.R2_CHAVE_ID, R2_CHAVE_SEGREDO: env.R2_CHAVE_SEGREDO,
    R2_BALDE: a.R2_BALDE,
    OBSERVADOR: 'https://hoquei-observador.torneiopa.workers.dev',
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
export function planoValido(corpo) {
  const jogos = corpo?.jogos;
  if (!Array.isArray(jogos) || jogos.length === 0 || jogos.length > 20) {
    throw new Error('jogos: uma lista de 1 a 20 jogos');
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

/** quantas falhas de volta o `/estado` guarda: um dia de jogos com problemas cabe lá */
export const ERROS_MAX = 30;

/** Um aviso de volta que falhou, como fica na lista `erros` do `/estado`. */
export function erroDaVolta(p, em) {
  if (p?.fim !== undefined) return null;               // o aviso final repete o último erro
  if (!p?.erro && Array.isArray(p?.por_ler) && p.por_ler.length) {
    // a volta correu, mas houve fichas que não vieram (19/12/2026): ficam para a volta seguinte
    return { em, volta: p.volta ?? null, erro: `fichas por ler nesta volta: ${p.por_ler.slice(0, 20).join(', ')}`,
      onde: 'cli aovivo', falhas_seguidas: null };
  }
  if (!p?.erro) return null;
  return { em, volta: p.volta ?? null, erro: String(p.erro).slice(0, ERRO_MAX), onde: p.onde ?? null,
    falhas_seguidas: p.falhas_seguidas ?? null };
}
