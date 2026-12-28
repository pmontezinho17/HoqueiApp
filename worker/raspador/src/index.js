import { DurableObject } from 'cloudflare:workers';
// a volta e a ida à APL de dentro do objecto (passo 2b.2 da Decisão 9): o mesmo código que o teste
// de paridade compara com o Python, byte a byte (`worker/ficha/teste-volta.mjs`)
import { terminadosDe, volta as voltaJs } from '../../ficha/src/volta.js';
import { UA, pedirFicha } from '../../ficha/src/fonte.js';
import { lerJson } from '../../ficha/src/pyjson.js';
import { aplicarRemendo, juntarRemendos, remendoEmTexto } from './remendos.js';
import {
  PONTEIRO_DO_ENSAIO, baldeDoEnsaio, fichaSimulada, fonteDoEnsaio, ponteiroDoEnsaio, prefixoDoEnsaio, semearAgenda,
  semearCalendario,
} from './ensaio.js';
import {
  ERROS_MAX, ERRO_MAX, HISTORICO_MAX, PULSO_MS, TAREFAS, VIGIA_MS, ambiente, autorizado, corridaMorta, corridaParada, corridaPerdida, decidir, fimPeloAviso, reinicioDoObjecto, voltaInterrompida, erroDaVolta, fimDoExec, vigiar,
  faltaPlano, juntarTerminados, planoDaCorrida, planoDaRonda, planoValido, resumoDaCorrida,
  ENSAIO_AVARIAS, REGISTO_MAX, ambienteDaTarefa, ensaioValido, linhaDoRegisto, pausaAntesDeRelancar, veredictoDoEnsaio,
  OBSERVADOR, PREFIXO_DADOS, FECHO_REPETICOES, depoisDoFecho, planoDoFecho, juntarAoObjecto, medidaDoObjecto, registoDoObjecto, resultadoDoObjecto, tirarDoObjecto,
  despertarDepoisDe, VOLTA_BLOCO_TECTO_S, VOLTA_OBJECTO_TECTO_S, VOLTA_TECTO_S, blocoDeVoltas, depoisDeOcupada, despertadorPerdido, fimDoBloco, primeiraDoBloco, proximaVolta, resultadoDaVolta,
} from './regras.js';

/**
 * Um só objecto, e por isso um só contentor de cada vez: a fonte aguenta um pedido por segundo, e
 * dois raspadores ao mesmo tempo eram o dobro (docs/02, Decisão 7, "Onde corre"). O ensaio, a
 * ronda e o ao vivo partilham-no, e um não arranca enquanto outro corre.
 *
 * **A excepção é o ensaio de avarias, só no DEV** (20/12/2026): uma segunda instância, com o nome
 * `ENSAIO_AVARIAS`, e o seu contentor. Não pede nada à APL — a fonte dele é simulada —, e por isso
 * não conta para a regra de um raspador de cada vez.
 *
 * **Na jurisdição da UE.** Medido a 04/12/2026: a instância arrancou em Milão.
 */
export class Raspador extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    // cada instância do objecto tem o seu; ver `reinicioDoObjecto`
    this.arranque = crypto.randomUUID().slice(0, 8);
    // **Uma instância nova não herda o tempo de inactividade nem o `monitor()` da anterior**
    // (documentação lida a 19/12/2026: um objecto que reinicia "starts without one", e "Without a
    // timeout, Cloudflare stops the container shortly after the Durable Object becomes inactive").
    // Até 19/12 o construtor não fazia nada, e um reinício ou despejo a meio de um passo sem
    // avisos deixava o contentor sem protecção — é a explicação mais provável para as 6 corridas
    // de sábado que morreram ao minuto em que a ronda depois dos jogos arrancava.
    ctx.blockConcurrencyWhile(async () => {
      const c = ctx.container;
      if (!c?.running) return;
      const ultimo = await ctx.storage.get('ultimo');
      await c.setInactivityTimeout((TAREFAS[ultimo?.tarefa] ?? TAREFAS.aovivo).inactividade);
      ctx.waitUntil(c.monitor().catch(() => undefined));
      // e o vigia continua, mesmo que o despertador se tenha perdido com a instância antiga
      if (!(await ctx.storage.getAlarm())) await ctx.storage.setAlarm(Date.now() + VIGIA_MS);
    });
  }

  async lancar(nome, opcoes = {}) {
    const tarefa = TAREFAS[nome];
    const c = this.ctx.container;
    // **o ensaio de uma publicação não interrompe as voltas** (20/12/2026): o contentor delas está de
    // pé o bloco inteiro. Corre no fim do bloco, e a publicação diz que ficou para depois.
    // O mesmo na publicação que traz as voltas, com o ciclo longo ainda a correr.
    const antes = await this.ctx.storage.get('ultimo');
    if (nome === 'ensaio' && ambiente(this.env).voltas && antes?.tarefa === 'aovivo' && antes.estado === 'a correr') {
      await this.ctx.storage.put('ensaio_pendente', true);
      return { estado: 'adiado', motivo: 'o ao vivo está a correr em voltas; o ensaio corre no fim do bloco' };
    }
    if (c.running || (nome === 'ronda' && !primeiraDoBloco(antes))) return { estado: 'a correr', ...antes };
    const perdida = corridaPerdida(await this.ctx.storage.get('ultimo'), await this.ctx.storage.get('progresso'));
    if (perdida) await this.historiar(perdida);
    const inicio = new Date().toISOString();
    await this.ctx.storage.put('ultimo', { estado: 'a correr', tarefa: nome, inicio, objecto: this.arranque });
    // O contentor arranca a dormir, e a tarefa corre lá dentro por `exec`: é a única forma de a
    // sua linha de medida voltar até aqui (ver `medidaDoEnsaio`). O `sleep` é um tecto — sai
    // sozinho se tudo o resto falhar. Vai dentro de um `sh -c` porque a documentação não diz se o
    // CMD da imagem se junta ao `entrypoint`; se se juntar, o `sh` ignora-o.
    //
    // **A internet só abre para o que pede à fonte**: o ensaio não pede nada a ninguém, e assim
    // nem pode.
    c.start({ image: c.images.base, instance: 'lite', enableInternet: tarefa.internet,
      entrypoint: ['/bin/sh', '-c', `sleep ${tarefa.tecto}`] });
    await c.setInactivityTimeout(tarefa.inactividade);
    // um `monitor()` pendente é o que a documentação diz que mantém o objecto vivo enquanto o
    // contentor corre (lida a 03/12/2026); rejeita quando o `destroy` o pára, e isso é o fim normal
    this.ctx.waitUntil(c.monitor().catch(() => undefined));
    // no ensaio de avarias (só no DEV), o contentor fala com a instância dele e leva a configuração
    const env = ambienteDaTarefa(tarefa, this.env, await this.ctx.storage.get('ensaio'));
    // **os ficheiros que as voltas do objecto escreveram, e que o arquivo ainda não tem**: a tarefa
    // vai buscá-los ao balde antes de trabalhar (`contentor.trazer_do_objecto`), senão o `reconciliar`
    // dela punha por cima, no balde, as fichas de antes dos jogos (ver `juntarAoObjecto`)
    const doObjecto = (await this.ctx.storage.get('do_objecto')) ?? [];
    if (doObjecto.length) env.DO_OBJECTO = doObjecto.join(',');
    this.ctx.waitUntil(this.correr(nome, tarefa, opcoes, inicio, env));
    return { estado: 'começou', tarefa: nome, inicio };
  }

  async correr(nome, tarefa, opcoes, inicio, env) {
    const c = this.ctx.container;
    let r;
    try {
      // o `exec` recusa um contentor que ainda não arrancou, e o arranque não tem promessa a que
      // se espere; tenta-se de segundo a segundo, até 2 min. Uma recusa do `exec` quer dizer que o
      // processo não começou, e por isso repetir não corre a tarefa duas vezes.
      const p = await tentar(() => c.exec(tarefa.comando(opcoes, this.env),
        { cwd: '/app/scraper', stdout: 'pipe', stderr: 'pipe', env }));
      const o = await p.output();
      const texto = (b) => new TextDecoder().decode(b);
      r = fimDoExec(inicio, new Date().toISOString(),
        { exitCode: o.exitCode, stdout: texto(o.stdout), stderr: texto(o.stderr) });
    } catch (e) {
      r = { ...fimDoExec(inicio, new Date().toISOString(), { exitCode: null, stdout: '', stderr: '' }),
        erro: String(e?.message ?? e) };
    }
    // o aviso final ou o vigia podem já a ter fechado: aí não se repete a linha do histórico. E o
    // fim de um `exec` antigo que chegue tarde não toca na corrida que o vigia lançou entretanto —
    // até 19/12 a condição era `inicio !== inicio || …`, que fazia exactamente isso, e destruía o
    // contentor da corrida nova
    const agora = await this.ctx.storage.get('ultimo');
    if (agora?.inicio !== inicio) return;
    if (agora.estado === 'a correr') {
      await this.ctx.storage.put('ultimo', { ...r, tarefa: nome });
      await this.historiar(resumoDaCorrida(nome, r));
    }
    // acabada a tarefa, não há razão para pagar mais um segundo de contentor
    await c.destroy().catch(() => undefined);
    if (nome === 'ronda') await this.aplicarPlanoDaRonda(r.medida);
    // e o ao vivo deixa um plano novo quando a agenda do início do bloco mudou hoje
    if (nome === 'aovivo') await this.trocarPlano(planoDaCorrida('aovivo', r.medida));
    // e o despertador decide já o que vem a seguir, em vez de esperar pelo pulso
    if (despertarDepoisDe(nome, { plano: await this.ctx.storage.get('plano'),
      noitePendente: await this.ctx.storage.get('noite_pendente') })) {
      await this.ctx.storage.setAlarm(Date.now() + 5000);
    }
  }

  async historiar(linha) {
    const historico = (await this.ctx.storage.get('historico')) ?? [];
    await this.ctx.storage.put('historico', [...historico, linha].slice(-HISTORICO_MAX));
  }

  /**
   * **O modo automático** (06/12/2026): uma ronda às 23:30, o plano dos jogos tirado dela, o ao
   * vivo de cada jogo e a ronda 40 min depois de cada bloco. Desligado por omissão, e desligado
   * custa zero pedidos — é o que o site de testes custava até aqui, por decisão do dono a 30/10.
   *
   * **Ligado, a APL recebe os jogos do site de testes além dos de produção**, enquanto os dois
   * correrem lado a lado: ~59 pedidos à noite, ~95 a 135 por jogo e ~59 por bloco de jogos. Por
   * isso liga-se para uma medição com data, como o piloto de 05/12, e desliga-se a seguir.
   */
  async automatico(ligado) {
    await this.ctx.storage.put('automatico', ligado);
    if (!ligado) await this.ctx.storage.delete('noite_pendente');
    return { automatico: ligado };
  }

  /** A ronda das 23:30, lançada pelo `cron` do Worker. Com o contentor ocupado, fica para depois. */
  async noite() {
    if (!(await this.ctx.storage.get('automatico'))) return { estado: 'desligado' };
    // **um bloco de voltas aberto também é ocupado**, mesmo sem contentor: as do objecto não o têm
    // (20/12/2026), e uma ronda lançada a meio apagava o registo do bloco
    if (this.ctx.container.running || !primeiraDoBloco(await this.ctx.storage.get('ultimo'))) {
      // um jogo das 22:00 ainda pode estar a ser seguido: a ronda corre quando ele acabar
      await this.ctx.storage.put('noite_pendente', true);
      return { estado: 'pendente' };
    }
    await this.ctx.storage.delete('noite_pendente');
    return this.lancar('ronda', { noite: true });
  }

  /** O plano do piloto ao vivo: guarda-o e acorda já, para decidir. */
  async planear(jogos) {
    await this.ctx.storage.put('plano', { jogos, criado: new Date().toISOString() });
    await this.ctx.storage.delete('progresso');
    await this.ctx.storage.setAlarm(Date.now() + 1000);
    return { estado: 'planeado', jogos };
  }

  async cancelar() {
    await this.ctx.storage.delete('plano');
    await this.ctx.storage.deleteAlarm();
    if (this.ctx.container.running) await this.ctx.container.destroy().catch(() => undefined);
    return { estado: 'cancelado' };
  }

  /**
   * **No modo automático, a ronda deixa o plano dos jogos a seguir.** Uma lista vazia é um dia sem
   * jogos, e vale. Desde 19/12 uma ronda que falhou também deixa um, tirado da agenda que já estava
   * no arquivo (`contentor._plano_mesmo_sem_ronda`), e chega pelo aviso final ou pelo fim do
   * `exec` — o que vier primeiro; o segundo é igual e não muda nada.
   */
  async aplicarPlanoDaRonda(medida) {
    // o que a ronda levou para o arquivo deixa de ser só do objecto — e só isso: o que uma volta
    // escreveu entretanto fica na lista para a tarefa seguinte
    const levados = medida?.ronda?.do_objecto?.no_arquivo ? medida.ronda.do_objecto.levados : null;
    if (Array.isArray(levados) && levados.length) {
      await this.ctx.storage.put('do_objecto', tirarDoObjecto(await this.ctx.storage.get('do_objecto'), levados));
    }
    if (!(await this.ctx.storage.get('automatico'))) return;
    const plano = planoDaRonda(medida);
    if (!plano) return;
    await this.ctx.storage.put('plano_visto', new Date().toISOString());
    const antes = await this.ctx.storage.get('plano');
    if (plano.length && JSON.stringify(antes?.jogos) === JSON.stringify(plano) && !antes?.acabou) return;
    if (plano.length) await this.planear(plano);
    else await this.ctx.storage.delete('plano');
  }

  /**
   * A ronda das 07:00, só se a da noite não deixou plano (`faltaPlano`). Fica nos erros do
   * `/estado`, porque quer dizer que a noite falhou.
   */
  async manha() {
    if (!(await this.ctx.storage.get('automatico'))) return { estado: 'desligado' };
    // antes de 19/12 não se guardava o `plano_visto`; a hora do plano em vigor serve na primeira manhã
    const visto = (await this.ctx.storage.get('plano_visto')) ?? (await this.ctx.storage.get('plano'))?.criado;
    if (!faltaPlano(visto, Date.now())) return { estado: 'há plano', visto };
    const erros = (await this.ctx.storage.get('erros')) ?? [];
    await this.ctx.storage.put('erros', [...erros, { em: new Date().toISOString(), onde: 'Worker: ronda das 07:00',
      erro: `a ronda da noite não deixou plano (o último é de ${visto ?? 'nunca'}); corre-se outra vez agora` }].slice(-ERROS_MAX));
    return this.noite();
  }

  /**
   * O plano novo que o ao vivo trouxe (ver `planoDaCorrida`). Sem mexer no progresso nem no
   * despertador, ao contrário do `planear`: a corrida ainda pode estar a acabar, e o pulso segue.
   * Chega pelo aviso final e pelo fim do `exec` — o que vier primeiro; o segundo é igual.
   */
  async trocarPlano(jogos) {
    if (!jogos || !(await this.ctx.storage.get('automatico'))) return;
    if (jogos.length) await this.ctx.storage.put('plano', { jogos, criado: new Date().toISOString(), de: 'início do bloco' });
    else await this.ctx.storage.delete('plano');
  }

  async progresso(p) {
    // só os terminados passam de um aviso para o seguinte: o `fim` de uma corrida antiga, se
    // passasse, fazia o despertador dar por acabada a corrida nova
    const antes = (await this.ctx.storage.get('progresso')) ?? {};
    const em = new Date().toISOString();
    await this.ctx.storage.put('progresso', { ...p, terminados: juntarTerminados(antes.terminados, p.terminados), em });
    let ultimo = await this.ctx.storage.get('ultimo');
    // as voltas do objecto contam os reinícios elas mesmas (`voltaInterrompida`): uma instância nova
    // entre duas voltas é o normal
    const reiniciado = p?.no_objecto ? null : reinicioDoObjecto(ultimo, this.arranque, em);
    if (reiniciado) {
      await this.ctx.storage.put('ultimo', (ultimo = reiniciado));
      if (ultimo.modo === 'voltas') {
        await this.anotarErro({ onde: 'Worker: objecto', erro: `o objecto do Worker reiniciou a meio do bloco (${ultimo.reinicios}.º reinício); a volta seguinte correu na instância nova` });
      }
    }
    // o aviso final pode ser o único fim que chega, se o objecto reiniciar (16/12 e 17/12/2026)
    if (p?.fim !== undefined) {
      if (ultimo?.tarefa === 'ronda') await this.aplicarPlanoDaRonda({ ronda: p });
      else await this.trocarPlano(planoDaCorrida('aovivo', { aovivo: p }));
      const r = fimPeloAviso(ultimo, p, em);
      if (r) {
        await this.ctx.storage.put('ultimo', { ...r, tarefa: ultimo.tarefa });
        await this.historiar(resumoDaCorrida(ultimo.tarefa, r));
        // o processo sai a seguir ao aviso; o despertador pára o contentor e decide o que vem
        await this.ctx.storage.setAlarm(Date.now() + 5000);
      }
    }
    await this.registar(em, p);
    // cada volta que falhou fica na lista, mesmo que a corrida continue e acabe bem
    const erro = erroDaVolta(p, em);
    if (erro) {
      const erros = (await this.ctx.storage.get('erros')) ?? [];
      await this.ctx.storage.put('erros', [...erros, erro].slice(-ERROS_MAX));
    }
  }

  /**
   * **O despertador da Cloudflare**, o primeiro passo do que a fase 4 faz em grande: é ele, e não
   * a GitHub, que decide quando o contentor trabalha. Acorda de 10 em 10 min enquanto o
   * contentor corre, e 30 min antes do próximo jogo quando não corre.
   */
  /**
   * **O despertador nunca morre enquanto houver plano** (19/12/2026). Um `alarm()` que lança
   * erro só se repete 6 vezes, e depois "the alarm [does] not be re-run in the future until the
   * next time you call `setAlarm`" (documentação lida a 19/12) — o dia de jogos acabava ali, em
   * silêncio. O erro fica na lista `erros` do `/estado`, com o sítio e a hora.
   */
  async alarm() {
    try {
      await this.despertar();
    } catch (e) {
      const erros = (await this.ctx.storage.get('erros')) ?? [];
      await this.ctx.storage.put('erros', [...erros, { em: new Date().toISOString(), onde: 'Worker: alarm()',
        erro: String(e?.stack ?? e?.message ?? e).slice(0, ERRO_MAX) }].slice(-ERROS_MAX));
    } finally {
      const plano = await this.ctx.storage.get('plano');
      if (plano && !plano.acabou && !(await this.ctx.storage.getAlarm())) {
        await this.ctx.storage.setAlarm(Date.now() + VIGIA_MS);
        // nas voltas, o despertador marca-se sempre antes da volta: faltar aqui é ter-se perdido
        if (ambiente(this.env).voltas) {
          await this.anotarErro({ onde: 'Worker: alarm()', erro: 'o despertador perdeu-se a meio do bloco: marcado outra vez para daqui a 1 min' });
        }
      }
    }
  }

  /** Fecha a corrida que ficou "a correr" sem contentor (`corridaMorta`). */
  async fecharSeMorta() {
    const ultimo = await this.ctx.storage.get('ultimo');
    // nas voltas, um contentor parado entre duas voltas é normal: a seguinte arranca outro
    if (ultimo?.modo === 'voltas') return;
    const linha = corridaMorta(ultimo, await this.ctx.storage.get('progresso'), this.ctx.container.running, Date.now());
    if (!linha) return;
    await this.ctx.storage.put('ultimo', { ...linha, tarefa: ultimo.tarefa });
    await this.historiar(linha);
  }

  async despertar() {
    if (ambiente(this.env).voltas) return this.despertarVoltas();
    await this.fecharSeMorta();
    const c = this.ctx.container;
    if (!c.running && (await this.ctx.storage.get('noite_pendente'))) {
      await this.noite();
      return;
    }
    const plano = await this.ctx.storage.get('plano');
    const prog = (await this.ctx.storage.get('progresso')) ?? {};
    if (c.running) {
      // Se o objecto tiver reiniciado a meio, ninguém recebeu o fim do `exec` e o contentor ficou
      // a dormir no `sleep`: o aviso final da tarefa diz que ela acabou, e pára-se aqui — com ou
      // sem plano, porque desde 18/12 é o aviso final que marca este despertador para daqui a 5 s.
      const corrida = (await this.ctx.storage.get('ultimo')) ?? {};
      // fechada pelo aviso final, mas com o contentor de pé: o fim do `exec` não chegou e não vai
      // chegar, e o `progresso` pode já ter sido limpo pelo plano novo da ronda
      if ((prog.fim && prog.em > (corrida.inicio ?? '')) || corrida.estado !== 'a correr') {
        await c.destroy().catch(() => undefined);
      } else {
        const v = vigiar(corrida, prog, await this.ctx.storage.get('pulso'), Date.now());
        if (v) {
          // parado ou mudo: pára-se, fica a linha com o motivo, e relança-se já — sem a pausa de
          // 10 min, que é para corridas que acabaram, não para as que se perderam
          const linha = corridaParada(corrida, prog, v, Date.now());
          await this.ctx.storage.put('ultimo', { ...linha, tarefa: corrida.tarefa });
          await this.historiar(linha);
          await c.destroy().catch(() => undefined);
          await this.ctx.storage.setAlarm(Date.now() + 5000);
          return;
        }
        if (plano) await this.ctx.storage.setAlarm(Date.now() + (corrida.tarefa === 'aovivo' ? VIGIA_MS : PULSO_MS));
        return;
      }
    }
    if (!plano) return;
    const d = decidir(plano.jogos, prog.terminados, Date.now());
    // **Dez minutos entre duas corridas, no mínimo.** Um contentor que saia logo — sem arquivo no
    // balde, um erro no arranque, um jogo adiado que a ronda já não segue — seria relançado de 5
    // em 5 s pelo aviso do fim, a noite inteira. Ninguém pede nada à fonte nesse ciclo, mas cada
    // arranque é uma instância.
    const pausa = pausaAntesDeRelancar((await this.ctx.storage.get('ultimo')) ?? {});
    if (d.lancar && Date.now() < pausa) {
      await this.ctx.storage.setAlarm(pausa);
      return;
    }
    if (d.lancar) {
      await this.lancar('aovivo', { jogos: d.lancar, rondas: !!(await this.ctx.storage.get('automatico')) });
    }
    if (d.acordar) await this.ctx.storage.setAlarm(d.acordar);
    else await this.ctx.storage.put('plano', { ...plano, acabou: new Date().toISOString() });
  }

  /**
   * **O despertador no modo de voltas curtas** (20/12/2026, Decisão 9 no `docs/02`).
   *
   * Uma volta de 30 em 30 s enquanto há jogos a decorrer: o próximo despertador marca-se **antes**
   * de a volta correr, para um reinício do objecto a meio dela não parar a corrente — a instância
   * nova acorda à hora marcada e lança a seguinte. Sem vigia nem pulso: uma volta que encrave morre
   * no `timeout` dela, e uma que morra perde-se sozinha.
   */
  async despertarVoltas() {
    const s = this.ctx.storage, c = this.ctx.container;
    const ultimo = (await s.get('ultimo')) ?? {};
    // a ronda da noite (ou uma à mão), ou o ensaio de uma publicação, têm o contentor: não se lhes
    // toca — o ensaio corre sem internet, e uma volta lá dentro falhava
    if ((ultimo.tarefa === 'ronda' || ultimo.tarefa === 'ensaio') && ultimo.estado === 'a correr' && c.running) {
      await s.setAlarm(Date.now() + VIGIA_MS);
      return;
    }
    // **A passagem do ciclo longo para as voltas**, na publicação que a traz: o processo de horas
    // ainda pode estar a correr no contentor, e duas leituras da mesma árvore eram o dobro dos
    // pedidos à APL. Pára-se, e fica no histórico porquê.
    if (ultimo.tarefa === 'aovivo' && ultimo.modo !== 'voltas' && ultimo.estado === 'a correr') {
      if (c.running) await c.destroy().catch(() => undefined);
      const linha = { ...corridaPerdida(ultimo, await s.get('progresso')), fim: new Date().toISOString(),
        estado: 'trocada pelas voltas', fechada_por: 'voltas', erro: 'o ciclo longo parou para dar lugar às voltas curtas' };
      await s.put('ultimo', linha);
      await this.historiar(linha);
      await s.setAlarm(Date.now() + 5000);
      return;
    }
    const plano = await s.get('plano');
    const prog = (await s.get('progresso')) ?? {};
    const p = plano ? proximaVolta(plano, prog, Date.now()) : { jogos: null, proxima: null };
    if (!p.jogos) {
      // o bloco acabou: fica no histórico, e o contentor não fica a dormir até ao próximo
      if (ultimo.modo === 'voltas' && ultimo.estado === 'a correr') {
        const linha = fimDoBloco(ultimo, Date.now());
        await s.put('ultimo', linha);
        await this.historiar(linha);
      }
      if (c.running && !(await s.get('fecho'))?.em_curso) await c.destroy().catch(() => undefined);
      if (this.env.BALDE) await this.aplicarRemendos();
      await this.contarNaConsola({}, 0, true);
      if (await s.get('noite_pendente')) { await this.noite(); return; }
      if (await s.get('ensaio_pendente')) {
        await s.delete('ensaio_pendente');
        await this.lancar('ensaio');
        return;
      }
      if (!plano) return;
      if (p.proxima) await s.setAlarm(p.proxima);
      else await s.put('plano', { ...plano, acabou: new Date().toISOString() });
      return;
    }
    await s.setAlarm(p.proxima);
    // uma volta desta mesma instância ainda a correr (mais de 30 s): espera-se por ela
    const emCurso = await s.get('volta_em_curso');
    if (emCurso?.objecto === this.arranque) return;
    // **no DEV, a volta corre aqui dentro, sem contentor** (20/12/2026, passo 2b.2) — e no ensaio de
    // avarias também, desde 22/12, quando ele o pede (`no_objecto`); o de 20/12 injecta as avarias no
    // Python do contentor, e por isso continua a ensaiar lá
    const ensaio = await s.get('ensaio');
    if (ambiente(this.env).voltaNoObjecto && this.env.BALDE && (!ensaio || ensaio.no_objecto)) {
      await this.voltaNoObjecto(p.jogos, primeiraDoBloco(ultimo));
      return;
    }
    await this.volta(p.jogos, primeiraDoBloco(ultimo));
  }

  /**
   * **Uma volta feita pelo objecto**: as fichas pedidas à APL daqui, os ficheiros lidos e escritos no
   * balde pela ligação `BALDE`, e a mesma medida que a volta do contentor deixava — o resto do Worker
   * (o bloco, o `/estado`, os erros, o despertador) não distingue uma da outra.
   *
   * **Custo para a APL: o mesmo que a volta do contentor**, uma ficha por jogo a decorrer em cada
   * volta de 30 s — 15 jogos à mesma hora são 15 pedidos, com o espaçamento do ambiente (2 s no DEV).
   * Não acrescenta nenhum; tira o contentor de seis horas de pé para isso.
   *
   * O que fica de fora até ao passo 2b.3: o fecho de cada prova (tabelas, marcadores, boletim) e a
   * ronda do início do bloco. Até lá faz-se na ronda da noite, que é do contentor.
   */
  async voltaNoObjecto(jogos, primeira) {
    const s = this.ctx.storage, c = this.ctx.container;
    const a = ambiente(this.env);
    const inicio = new Date().toISOString();
    const interrompida = voltaInterrompida(await s.get('volta_em_curso'), this.arranque);
    if (interrompida) {
      const ultimo = reinicioDoObjecto(await s.get('ultimo'), this.arranque, inicio);
      if (ultimo) await s.put('ultimo', ultimo);
      await this.anotarErro({ onde: 'Worker: objecto', erro: interrompida });
    }
    await s.put('volta_em_curso', { inicio, objecto: this.arranque, jogos, no_objecto: true });
    // as contas do fecho recomeçam em cada bloco (os jogos de outro bloco já se fecharam)
    if (primeira && !(await s.get('fecho'))?.em_curso) await s.delete('fecho');
    // o contentor das voltas antigas, se ficou de pé: não se paga por ele — mas o de um fecho a correr
    // está a trabalhar (2b.3)
    if (c.running && !(await s.get('fecho'))?.em_curso) await c.destroy().catch(() => undefined);
    // o que um fecho deixou nos ficheiros partilhados entra antes de a volta os ler
    await this.aplicarRemendos();
    const n = ((await s.get('voltas_do_objecto')) ?? 0) + 1;
    await s.put('voltas_do_objecto', n);
    const t0 = Date.now();
    const ensaio = await s.get('ensaio');
    const balde = await this.baldeDosDados(ensaio);
    // **uma volta abandonada não pede mais nada** (22/12/2026): passado o tecto ela continua a correr
    // em fundo, presa no que a prendeu, e sem isto podia voltar a pedir fichas à APL — ou escrever no
    // balde por cima da volta seguinte
    let abandonada = false;
    const ler = async (k) => {
      const o = await balde.get(k);
      return o ? o.text() : null;
    };
    const fonte = ensaio ? fonteDoEnsaio(ensaio, this.dependenciasDoEnsaio()) : pedirFicha;
    const intervalo = ensaio?.intervalo ?? a.intervalo;
    // um pedido de cada vez, com o espaçamento do ambiente entre o fim de um e o início do seguinte
    let depois = 0;
    const pedir = async (id) => {
      const falta = depois + intervalo * 1000 - Date.now();
      if (depois && falta > 0) await new Promise((ok) => setTimeout(ok, falta));
      if (abandonada) throw Object.assign(new Error('a volta foi abandonada no tecto'), { fonteMal: true });
      try {
        return await fonte(id);
      } finally {
        depois = Date.now();
      }
    };
    let medida;
    let tecto;
    try {
      const corrida = voltaJs({ ler, pedir, agora: Date.now(), lerFicha: ensaio ? fichaSimulada : undefined,
        opcoes: { ronda: n, so: a.todos && !ensaio ? null : jogos, todos: a.todos && !ensaio } });
      // a volta abandonada ainda pode rebentar mais tarde, quando já ninguém espera por ela
      corrida.catch(() => undefined);
      const r = await Promise.race([
        corrida,
        new Promise((_, nao) => {
          tecto = setTimeout(() => {
            abandonada = true;
            nao(new Error(`a volta do objecto passou dos ${VOLTA_OBJECTO_TECTO_S} s e foi abandonada; a seguinte corre à hora`));
          }, VOLTA_OBJECTO_TECTO_S * 1000);
        }),
      ]);
      clearTimeout(tecto);
      const porEnviar = [];
      const enviados = [];
      for (const [k, texto] of Object.entries(r.escritos)) {
        try {
          await balde.put(k, texto, { httpMetadata: { contentType: 'application/json; charset=utf-8' } });
          enviados.push(k);
        } catch {
          porEnviar.push(k);
        }
      }
      if (enviados.length) await s.put('do_objecto', juntarAoObjecto(await s.get('do_objecto'), enviados));
      const lerAgora = async (k) => (k in r.escritos ? r.escritos[k] : ler(k));
      const terminados = await terminadosDe(jogos, lerAgora, Date.now());
      const porFazer = await this.planearFecho(jogos, terminados, lerAgora);
      medida = medidaDoObjecto({ volta: n, r, terminados, porEnviar, segundos: (Date.now() - t0) / 1000, porFazer });
      await this.contarNaConsola(r.porTipo, r.falhados, false);
    } catch (e) {
      clearTimeout(tecto);
      medida = medidaDoObjecto({ volta: n, segundos: (Date.now() - t0) / 1000,
        erro: { erro: String(e?.message ?? e), onde: 'Worker: volta no objecto' } });
    }
    await s.delete('volta_em_curso');
    const res = resultadoDoObjecto(medida);
    await s.put('ultimo', blocoDeVoltas((await s.get('ultimo')) ?? {}, res, Date.now(), this.arranque));
    if (res.progresso) await this.progresso({ ...res.progresso, no_objecto: true });
    if (res.erro) await this.anotarErro({ volta: n, ...res.erro });
  }

  /**
   * **Os jogos que acabaram nesta volta, e o fecho deles** (passo 2b.3). As contas são do
   * `planoDoFecho`; aqui só se lê a agenda, se guarda o estado, e se arranca o contentor. Devolve se
   * ainda falta fechar alguma coisa, para o bloco não acabar antes.
   */
  async planearFecho(jogos, terminados, ler) {
    const s = this.ctx.storage;
    let comps = new Map();
    try {
      comps = new Map(JSON.parse(await ler('agenda.json')).jogos.map((j) => [j.id, j.comp]));
    } catch {
      // sem agenda não se sabe a prova: o jogo fecha-se na ronda da noite, e não pára a volta
    }
    const automatico = !!(await s.get('automatico'));
    const p = planoDoFecho(await s.get('fecho'), { jogos, terminados, compDe: (i) => comps.get(i), agora: Date.now(), automatico });
    await s.put('fecho', p.estado);
    if (p.perdido) await this.anotarErro({ onde: 'Worker: fecho', erro: p.perdido });
    if (p.lancar) this.ctx.waitUntil(this.fecho(p.lancar));
    return p.porFazer;
  }

  /**
   * **O fecho no contentor**: arranca, corre o `hoquei.contentor fecho`, e pára. O que ele enviou
   * entra na lista do objecto; os campos que mudou nos ficheiros partilhados ficam guardados até à
   * próxima volta (`aplicarRemendos`). Uma falha fica nos `erros`, com o sítio.
   */
  async fecho(l) {
    const s = this.ctx.storage, c = this.ctx.container;
    const tarefa = TAREFAS.fecho;
    let medida = null;
    let erro = null;
    try {
      if (!c.running) {
        c.start({ image: c.images.base, instance: 'lite', enableInternet: tarefa.internet,
          entrypoint: ['/bin/sh', '-c', `sleep ${tarefa.tecto}`] });
        await c.setInactivityTimeout(tarefa.inactividade);
        this.ctx.waitUntil(c.monitor().catch(() => undefined));
      }
      // no ensaio de avarias, o fecho fala com a instância dele, com a APL simulada e o prefixo dele
      const env = ambienteDaTarefa(tarefa, this.env, await s.get('ensaio'));
      const doObjecto = (await s.get('do_objecto')) ?? [];
      if (doObjecto.length) env.DO_OBJECTO = doObjecto.join(',');
      const proc = await tentar(() => c.exec(tarefa.comando(l, this.env),
        { cwd: '/app/scraper', stdout: 'pipe', stderr: 'pipe', env }));
      const o = await proc.output();
      const texto = (b) => new TextDecoder().decode(b);
      // a última linha com a medida, lida com o `lerJson`: os remendos trazem os decimais da tabela
      const linha = texto(o.stdout).trim().split('\n').reverse().find((x) => x.startsWith('{'));
      medida = linha ? lerJson(linha).fecho ?? null : null;
      if (o.exitCode !== 0 || !medida) {
        const fimDoStderr = texto(o.stderr).trim().split('\n').pop();
        erro = medida?.erro ?? `o fecho saiu com ${o.exitCode}${fimDoStderr ? `: ${fimDoStderr}` : ''}`;
      }
    } catch (e) {
      erro = `o exec do fecho não correu: ${e?.message ?? e}`;
    }
    if (medida?.enviados?.length) await s.put('do_objecto', juntarAoObjecto(await s.get('do_objecto'), medida.enviados));
    if (medida?.remendos && Object.keys(medida.remendos).length) {
      await s.put('remendos', [...((await s.get('remendos')) ?? []), remendoEmTexto(medida.remendos)]);
    }
    // um fecho que falhou devolve as provas dele ao seguinte (`FECHO_REPETICOES`)
    const { desistidas, ...depois } = depoisDoFecho(await s.get('fecho'), medida);
    await s.put('fecho', depois);
    if (desistidas) {
      await this.anotarErro({ onde: 'Worker: fecho', erro: `o fecho das provas ${desistidas.join(', ')} falhou ${FECHO_REPETICOES + 1} vezes: ficam para a ronda da noite` });
    }
    await s.put('ultimo_fecho', { em: new Date().toISOString(), provas: l.provas, fichas: l.fichas,
      // `Number`: a medida lê-se com o `lerJson` (pelos decimais dos remendos), e um `NumeroPy` guardado
      // tal e qual saía no `/estado` como {"texto": "3.3"} — visto a 21/12/2026
      ...(medida && { segundos: Number(medida.segundos), enviados: medida.enviados?.length ?? 0, concluidos: medida.concluidos }),
      ...(erro && { erro: String(erro).slice(0, ERRO_MAX) }) });
    if (erro) await this.anotarErro({ onde: medida?.onde ?? 'contentor: fecho', erro: String(erro).slice(0, ERRO_MAX) });
    await c.destroy().catch(() => undefined);
    // sem jogos a decorrer, a volta seguinte pode estar a 5 min: os remendos entram já, numa volta que
    // não pede nada à APL (todos os jogos dela estão acabados)
    const prog = (await s.get('progresso')) ?? {};
    if (!prog.a_decorrer) {
      const alarme = await s.getAlarm();
      if (!alarme || alarme > Date.now() + 10000) await s.setAlarm(Date.now() + 5000);
    }
  }

  /** Os remendos dos fechos, por cima do que está no balde (ver `remendos.js`). */
  async aplicarRemendos() {
    const s = this.ctx.storage;
    const textos = (await s.get('remendos')) ?? [];
    if (!textos.length) return;
    const balde = await this.baldeDosDados(await s.get('ensaio'));
    const escritos = [];
    for (const [chave, remendo] of Object.entries(juntarRemendos(textos))) {
      try {
        const o = await balde.get(chave);
        if (!o) continue;
        const novo = aplicarRemendo(chave, await o.text(), remendo);
        await balde.put(chave, novo, { httpMetadata: { contentType: 'application/json; charset=utf-8' } });
        escritos.push(chave);
      } catch (e) {
        // fica para a volta seguinte, e diz-se
        await this.anotarErro({ onde: 'Worker: remendos do fecho', erro: `${chave}: ${e?.message ?? e}` });
        return;
      }
    }
    await s.delete('remendos');
    if (escritos.length) await s.put('do_objecto', juntarAoObjecto(await s.get('do_objecto'), escritos));
  }

  /**
   * **O balde dos ficheiros que a app lê**, com as chaves relativas a `PREFIXO_DADOS`. No ensaio de
   * avarias, o mesmo debaixo do prefixo dele e com as avarias do R2 (`ensaio.js`).
   */
  async baldeDosDados(ensaio) {
    const b = this.env.BALDE;
    if (!ensaio) {
      return { get: (k) => b.get(`${PREFIXO_DADOS}/${k}`), put: (k, v, o) => b.put(`${PREFIXO_DADOS}/${k}`, v, o) };
    }
    return baldeDoEnsaio(b, ensaio, `${prefixoDoEnsaio(ensaio)}${PREFIXO_DADOS}/`, this.dependenciasDoEnsaio());
  }

  /**
   * O relógio, a espera e as marcas de "já feita" das avarias de uma vez — guardadas no armazenamento,
   * para sobreviverem ao objecto que a avaria reinicia. E o reinício: o `sync` antes do `abort`, senão
   * a marca podia perder-se com a instância e a avaria repetia-se a cada volta da janela.
   */
  dependenciasDoEnsaio() {
    const s = this.ctx.storage;
    return {
      agora: () => Date.now(),
      dormir: (ms) => new Promise((ok) => setTimeout(ok, ms)),
      umaVez: async (a) => {
        const feitas = (await s.get('feitas')) ?? [];
        if (feitas.includes(a.nome)) return false;
        await s.put('feitas', [...feitas, a.nome]);
        return true;
      },
      abortar: async (a) => {
        await s.sync?.();
        this.ctx.abort(`ensaio de avarias: ${a.nome}, o objecto morre a meio da volta`);
      },
    };
  }

  /**
   * Os pedidos das voltas do objecto, na consola, como os do contentor (`registo.registar`): de
   * 10 em 10 min, e no fim do bloco. Uma contagem perdida não pára uma volta — fica no `/estado`.
   */
  async contarNaConsola(porTipo, falhados, forcar) {
    const s = this.ctx.storage;
    // os pedidos do ensaio de avarias são simulados: na consola pareceriam pedidos à APL (o
    // `FonteSimulada` do Python também não os regista)
    if (await s.get('ensaio')) return;
    const a = ambiente(this.env);
    const { acumulado, carga } = registoDoObjecto(await s.get('registo_objecto'), porTipo, falhados, Date.now(), a.ORIGEM_RONDA, forcar);
    await s.put('registo_objecto', acumulado);
    if (!carga || !this.env.CHAVE_RONDAS) return;
    try {
      const r = await fetch(`${OBSERVADOR}/ronda`, { method: 'POST', body: JSON.stringify(carga),
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${this.env.CHAVE_RONDAS}`, 'User-Agent': UA },
        signal: AbortSignal.timeout(5000) });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
    } catch (e) {
      await this.anotarErro({ onde: 'Worker: consola', erro: `a contagem dos pedidos das voltas não chegou à consola: ${e?.message ?? e}` });
    }
  }

  /** Uma volta: o contentor de pé (ou um novo), o `exec`, e o que ela deixou no `/estado`. */
  async volta(jogos, primeira) {
    const s = this.ctx.storage, c = this.ctx.container;
    const tarefa = TAREFAS.volta;
    const tecto_s = primeira ? VOLTA_BLOCO_TECTO_S : VOLTA_TECTO_S;
    const inicio = new Date().toISOString();
    await s.put('volta_em_curso', { inicio, objecto: this.arranque, jogos });
    const ultimo = (await s.get('ultimo')) ?? {};
    if (!c.running) {
      if (!primeiraDoBloco(ultimo)) {
        // a meio do bloco o contentor não devia ter parado: fica escrito, e arranca outro
        await this.anotarErro({ onde: 'Worker: volta', erro: 'o contentor não estava a correr a meio do bloco: arrancou um contentor novo (a primeira volta abre o arquivo do R2)' });
      }
      c.start({ image: c.images.base, instance: 'lite', enableInternet: tarefa.internet,
        entrypoint: ['/bin/sh', '-c', `sleep ${tarefa.tecto}`] });
      await c.setInactivityTimeout(tarefa.inactividade);
      this.ctx.waitUntil(c.monitor().catch(() => undefined));
    }
    const env = ambienteDaTarefa(tarefa, this.env, await s.get('ensaio'));
    // a volta do contentor também abre o arquivo a frio (num ensaio de avarias, depois de voltas no
    // objecto): leva a mesma lista que as outras tarefas (ver `lancar`)
    const doObjecto = (await s.get('do_objecto')) ?? [];
    if (doObjecto.length) env.DO_OBJECTO = doObjecto.join(',');
    const automatico = !!(await s.get('automatico'));
    let fim;
    try {
      const proc = await tentar(() => c.exec(tarefa.comando({ jogos, rondas: automatico, tecto_s }, this.env),
        { cwd: '/app/scraper', stdout: 'pipe', stderr: 'pipe', env }));
      const o = await proc.output();
      const texto = (b) => new TextDecoder().decode(b);
      fim = { exitCode: o.exitCode, stdout: texto(o.stdout), stderr: texto(o.stderr) };
    } catch (e) {
      fim = { exitCode: null, stdout: '', stderr: '', erro: String(e?.message ?? e) };
    }
    await s.delete('volta_em_curso');
    const r = resultadoDaVolta(fim, tecto_s);
    // o bloco primeiro: o `progresso` vê nele um reinício do objecto (`reinicioDoObjecto`)
    await s.put('ultimo', blocoDeVoltas((await s.get('ultimo')) ?? {}, r, Date.now(), this.arranque));
    if (r.progresso) await this.progresso(r.progresso);
    if (r.erro) await this.anotarErro({ volta: r.medida?.volta ?? null, ...r.erro });
    if (r.plano) await this.trocarPlano(r.plano);
    if (r.ocupada) {
      const novo = depoisDeOcupada(await s.getAlarm(), Date.now());
      if (novo) await s.setAlarm(novo);
    }
  }

  /** O `cron` de minuto a minuto do DEV: o despertador não se perde (`despertadorPerdido`). */
  async vigiarDespertador() {
    const s = this.ctx.storage;
    const motivo = despertadorPerdido(await s.get('plano'), await s.getAlarm(), await s.get('volta_em_curso'), Date.now());
    if (!motivo) return { estado: 'bem' };
    await s.setAlarm(Date.now() + 1000);
    await this.anotarErro({ onde: 'Worker: vigia do despertador', erro: motivo });
    return { estado: 'acordado', motivo };
  }

  async anotarErro(e) {
    const erros = (await this.ctx.storage.get('erros')) ?? [];
    await this.ctx.storage.put('erros', [...erros, { em: new Date().toISOString(), ...e }].slice(-ERROS_MAX));
  }

  /**
   * **O pulso do contentor, de 30 em 30 s, faça ele o que fizer** (19/12/2026).
   *
   * Um Durable Object sem pedidos é despejado ao fim de 70 a 140 s, e o `waitUntil` e o `monitor()`
   * que o seguram no arranque só valem 15 min (documentação lida a 18/12). Numa corrida de horas,
   * quem o mantinha vivo eram os avisos de cada volta — e a ronda depois dos jogos, que corre dentro
   * do ciclo e leva 2 a 3 min sem avisar ninguém, deixava-o sem pedidos. Medido a 19/12: as 6
   * corridas do ao vivo de sábado, 19/12, morreram **todas ao minuto exacto** em que a ronda depois dos
   * jogos arrancava (o fim de um jogo + 40 min): o objecto foi despejado, o contentor parou com ele,
   * e não houve fim do `exec`, aviso final nem linha no `erros.jsonl`. Até ao relançamento, 12 a 21
   * min depois, ninguém seguia os jogos que ainda decorriam.
   *
   * O pulso vem de um fio à parte no contentor (`contentor._pulsar`), e por isso chega mesmo a meio
   * da ronda. Só guarda a hora: o `/estado` diz quando foi o último sinal de vida.
   */
  async pulso(corpo) {
    const parado_s = Number.isFinite(corpo?.parado_s) ? corpo.parado_s : null;
    const em = new Date().toISOString();
    await this.ctx.storage.put('pulso', { em, parado_s });
    await this.registar(em, { parado_s });
  }

  /** Só no ensaio de avarias: cada volta e cada pulso, para o veredicto medir os buracos. */
  async registar(em, p) {
    if (!(await this.ctx.storage.get('ensaio'))) return;
    const registo = (await this.ctx.storage.get('registo')) ?? [];
    await this.ctx.storage.put('registo', [...registo, linhaDoRegisto(em, p)].slice(-REGISTO_MAX));
  }

  /**
   * **Começa um ensaio de avarias** nesta instância (`ENSAIO_AVARIAS`): apaga o que o anterior
   * deixou, guarda a configuração e planeia os jogos dele. O resto é o despertador de sempre.
   */
  async comecarEnsaio(corpo) {
    if (this.ctx.container.running) return { erro: 'o contentor do ensaio ainda está a correr: /parar primeiro' };
    const config = ensaioValido(corpo);
    // **com as voltas no objecto, os ficheiros soltos que a volta lê** (22/12/2026): a agenda do DEV com
    // os jogos do ensaio marcados para hoje, o `meta.json` e o calendário das provas deles, debaixo do
    // prefixo do ensaio. Lidos do DEV e nunca escritos lá. O arquivo, para o fecho, semeia-o o contentor
    // (`avarias.semear`), como no ensaio de 20/12.
    let semeado = null;
    if (config.no_objecto) {
      if (!this.env.BALDE) return { erro: 'o ensaio com as voltas no objecto precisa da ligação BALDE (só o DEV a tem)' };
      const real = async (k) => (await this.env.BALDE.get(`${PREFIXO_DADOS}/${k}`))?.text() ?? null;
      const agenda = await real('agenda.json');
      const meta = await real('meta.json');
      if (agenda === null || meta === null) return { erro: 'o balde do DEV não tem a agenda ou o meta.json: nada de onde partir' };
      let s;
      try { s = semearAgenda(lerJson(agenda), config); } catch (e) { return { erro: String(e?.message ?? e) }; }
      const destino = `${prefixoDoEnsaio(config)}${PREFIXO_DADOS}/`;
      const tipo = { httpMetadata: { contentType: 'application/json; charset=utf-8' } };
      await this.env.BALDE.put(`${destino}agenda.json`, s.texto, tipo);
      await this.env.BALDE.put(`${destino}meta.json`, meta, tipo);
      for (const c of s.comps) {
        const t = await real(`comp/${c}.json`);
        if (t !== null) await this.env.BALDE.put(`${destino}comp/${c}.json`, semearCalendario(lerJson(t), config), tipo);
      }
      // o site do ensaio passa a servir este ensaio (ver `PONTEIRO_DO_ENSAIO`)
      await this.env.BALDE.put(PONTEIRO_DO_ENSAIO, JSON.stringify(ponteiroDoEnsaio(config)), tipo);
      semeado = { prefixo: destino, jogos: s.marcados, provas: s.comps.length };
    }
    await this.ctx.storage.deleteAll();
    await this.ctx.storage.put('ensaio', config);
    return { ...(await this.planear(config.jogos)), ensaio: config, ...(semeado && { semeado }) };
  }

  /**
   * **As avarias da plataforma**, pedidas pelo `scripts/ensaio_avarias.py` à hora marcada:
   * `destruir` pára o contentor sem dizer nada a ninguém, como a Cloudflare a despejá-lo;
   * `reiniciar` reinicia este objecto, como uma publicação ou uma mudança de máquina a meio.
   */
  async avaria(tipo) {
    const s = this.ctx.storage;
    if (!(await s.get('ensaio'))) return { erro: 'não há ensaio a correr' };
    if (!['destruir', 'perder_alarme', 'reiniciar'].includes(tipo)) return { erro: `avaria desconhecida: ${tipo}` };
    // **o objecto regista cada uma ao recebê-la** (28/12/2026): é o que deixa o veredicto distinguir uma
    // avaria que não chegou cá — o portátil sem rede, a 24/12 — de uma que o ciclo não deixou ver
    await s.put('plataforma', [...((await s.get('plataforma')) ?? []), { tipo, em: new Date().toISOString() }]);
    if (tipo === 'destruir') {
      await this.ctx.container.destroy().catch(() => undefined);
      return { feito: tipo, em: new Date().toISOString() };
    }
    if (tipo === 'perder_alarme') {
      // como um despertador que a plataforma deixou cair: só o `cron` o pode trazer de volta
      await this.ctx.storage.deleteAlarm();
      return { feito: tipo, em: new Date().toISOString() };
    }
    // o `abort` rebenta este pedido também: quem pediu recebe um erro, e isso é o sucesso. O `sync`
    // antes, senão o registo de cima podia perder-se com a instância
    await s.sync?.();
    this.ctx.abort('ensaio de avarias: reinício pedido');
    return { erro: 'o reinício não aconteceu' };
  }

  async relatorioDoEnsaio() {
    const [config, registo, historico, erros, plano, progresso, plataforma] = await Promise.all([
      this.ctx.storage.get('ensaio'), this.ctx.storage.get('registo'), this.ctx.storage.get('historico'),
      this.ctx.storage.get('erros'), this.ctx.storage.get('plano'), this.ctx.storage.get('progresso'),
      this.ctx.storage.get('plataforma')]);
    if (!config) return { erro: 'não há ensaio' };
    return { acabou: !!plano?.acabou, terminados: progresso?.terminados ?? [],
      veredicto: veredictoDoEnsaio({ config, registo, historico, erros, plataforma }), config,
      historico: historico ?? [], erros: erros ?? [], registo: registo ?? [], plataforma: plataforma ?? [] };
  }

  async ultimo() {
    await this.fecharSeMorta();
    const [ultimo, plano, progresso, alarme, automatico, historico, erros, pulso, emCurso, fecho, ultimoFecho] = await Promise.all([
      this.ctx.storage.get('ultimo'), this.ctx.storage.get('plano'),
      this.ctx.storage.get('progresso'), this.ctx.storage.getAlarm(),
      this.ctx.storage.get('automatico'), this.ctx.storage.get('historico'), this.ctx.storage.get('erros'),
      this.ctx.storage.get('pulso'), this.ctx.storage.get('volta_em_curso'),
      this.ctx.storage.get('fecho'), this.ctx.storage.get('ultimo_fecho'),
    ]);
    return { ...(ultimo ?? { estado: 'nunca correu' }), automatico: !!automatico,
      ...(emCurso && { volta_em_curso: emCurso }), contentor_vivo: !!this.ctx.container?.running,
      ...(plano && { plano, progresso, acorda: alarme && new Date(alarme).toISOString() }),
      ...(pulso && { pulso }),
      // o fecho dos jogos (2b.3): o que está a correr ou pendente, e o último que acabou
      ...((fecho?.em_curso || fecho?.provas?.length || ultimoFecho) && { fecho: {
        ...(fecho?.em_curso && { em_curso: { ...fecho.em_curso, inicio: new Date(fecho.em_curso.inicio).toISOString() } }),
        ...(fecho?.provas?.length && { pendentes: fecho.provas }),
        ...(ultimoFecho && { ultimo: ultimoFecho }) } }),
      historico: historico ?? [], erros: erros ?? [] };
  }
}

async function tentar(fn, vezes = 120) {
  for (let i = 1; ; i++) {
    try { return await fn(); }
    catch (e) { if (i >= vezes) throw e; await new Promise((r) => setTimeout(r, 1000)); }
  }
}

/** o `cron` da manhã: 07:00 UTC, 07:00 em Lisboa no Inverno e 08:00 no Verão (ver `manha`) */
const MANHA = '0 7 * * *';
/** o `cron` das 23:30 UTC: a ronda da noite */
const NOITE = '30 23 * * *';

export default {
  async fetch(pedido, env) {
    if (!(await autorizado(pedido.headers.get('Authorization'), env.CHAVE))) {
      return new Response('sem chave\n', { status: 401 });
    }
    const { pathname } = new URL(pedido.url);
    const post = pedido.method === 'POST';
    if (pathname === `/${ENSAIO_AVARIAS}` || pathname.startsWith(`/${ENSAIO_AVARIAS}/`)) {
      return doEnsaio(pedido, env, pathname.slice(ENSAIO_AVARIAS.length + 1) || '/', post);
    }
    const raspador = oRaspador(env);
    if (post && pathname === '/aovivo') {
      let jogos;
      try { jogos = planoValido(await pedido.json()); }
      catch (e) { return Response.json({ erro: String(e?.message ?? e) }, { status: 400 }); }
      return Response.json(await raspador.planear(jogos));
    }
    if (post && pathname === '/aovivo/cancelar') return Response.json(await raspador.cancelar());
    if (post && pathname === '/automatico') {
      const corpo = await pedido.json().catch(() => null);
      if (typeof corpo?.ligado !== 'boolean') {
        return Response.json({ erro: 'corpo: {"ligado": true} ou {"ligado": false}' }, { status: 400 });
      }
      return Response.json(await raspador.automatico(corpo.ligado));
    }
    if (post && pathname === '/pulso') {
      await raspador.pulso(await pedido.json().catch(() => null));
      return new Response(null, { status: 204 });
    }
    if (post && pathname === '/progresso') {
      await raspador.progresso(await pedido.json());
      return new Response(null, { status: 204 });
    }
    const nome = pathname.slice(1);
    // `{"noite": true}` corre a ronda das 23:30 à mão — a que lê a agenda da fonte (17/12/2026).
    // Sem isto ela só corria pelo `cron`, com o automático ligado, e ligá-lo num dia de jogos põe o
    // DEV a seguir os jogos também: ~100 pedidos a mais à APL por jogo, só para testar a noite.
    if (post && nome === 'ronda') {
      const corpo = await pedido.json().catch(() => null);
      return Response.json(await raspador.lancar('ronda', { noite: corpo?.noite === true }));
    }
    if (post && nome === 'ensaio') return Response.json(await raspador.lancar(nome));
    if (pathname === '/estado') return Response.json(await raspador.ultimo());
    return new Response('nada aqui\n', { status: 404 });
  },

  /**
   * O `cron` das 23:30 UTC, a mesma hora do fecho de produção (`RONDAS` do `worker/relogio`). Só
   * faz alguma coisa com o modo automático ligado; desligado, não custa um pedido.
   */
  async scheduled(evento, env, ctx) {
    const r = oRaspador(env);
    if (evento.cron === MANHA) ctx.waitUntil(r.manha());
    else if (evento.cron === NOITE) ctx.waitUntil(r.noite());
    else {
      // o de minuto a minuto, só no DEV (`wrangler.toml`): o despertador das voltas, e o do ensaio
      // de avarias, que é outra instância
      ctx.waitUntil(r.vigiarDespertador());
      ctx.waitUntil(env.RASPADOR.get(env.RASPADOR.jurisdiction('eu').idFromName(ENSAIO_AVARIAS)).vigiarDespertador());
    }
  },
};

/**
 * o único objecto de cada ambiente, na UE: um contentor de cada vez contra a fonte. O de DEV
 * chama-se `dev` desde 03/12/2026, e o nome não muda — mudá-lo era um objecto novo, sem o estado.
 */
/**
 * **As portas do ensaio de avarias** (20/12/2026), todas na instância `ENSAIO_AVARIAS`. Só no DEV:
 * em produção o caminho responde 404, e o `ambienteDaTarefa` recusa na mesma se lá chegasse.
 */
async function doEnsaio(pedido, env, caminho, post) {
  if (ambiente(env).nome === 'producao') return new Response('nada aqui\n', { status: 404 });
  const r = env.RASPADOR.get(env.RASPADOR.jurisdiction('eu').idFromName(ENSAIO_AVARIAS));
  const corpo = post ? await pedido.json().catch(() => null) : null;
  try {
    if (post && caminho === '/comecar') return Response.json(await r.comecarEnsaio(corpo));
    if (post && caminho === '/avaria') return Response.json(await r.avaria(corpo?.tipo));
    if (post && caminho === '/parar') return Response.json(await r.cancelar());
    if (post && caminho === '/progresso') { await r.progresso(corpo ?? {}); return new Response(null, { status: 204 }); }
    if (post && caminho === '/pulso') { await r.pulso(corpo); return new Response(null, { status: 204 }); }
    if (caminho === '/estado') return Response.json(await r.ultimo());
    if (caminho === '/relatorio') return Response.json(await r.relatorioDoEnsaio());
  } catch (e) {
    // o `reiniciar` acaba sempre aqui: o objecto reiniciou a meio do pedido
    return Response.json({ erro: String(e?.message ?? e) }, { status: 500 });
  }
  return new Response('nada aqui\n', { status: 404 });
}

function oRaspador(env) {
  return env.RASPADOR.get(env.RASPADOR.jurisdiction('eu').idFromName(ambiente(env).nome));
}
