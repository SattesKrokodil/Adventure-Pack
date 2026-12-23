// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

export default defineConfig({
  site: 'https://satteskrokodil.github.io',
  base: '/Adventure-Pack',
  integrations: [
    starlight({
      title: 'AdventurePack Wiki',
      description:
        'Official Royal Codex Wiki for AdventurePack v3.0.0 — Handcrafted Medieval Fantasy RPG for Minecraft 1.20.1',
      favicon: '/favicon.svg',
      customCss: ['./src/styles/royal-codex.css'],
      editLink: {
        baseUrl: 'https://github.com/SattesKrokodil/Adventure-Pack/edit/master/',
      },
      social: [
        {
          icon: 'discord',
          label: 'Discord',
          href: 'https://discord.gg/B2K5RxzT9k',
        },
        {
          icon: 'github',
          label: 'GitHub',
          href: 'https://github.com/SattesKrokodil/Adventure-Pack',
        },
      ],
      head: [
        {
          tag: 'script',
          content: `(function(){try{var k='starlight-theme';if(localStorage.getItem(k)===null){localStorage.setItem(k,'dark');document.documentElement.dataset.theme='dark';}}catch(e){}})();`,
        },
        {
          tag: 'link',
          attrs: {
            rel: 'preconnect',
            href: 'https://fonts.googleapis.com',
          },
        },
        {
          tag: 'link',
          attrs: {
            rel: 'preconnect',
            href: 'https://fonts.gstatic.com',
            crossorigin: '',
          },
        },
        {
          tag: 'link',
          attrs: {
            rel: 'stylesheet',
            href: 'https://fonts.googleapis.com/css2?family=Cinzel:wght@500;600;700;800&family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap',
          },
        },
        {
          tag: 'meta',
          attrs: {
            name: 'theme-color',
            content: '#0c0a10',
          },
        },
      ],
      sidebar: [
        {
          label: 'Start Here',
          items: [
            { label: 'Installation', link: '/start-here/installation/' },
            { label: 'Getting Started', link: '/start-here/getting-started/' },
            { label: 'Controls & Hub', link: '/start-here/controls-and-hub/' },
          ],
        },
        {
          label: 'Karsheim Sanctuary',
          items: [
            { label: 'City Overview', link: '/karsheim/overview/' },
            { label: 'NPCs & Merchants', link: '/karsheim/npcs-and-merchants/' },
            { label: 'Hall of Realms', link: '/karsheim/hall-of-realms/' },
          ],
        },
        {
          label: 'Combat & Magic',
          items: [
            { label: 'Tactical Combat', link: '/combat/tactical-combat/' },
            { label: 'Stats & Formulas', link: '/combat/stats-and-formulas/' },
            { label: 'Skill Trees', link: '/combat/skill-trees/' },
            { label: 'Spellforge & Runes', link: '/magic/spellforge-and-runes/' },
            { label: 'Spells & Support Gems', link: '/magic/spells-and-gems/' },
          ],
        },
        {
          label: 'Gear & Runewords',
          items: [
            { label: 'Tiers & Gear Sets', link: '/gear/tiers-and-sets/' },
            { label: 'Uniques & Mob Armor', link: '/gear/uniques-and-mob-armor/' },
            { label: 'Affixes, Sockets & Runewords', link: '/gear/affixes-sockets-runewords/' },
          ],
        },
        {
          label: 'Dungeons & Realms',
          items: [
            { label: 'Biome Dungeons', link: '/dungeons/biome-dungeons/' },
            { label: 'Ptericlea', link: '/dungeons/ptericlea/' },
            { label: 'Jumping Puzzles & Trials', link: '/dungeons/jumping-puzzles/' },
            { label: 'World & Seasons', link: '/realms/world-and-seasons/' },
            { label: 'The Wyrd', link: '/realms/the-wyrd/' },
            { label: 'Mob Bestiary & Drops', link: '/realms/mob-drops/' },
          ],
        },
        {
          label: 'Professions & Economy',
          items: [
            { label: 'Overview & Supply Web', link: '/professions/overview-and-supply-web/' },
            { label: 'Minigames & Workshops', link: '/professions/minigames/' },
            { label: 'Discoverable Blueprints', link: '/professions/discoverable-blueprints/' },
          ],
        },
        {
          label: 'Companions & Collectibles',
          items: [
            { label: 'Mounts', link: '/companions/mounts/' },
            { label: 'Familiars', link: '/companions/familiars/' },
            { label: 'Cards, Backpacks & Titles', link: '/companions/cards-backpacks-titles/' },
          ],
        },
        {
          label: 'Quests & Server',
          items: [
            { label: 'Quest Codex', link: '/quests/codex/' },
            { label: 'Multiplayer & FAQ', link: '/server/multiplayer-and-faq/' },
          ],
        },
      ],
    }),
  ],
});
