<p align="center">
  <img src="./public/images/hero_banner.png" alt="AdventurePack v2.0.2 — Official Royal Codex Wiki" width="100%" />
</p>

# AdventurePack v2.0.2 — Royal Codex Wiki

Official documentation and interactive compendium for **AdventurePack v2.0.2** (Minecraft 1.20.1), built with [Astro](https://astro.build/) + [Starlight](https://starlight.astro.build/) and deployed automatically via GitHub Pages.

- **Live Wiki**: https://satteskrokodil.github.io/Adventure-Pack/
- **Official Discord**: https://discord.gg/B2K5RxzT9k

## What's Inside

- **28 curated pages across 8 pillars**: Start Here, Karsheim Sanctuary, Combat & Magic, Gear & Runewords, Dungeons & Realms, Professions & Economy, Companions & Collectibles, and Quests & Server.
- **Interactive Royal Codex tables** backed by extracted v2.0.2 registries (380 quests, 997 skill nodes, 232 uniques, 69 runewords, 311 affixes, 110 spell archetypes, 20 biome dungeons, 361 collectible cards, and more) with live search, filtering, and Pagefind full-text indexing.

## Local Development

```bash
npm ci
npm run dev
```

Build and run the static verification suite locally:

```bash
npm run build
python scripts/verify_dist.py
```

## GitHub Pages Deployment

Deployments run automatically on every push to `master` via `.github/workflows/deploy.yml` — ensure **Settings → Pages → Source** is set to **GitHub Actions**.

> **Note on Repository History**: The legacy 2021 Fabric Adventure Pack repository history is preserved intact in Git log and archived on the [`legacy-fabric-2021`](https://github.com/SattesKrokodil/Adventure-Pack/tree/legacy-fabric-2021) branch.
