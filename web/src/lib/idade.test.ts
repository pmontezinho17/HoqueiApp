import { describe, expect, it } from 'vitest';
import { instanteDeLisboa } from './dia';
import { idadeDosDados } from './idade';

const em = (data: string, hora: string) => instanteDeLisboa(data, hora);
const iso = (t: number) => new Date(t).toISOString();

describe('a idade dos dados no cabeçalho', () => {
	it('diz de quê, e em minutos na primeira hora', () => {
		const agora = em('2026-11-29', '19:00');
		expect(idadeDosDados(iso(agora - 20_000), [], agora).rotulo).toBe('dados de agora');
		expect(idadeDosDados(iso(agora - 12 * 60_000), [], agora).rotulo).toBe('dados há 12 min');
		expect(idadeDosDados(iso(agora - 6 * 3600_000), [], agora).rotulo).toBe('dados há 6 h');
		expect(idadeDosDados(iso(agora - 3 * 86400_000), [], agora).frase).toBe('Últimos dados novos há 3 dias.');
	});

	it('fica atrasada quando um jogo já devia ter resultado e os dados são de antes dele', () => {
		const agenda = [{ data: '2026-11-29', hora: '15:00' }];
		const antes = iso(em('2026-11-29', '14:00'));
		const depois = iso(em('2026-11-29', '15:01'));
		expect(idadeDosDados(antes, agenda, em('2026-11-29', '18:01')).atrasado).toBe(true);
		expect(idadeDosDados(depois, agenda, em('2026-11-29', '18:01')).atrasado).toBe(false);
		// ainda dentro das três horas: o jogo pode estar a decorrer, ninguém está em falta
		expect(idadeDosDados(antes, agenda, em('2026-11-29', '17:00')).atrasado).toBe(false);
	});

	it('a paragem do Natal não acende o aviso: 18 dias sem jogos, dados do último', () => {
		const agenda = [{ data: '2026-12-21', hora: '17:00' }, { data: '2027-01-09', hora: '15:00' }];
		const gerado = iso(em('2026-12-21', '19:10'));
		const r = idadeDosDados(gerado, agenda, em('2027-01-01', '12:00'));
		expect(r.atrasado).toBe(false);
		expect(r.rotulo).toBe('dados há 11 dias');
	});

	it('a hora provisória 00:00 não conta como hora de jogo', () => {
		const agenda = [{ data: '2026-11-29', hora: '00:00' }];
		const gerado = iso(em('2026-11-28', '23:00'));
		expect(idadeDosDados(gerado, agenda, em('2026-11-29', '09:00')).atrasado).toBe(false);
	});

	it('um carimbo ilegível não rebenta o cabeçalho', () => {
		expect(idadeDosDados('x', [], Date.now())).toEqual({ rotulo: '', frase: '', atrasado: false });
	});
});
