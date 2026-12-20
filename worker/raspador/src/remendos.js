// **Os remendos do fecho, aplicados pelo objecto** (20/12/2026, passo 2b.3 da Decisão 9 no `docs/02`).
//
// Enquanto o contentor fecha uma prova, o objecto continua a fazer voltas aos jogos que ainda decorrem
// e escreve o calendário dessa prova, a agenda e o `meta.json`. Se o contentor enviasse esses três
// ficheiros, punha por cima o golo que o objecto escreveu entretanto. Por isso devolve só os campos que
// mudou (`contentor.remendos`), e é o objecto — o único que escreve estes ficheiros — que os aplica ao
// que está no balde, entre duas voltas, e os escreve como o Python os escreveria.
//
// **Os remendos guardam-se em texto, e não em objecto.** O armazenamento do objecto copia os valores
// (`structuredClone`), e uma cópia de um `NumeroPy` perde a classe: o `0.0` do `racio` saía escrito
// como `{"texto": "0.0"}`. Em texto, lê-se com o `lerJson` na hora de aplicar.
import { lerJson, pyjson } from '../../ficha/src/pyjson.js';

/** Um remendo em texto, para o armazenamento (ver acima). */
export function remendoEmTexto(remendos) {
  return pyjson(remendos);
}

/**
 * O ficheiro `chave` com o remendo por cima, no formato em que o Python o escreve: a agenda compacta,
 * o resto com `indent=1`. Um campo que já existe fica no sítio; um novo vai para o fim — como num
 * dicionário do Python. Na agenda, o remendo é por jogo (`{"jogos": {"<id>": {...}}}`).
 */
export function aplicarRemendo(chave, texto, remendo) {
  const d = lerJson(texto);
  if (chave === 'agenda.json') {
    for (const j of d.jogos ?? []) {
      const r = remendo.jogos?.[String(j.id)];
      if (r) Object.assign(j, r);
    }
    return pyjson(d);
  }
  Object.assign(d, remendo);
  return pyjson(d, 1);
}

/** Os remendos guardados (em texto, por ordem), juntos por ficheiro: o mais novo ganha, campo a campo. */
export function juntarRemendos(textos) {
  const fora = {};
  for (const t of textos ?? []) {
    for (const [chave, r] of Object.entries(lerJson(t))) {
      if (chave === 'agenda.json') {
        const jogos = { ...(fora[chave]?.jogos ?? {}) };
        for (const [id, campos] of Object.entries(r.jogos ?? {})) jogos[id] = { ...(jogos[id] ?? {}), ...campos };
        fora[chave] = { jogos };
      } else {
        fora[chave] = { ...(fora[chave] ?? {}), ...r };
      }
    }
  }
  return fora;
}
