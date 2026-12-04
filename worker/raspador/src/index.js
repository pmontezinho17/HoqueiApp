import { DurableObject } from 'cloudflare:workers';
import { PULSO_MS, TAREFAS, autorizado, decidir, fimDoExec, planoValido } from './regras.js';

/**
 * Um só objecto, e por isso um só contentor de cada vez: a fonte aguenta um pedido por segundo, e
 * dois raspadores ao mesmo tempo eram o dobro (docs/02, Decisão 7, "Onde corre"). O ensaio, a
 * ronda e o ao vivo partilham-no, e um não arranca enquanto outro corre.
 *
 * **Na jurisdição da UE.** Medido a 04/12/2026: a instância arrancou em Milão.
 */
export class Raspador extends DurableObject {
  async lancar(nome, opcoes = {}) {
    const tarefa = TAREFAS[nome];
    const c = this.ctx.container;
    if (c.running) return { estado: 'a correr', ...(await this.ctx.storage.get('ultimo')) };
    const inicio = new Date().toISOString();
    await this.ctx.storage.put('ultimo', { estado: 'a correr', tarefa: nome, inicio });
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
    this.ctx.waitUntil(this.correr(nome, tarefa, opcoes, inicio));
    return { estado: 'começou', tarefa: nome, inicio };
  }

  async correr(nome, tarefa, opcoes, inicio) {
    const c = this.ctx.container;
    let r;
    try {
      // o `exec` recusa um contentor que ainda não arrancou, e o arranque não tem promessa a que
      // se espere; tenta-se de segundo a segundo, até 2 min. Uma recusa do `exec` quer dizer que o
      // processo não começou, e por isso repetir não corre a tarefa duas vezes.
      const p = await tentar(() => c.exec(tarefa.comando(opcoes),
        { cwd: '/app/scraper', stdout: 'pipe', stderr: 'pipe', env: tarefa.ambiente(this.env) }));
      const o = await p.output();
      const texto = (b) => new TextDecoder().decode(b);
      r = fimDoExec(inicio, new Date().toISOString(),
        { exitCode: o.exitCode, stdout: texto(o.stdout), stderr: texto(o.stderr) });
    } catch (e) {
      r = { ...fimDoExec(inicio, new Date().toISOString(), { exitCode: null, stdout: '', stderr: '' }),
        erro: String(e?.message ?? e) };
    }
    await this.ctx.storage.put('ultimo', { ...r, tarefa: nome });
    // acabada a tarefa, não há razão para pagar mais um segundo de contentor
    await c.destroy().catch(() => undefined);
    // e o despertador decide já o que vem a seguir, em vez de esperar pelo pulso
    if (nome === 'aovivo') await this.ctx.storage.setAlarm(Date.now() + 5000);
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

  async progresso(p) {
    await this.ctx.storage.put('progresso', { ...p, em: new Date().toISOString() });
  }

  /**
   * **O despertador da Cloudflare**, o primeiro passo do que a fase 4 faz em grande: é ele, e não
   * a GitHub, que decide quando o contentor trabalha. Acorda de 10 em 10 min enquanto o
   * contentor corre, e 30 min antes do próximo jogo quando não corre.
   */
  async alarm() {
    const plano = await this.ctx.storage.get('plano');
    if (!plano) return;
    const c = this.ctx.container;
    const prog = (await this.ctx.storage.get('progresso')) ?? {};
    if (c.running) {
      // Se o objecto tiver sido despejado a meio, ninguém recebeu o fim do `exec` e o contentor
      // ficou a dormir no `sleep`: o aviso final da tarefa diz que ela acabou, e pára-se aqui.
      const corrida = (await this.ctx.storage.get('ultimo')) ?? {};
      if (prog.fim && prog.em > (corrida.inicio ?? '')) {
        await c.destroy().catch(() => undefined);
      } else {
        await this.ctx.storage.setAlarm(Date.now() + PULSO_MS);
        return;
      }
    }
    const d = decidir(plano.jogos, prog.terminados, Date.now());
    // **Dez minutos entre duas corridas, no mínimo.** Um contentor que saia logo — sem arquivo no
    // balde, um erro no arranque, um jogo adiado que a ronda já não segue — seria relançado de 5
    // em 5 s pelo aviso do fim, a noite inteira. Ninguém pede nada à fonte nesse ciclo, mas cada
    // arranque é uma instância.
    const ultimo = (await this.ctx.storage.get('ultimo')) ?? {};
    const pausa = ultimo.tarefa === 'aovivo' && ultimo.fim ? Date.parse(ultimo.fim) + PULSO_MS : 0;
    if (d.lancar && Date.now() < pausa) {
      await this.ctx.storage.setAlarm(pausa);
      return;
    }
    if (d.lancar) await this.lancar('aovivo', { jogos: d.lancar });
    if (d.acordar) await this.ctx.storage.setAlarm(d.acordar);
    else await this.ctx.storage.put('plano', { ...plano, acabou: new Date().toISOString() });
  }

  async ultimo() {
    const [ultimo, plano, progresso, alarme] = await Promise.all([
      this.ctx.storage.get('ultimo'), this.ctx.storage.get('plano'),
      this.ctx.storage.get('progresso'), this.ctx.storage.getAlarm(),
    ]);
    return { ...(ultimo ?? { estado: 'nunca correu' }),
      ...(plano && { plano, progresso, acorda: alarme && new Date(alarme).toISOString() }) };
  }
}

async function tentar(fn, vezes = 120) {
  for (let i = 1; ; i++) {
    try { return await fn(); }
    catch (e) { if (i >= vezes) throw e; await new Promise((r) => setTimeout(r, 1000)); }
  }
}

export default {
  async fetch(pedido, env) {
    if (!(await autorizado(pedido.headers.get('Authorization'), env.CHAVE))) {
      return new Response('sem chave\n', { status: 401 });
    }
    const raspador = env.RASPADOR.get(env.RASPADOR.jurisdiction('eu').idFromName('dev'));
    const { pathname } = new URL(pedido.url);
    const post = pedido.method === 'POST';
    if (post && pathname === '/aovivo') {
      let jogos;
      try { jogos = planoValido(await pedido.json()); }
      catch (e) { return Response.json({ erro: String(e?.message ?? e) }, { status: 400 }); }
      return Response.json(await raspador.planear(jogos));
    }
    if (post && pathname === '/aovivo/cancelar') return Response.json(await raspador.cancelar());
    if (post && pathname === '/progresso') {
      await raspador.progresso(await pedido.json());
      return new Response(null, { status: 204 });
    }
    const nome = pathname.slice(1);
    if (post && (nome === 'ensaio' || nome === 'ronda')) return Response.json(await raspador.lancar(nome));
    if (pathname === '/estado') return Response.json(await raspador.ultimo());
    return new Response('nada aqui\n', { status: 404 });
  },
};
