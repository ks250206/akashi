import { defineConfig } from 'astro/config'
import starlight from '@astrojs/starlight'
import shiki from './src/grammar.mjs'

export default defineConfig({
  site: 'https://ks250206.github.io',
  base: process.env.SHIKI_BASE || '/',
  trailingSlash: 'always',
  integrations: [
    starlight({
      title: 'Akashi',
      description: '期待する性質を満たさない入力を探し最小反例に縮める Shiki 用プロパティベーステストライブラリ Akashi（証）の公式ガイド',
      locales: { root: { label: '日本語', lang: 'ja' } },
      favicon: '/mark.svg',
      logo: { src: './public/mark.svg', alt: '' },
      social: [{ icon: 'github', label: 'GitHub', href: 'https://github.com/ks250206/akashi' }],
      customCss: ['./src/styles/theme.css'],
      expressiveCode: { shiki: { langs: [shiki] } },
      sidebar: [
        { label: 'ガイド', items: ['guide/start', 'guide/generators', 'guide/shrinking-and-replay'] },
        { label: 'リファレンス', items: ['reference/api'] },
      ],
    }),
  ],
})
