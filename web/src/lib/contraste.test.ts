import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

/**
 * O texto secundário do tema claro tem de passar o WCAG AA (4,5:1) em todas as superfícies.
 *
 * A 29/11/2026 o `--suave` estava a 3,79:1 sobre o fundo, e era nele que estavam as horas dos
 * jogos e a idade dos dados (U3 da auditoria externa). Lê-se o primeiro valor de cada token no
 * `+layout.svelte`, que é o do tema claro; o escuro vem depois, dentro do `prefers-color-scheme`.
 */
const layout = readFileSync(new URL('../routes/+layout.svelte', import.meta.url), 'utf-8');
const token = (nome: string) => {
	const m = new RegExp(`--${nome}:\\s*(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})\\b`).exec(layout);
	if (!m) throw new Error(`token --${nome} não encontrado`);
	// `#fff` é `#ffffff`: o `--cartao` está escrito assim
	return m[1].length === 4 ? `#${[...m[1].slice(1)].map((c) => c + c).join('')}` : m[1];
};
const luminancia = (hex: string) => {
	const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
		.map((x) => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4));
	return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};
const contraste = (a: string, b: string) => {
	const [x, y] = [luminancia(a), luminancia(b)].sort((p, q) => q - p);
	return (x + 0.05) / (y + 0.05);
};

describe('o texto secundário do tema claro lê-se', () => {
	for (const fundo of ['fundo', 'cartao', 'heroi']) {
		it(`--suave sobre --${fundo} passa os 4,5:1`, () => {
			expect(contraste(token('suave'), token(fundo))).toBeGreaterThanOrEqual(4.5);
		});
	}
	it('--suave sobre o --acento-fraco por omissão passa os 4,5:1', () => {
		const m = /--acento-fraco:\s*var\(--cf-claro,\s*(#[0-9a-fA-F]{6})\)/.exec(layout);
		expect(m).not.toBeNull();
		expect(contraste(token('suave'), m![1])).toBeGreaterThanOrEqual(4.5);
	});
});
