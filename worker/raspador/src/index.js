import { DurableObject } from 'cloudflare:workers';
import { TAREFAS, autorizado, fimDoExec } from './regras.js';

/**
 * Um só objecto, e por isso um só contentor de cada vez: a fonte aguenta um pedido por segundo, e
 * dois raspadores ao mesmo tempo eram o dobro (docs/02, Decisão 7, "Onde corre"). O ensaio e a
 * ronda partilham-no, e um não arranca enquanto o outro corre.
 *
 * **Na jurisdição da UE.** Medido a 04/12/2026: a instância arrancou em Milão.
 */
export class Raspador extends DurableObject {
  async lancar(nome) {
    const tarefa = TAREFAS[nome];
    const c = this.ctx.container;
    if (c.running) return { estado: 'a correr', ...(await this.ctx.storage.get('ultimo')) };
    const inicio = new Date().toISOString();
    await this.ctx.storage.put('ultimo', { estado: 'a correr', tarefa: nome, inicio });
    // O contentor arranca a dormir, e a tarefa corre lá dentro por `exec`: é a única forma de a
    // sua linha de medida voltar até aqui (ver `medidaDoEnsaio`). O `sleep` é um tecto — sai
    // sozinho ao fim de 30 min, se tudo o resto falhar. Vai dentro de um `sh -c` porque a
    // documentação não diz se o CMD da imagem se junta ao `entrypoint`; se se juntar, o `sh` ignora-o.
    //
    // **A internet só abre para a ronda**: o ensaio não pede nada a ninguém, e assim nem pode.
    c.start({ image: c.images.base, instance: 'lite', enableInternet: tarefa.internet,
      entrypoint: ['/bin/sh', '-c', 'sleep 1800'] });
    // a instância viveu 9 s no ensaio de 04/12/2026; 20 min não deixam uma esquecida
    await c.setInactivityTimeout(20 * 60 * 1000);
    // um `monitor()` pendente é o que a documentação diz que mantém o objecto vivo enquanto o
    // contentor corre (lida a 03/12/2026); rejeita quando o `destroy` o pára, e isso é o fim normal
    this.ctx.waitUntil(c.monitor().catch(() => undefined));
    this.ctx.waitUntil(this.correr(nome, tarefa, inicio));
    return { estado: 'começou', tarefa: nome, inicio };
  }

  async correr(nome, tarefa, inicio) {
    const c = this.ctx.container;
    let r;
    try {
      // o `exec` recusa um contentor que ainda não arrancou, e o arranque não tem promessa a que
      // se espere; tenta-se de segundo a segundo, até 2 min. Uma recusa do `exec` quer dizer que o
      // processo não começou, e por isso repetir não corre a tarefa duas vezes.
      const p = await tentar(() => c.exec(tarefa.comando,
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
  }

  async ultimo() {
    return (await this.ctx.storage.get('ultimo')) ?? { estado: 'nunca correu' };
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
    const nome = pathname.slice(1);
    if (pedido.method === 'POST' && Object.hasOwn(TAREFAS, nome)) return Response.json(await raspador.lancar(nome));
    if (pathname === '/estado') return Response.json(await raspador.ultimo());
    return new Response('nada aqui\n', { status: 404 });
  },
};
