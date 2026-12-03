import { DurableObject } from 'cloudflare:workers';
import { autorizado, fimDaCorrida } from './regras.js';

/**
 * Um só objecto, e por isso um só contentor de cada vez: a fonte aguenta um pedido por segundo, e
 * dois raspadores ao mesmo tempo eram o dobro (docs/02, Decisão 7, "Onde corre").
 *
 * **Na jurisdição da UE.** Com a política `durable_object`, a instância corre onde a jurisdição do
 * objecto deixa (documentação dos Containers, lida a 03/12/2026). É inferência de duas páginas, e
 * esta etapa existe também para a provar.
 */
export class Raspador extends DurableObject {
  async ensaiar() {
    const c = this.ctx.container;
    if (c.running) return { estado: 'a correr', ...(await this.ctx.storage.get('ultimo')) };
    const inicio = new Date().toISOString();
    await this.ctx.storage.put('ultimo', { estado: 'a correr', inicio });
    // a internet fica fechada: o ensaio não pede nada a ninguém, e assim nem pode
    await c.start({ image: c.images.base, instance: 'lite', enableInternet: false });
    // o ensaio demora ~2 min na lite; 20 min chegam e não deixam uma instância esquecida
    await c.setInactivityTimeout(20 * 60 * 1000);
    this.ctx.waitUntil(
      c.monitor()
        .then(() => undefined, (e) => e ?? new Error('o contentor falhou sem dizer porquê'))
        .then((erro) => this.ctx.storage.put('ultimo', fimDaCorrida(inicio, new Date().toISOString(), erro)))
    );
    return { estado: 'começou', inicio };
  }

  async ultimo() {
    return (await this.ctx.storage.get('ultimo')) ?? { estado: 'nunca correu' };
  }
}

export default {
  async fetch(pedido, env) {
    if (!(await autorizado(pedido.headers.get('Authorization'), env.CHAVE))) {
      return new Response('sem chave\n', { status: 401 });
    }
    const raspador = env.RASPADOR.get(env.RASPADOR.jurisdiction('eu').idFromName('dev'));
    const { pathname } = new URL(pedido.url);
    if (pathname === '/ensaio' && pedido.method === 'POST') return Response.json(await raspador.ensaiar());
    if (pathname === '/estado') return Response.json(await raspador.ultimo());
    return new Response('nada aqui\n', { status: 404 });
  },
};
