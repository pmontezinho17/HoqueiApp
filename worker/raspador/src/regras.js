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
