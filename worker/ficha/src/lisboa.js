// **O relógio de Lisboa** — tirado do `volta.js` a 22/12/2026, sem mudar uma linha, para quem precisa
// dele sem trazer o leitor da ficha (e o `parse5` com ele): o ensaio de avarias do Worker
// (`worker/raspador/src/ensaio.js`), cujos testes correm no CI antes do `npm ci` deste pacote.

/**
 * O dia, a hora e os minutos desde a meia-noite em Lisboa, de um instante. Os jogos estão marcados
 * em hora de Lisboa, e o Python compara instantes (`datetime.combine(hoje, hora, LISBOA)`); aqui
 * compara-se em minutos do mesmo dia, o que dá o mesmo excepto na noite em que a hora muda — e a
 * essa hora não há jogos.
 */
export function emLisboa(ms) {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Europe/Lisbon', year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
  }).formatToParts(new Date(ms)).map((x) => [x.type, x.value]));
  return {
    dia: `${p.year}-${p.month}-${p.day}`,
    hm: `${p.hour}:${p.minute}`,
    minutos: Number(p.hour) * 60 + Number(p.minute) + Number(p.second) / 60 + (ms % 1000) / 60000,
  };
}
