import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';
import { defineConfig } from 'vite';
import { SvelteKitPWA } from '@vite-pwa/sveltekit';
// A versão vem de um só sítio. Ver `src/lib/versao.ts` para a razão — em resumo: sem isto o
// SvelteKit usa o relógio e cada publicação avisa todos os utilizadores.
import { VERSAO, versaoDaConstrucao } from './src/lib/versao';

/** Com a marca do commit no site de testes, e só o número em produção — ver `versaoDaConstrucao`. */
const CONSTRUCAO = versaoDaConstrucao(VERSAO, process.env.REVISAO_DE_TESTES);

/**
 * Escreve o `/versao.json` que a app lê para saber se uma actualização vale um aviso.
 *
 * **Gerado e não escrito à mão**, a partir da mesma constante que vai no pacote: um ficheiro
 * em `static/` com o número repetido era uma segunda casa para a mesma verdade, e um dia iam
 * discordar — e discordar aqui significa ou avisos a mais para sempre, ou uma app que nunca
 * avisa. Ver `src/lib/actualizacao.ts` para o porquê de isto existir.
 */
function versaoPublicada() {
	return {
		name: 'hoquei-versao-publicada',
		generateBundle() {
			// @ts-expect-error — `this.emitFile` existe no contexto do plugin do Rollup
			this.emitFile({
				type: 'asset',
				fileName: 'versao.json',
				source: JSON.stringify({ versao: CONSTRUCAO }) + '\n'
			});
		}
	};
}

export default defineConfig({
	plugins: [
		versaoPublicada(),
		sveltekit({
			preprocess: vitePreprocess(),
			compilerOptions: {
				runes: ({ filename }) =>
					filename.split(/[/\\]/).includes('node_modules') ? undefined : true
			},
			// NOTA: nesta versão do SvelteKit TODA a configuração vive aqui, dentro do
			// plugin. Um svelte.config.js é ignorado em silêncio — o build corre na mesma
			// e sai com o adapter errado. Por isso este projeto não tem esse ficheiro.
			// Estáticos puros: a PWA e os JSON saem do mesmo projeto Cloudflare Pages,
			// logo não há CORS e o service worker trata dos dois da mesma maneira.
			adapter: adapter({ fallback: 'index.html', precompress: false }),
			/**
			 * **A versão fixa, e não o relógio.** Por omissão o SvelteKit põe aqui
			 * `Date.now()`, e isso entra no pacote do cliente: medido a 10/10/2026, duas
			 * construções do mesmo código davam 17 revisões diferentes no service worker, e
			 * cada revisão diferente faz aparecer o aviso de actualização a quem usa a app.
			 *
			 * Com a versão fixa, duas construções do mesmo código são iguais byte a byte.
			 */
			version: { name: CONSTRUCAO }
		}),
		SvelteKitPWA({
			registerType: 'prompt',
			manifest: {
				// o nome vive em `src/lib/sitio.ts`; aqui não dá para o importar, porque isto
				// corre na configuração do Vite e não na app. O que se partilha é a variável:
				// só o `testes.yml` a define, e é o que separa o site de testes da principal
				name: process.env.VITE_APP_NOME || 'OK4Sticks',
				// doze caracteres é onde o ecrã principal corta, e o nome completo tem treze
				short_name: 'OK4Sticks',
				description: 'Resultados, calendários e classificações de hóquei em patins em Portugal',
				lang: 'pt-PT',
				// **A app instalada abre nos Jogos**, por decisão do dono a 10/10/2026.
				//
				// Abria em O Meu Clube, com um raciocínio que parecia bom: com favoritos
				// mostra-os, e sem eles serve de onboarding em vez de um ecrã vazio. O erro
				// estava na premissa — os Jogos **nunca** são um ecrã vazio. São a lista do
				// dia, que é o que a app faz, e num sábado tem trinta e seis linhas. Quem
				// abre uma app de resultados quer resultados; escolher o clube é uma coisa
				// que se faz uma vez.
				start_url: '/',
				display: 'standalone',
				background_color: '#0f1115',
				// **Igual ao `background_color`, e não o amarelo do ícone.** O `theme_color` foi o
				// amarelo torrado `#c8860d` de 07/10 a 04/11/2026, e o dono viu nesse dia o que ele
				// pinta também: a barra dos gestos do Android, debaixo da nossa barra de baixo,
				// torrada sobre uma página cinzenta (Android 17, Chrome 156).
				//
				// É a única cor do manifesto que a página não reescreve: a barra de cima segue o
				// `<meta name="theme-color">`, que o `tema.svelte.ts` muda com a escolha de tema, e
				// esta não — o Chrome só lê o manifesto ao instalar e ao actualizar a app. Há
				// telemóveis que pintam esta barra com o `theme_color` e outros que a deixam
				// transparente sobre o `background_color` (relatado com Android 17 e Chrome 155
				// num Pixel); **as duas iguais dão o mesmo resultado nos dois caminhos.** Escura
				// porque uma faixa escura debaixo do tema claro é a barra de sempre do Android, e
				// uma clara debaixo do tema escuro acende-se. O iPhone não usa nenhuma das duas:
				// desenha a página por baixo da risca, e o `safe-area-inset-bottom` já trata disso
				theme_color: '#0f1115',
				icons: [
					{ src: '/icones/icone-192.png', sizes: '192x192', type: 'image/png' },
					{ src: '/icones/icone-512.png', sizes: '512x512', type: 'image/png' },
					{ src: '/icones/icone-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' }
				]
			},
			workbox: {
				globPatterns: ['**/*.{js,css,html,png,ico,svg}'],
				// **Os PNG dos escalões não vão para o precache.** São oito, com 4,9 MB, e nada os
				// usa: o `CrachaEscalao` desenha os SVG desde 05/10/2026. Iam na instalação de cada
				// telemóvel — 87% do precache, dez vezes a própria app —, muitas vezes com dados
				// móveis, num pavilhão. Ficam em `static/` como originais do desenho. Apontado pela
				// auditoria externa de 29/11 (T6 em `docs/03-backlog.md`).
				globIgnores: ['**/escaloes/*.png'],
				// **Os caminhos que são Pages Functions têm de chegar ao servidor.** O service
				// worker intercepta **todas** as navegações e responde-lhes com o `index.html`;
				// como o SvelteKit não tem rota para nenhum destes, o que aparece é um ecrã
				// vazio — a aplicação a carregar e a não encontrar nada para desenhar.
				//
				// O `/consola` entrou aqui a 09/10/2026 e custou ao dono abrir um ecrã branco: eu
				// tinha posto o `/contagens` nesta lista quando ele nasceu, e esqueci-me de fazer
				// o mesmo para a consola no dia em que ela passou a ser servida pelo site. **Quem
				// acrescentar uma Function em `web/functions/` acrescenta-a aqui no mesmo
				// commit** — e o teste ao lado recusa quem não o fizer.
				//
				// O `/contar` está aqui por **regra e não por necessidade**: é um `fetch` e não
				// uma navegação, logo a regra de navegação nunca lhe toca. Mas uma lista com
				// excepções é uma lista que se discute a cada entrada nova, e foi uma discussão
				// dessas que deixou o `/consola` de fora. A regra sem excepções é mais barata:
				// **toda a Function está nesta lista.**
				navigateFallbackDenylist: [/^\/contagens/, /^\/consola/, /^\/contar/, /^\/sugerir/],
				// 31 emblemas × 2,3 KB = 70 KB: vale a pena tê-los offline na app instalada
				runtimeCaching: [
					{
						// imutáveis: uma vez em cache nunca mais se vai à rede
						urlPattern: ({ url }) => url.pathname.startsWith('/emblemas/'),
						handler: 'CacheFirst',
						options: { cacheName: 'emblemas', expiration: { maxEntries: 200 } }
					},
					{
						// O que muda durante um jogo vai à rede PRIMEIRO.
						//
						// Estes ficheiros estavam em StaleWhileRevalidate como todos os outros, e
						// com live scores isso é veneno: serve-se a cópia em cache e só depois se
						// busca a nova, por isso o utilizador está **sempre um recarregamento
						// atrasado**. Puxava para recarregar e via o resultado anterior; puxava
						// outra vez e via o certo. Com um jogo a decorrer é inaceitável.
						//
						// 3 segundos de espera pela rede e depois cai na cache: num pavilhão com
						// rede má continua a abrir, só com dados mais velhos — que é o
						// compromisso certo nesta direcção e não na outra.
						//
						// **As classificações, as equipas e o índice de provas entraram aqui a
						// 29/11/2026**, pela mesma razão. Em StaleWhileRevalidate, quem abria a
						// tabela da série ao domingo à noite via a da visita anterior enquanto a
						// lista de Jogos, já em NetworkFirst, mostrava o resultado novo; e numa fase
						// nova a página da equipa só mostrava a competição nova à segunda visita.
						// Apontado pela auditoria externa desse dia (F3 e T7 em docs/03-backlog.md).
						// Os marcadores, o Mérito e o Pré-jogo ficam no StaleWhileRevalidate: mudam
						// com a ronda completa e não com um golo.
						urlPattern: ({ url }) =>
							/^\/v1\/[^/]+\/[^/]+\/(agenda|meta|teams|competitions)\.json$/.test(url.pathname) ||
							/^\/v1\/[^/]+\/[^/]+\/(match|comp)\//.test(url.pathname),
						handler: 'NetworkFirst',
						options: {
							cacheName: 'dados-ao-vivo',
							networkTimeoutSeconds: 3,
							expiration: { maxEntries: 300, maxAgeSeconds: 604800 }
						}
					},
					{
						// o resto muda a cada corrida do cron: servir já o que está em cache e
						// atualizar por trás, para a app abrir instantânea mesmo com 3G mau
						urlPattern: ({ url }) => url.pathname.startsWith('/v1/'),
						handler: 'StaleWhileRevalidate',
						options: { cacheName: 'dados-v1', expiration: { maxEntries: 200, maxAgeSeconds: 604800 } }
					}
				]
			}
		})
	]
});
