import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

export default defineConfig({
  site: 'http://localhost:4321',
  integrations: [
    starlight({
      title: 'RAG Workspace',
      description: 'Self-hosted document intelligence platform documentation',
      sidebar: [
        { label: 'Overview', slug: 'index' },
        { label: 'Setup', slug: 'setup' },
        { label: 'Configuration', slug: 'configuration' },
        { label: 'Architecture', slug: 'architecture' },
        { label: 'API Reference', slug: 'api' },
        { label: 'Operations', slug: 'operations' },
        { label: 'Backup & Restore', slug: 'backup-restore' },
        { label: 'Security', slug: 'security' },
      ],
    }),
  ],
});
