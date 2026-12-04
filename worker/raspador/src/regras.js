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
 * O que o ensaio mediu, lido da última linha que ele escreve — um JSON com `pedidos_que_faria`.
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
      if (m && typeof m === 'object' && 'pedidos_que_faria' in m) return m;
    } catch { /* uma linha que não é JSON: segue-se para a anterior */ }
  }
  return null;
}

/** O fim de uma corrida feita com `exec`, com a medida e, se falhou, o fim do que disse. */
export function fimDoExec(inicio, fim, { exitCode, stdout, stderr }) {
  const erro = exitCode === 0 ? undefined : Object.assign(new Error(`saiu com ${exitCode}`), { exitCode });
  const r = { ...fimDaCorrida(inicio, fim, erro), medida: medidaDoEnsaio(stdout) };
  if (erro) r.saida = String(stderr ?? '').slice(-800);
  return r;
}
