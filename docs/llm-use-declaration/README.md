Uma primeira declaração: a parte Python desse repositório foi construído em cima do [repositório modelo hexagonal](https://github.com/gabrielGAGRA/repositorio-modelo).

Foi utilizada IA para agilizar a criação do repositório modelo, sendo que boa parte dele consiste em melhorar o uso de IA agêntica com algumas técnicas de exploração de instruções.   
Porém, as boas práticas de engenharia (regras de software e linting) vieram principalmente do https://github.com/google/styleguide/blob/gh-pages/pyguide.md e do PEP8.

Similarmente, Angular e Typescript utilizaram muitas regras dos Style Guide da Google, disponbilizados Open Source para uso.  
Registramos aqui, como forma de créditos.



---

## Índice de Prompts por Integrante

### Gabriel

| Prompt | Caminho | Modelo utilizado |
| :--- | :--- | :--- |
| Admin Stats e Track Ratings | [admin-stats-and-track-ratings.md](./Gabriel/adminStats-trackRating/admin-stats-and-track-ratings.md) | Gemini Orchestrator Neon |
| Unificação de Agents e Progressive Disclosure | [unify-agents-progressive-disclosure.md](./Gabriel/agents-folder/unify-agents-progressive-disclosure.md) | Gemini 4 Neon (High) |
| Comentários de Code Review — Camadas de Arquitetura | [architecture-layers-review-comments.md](./Gabriel/code-reviews/architecture-layers-review-comments.md) | Claude Sonnet 5.5 (High) |
| Review de Estrutura e Imports do Backend | [backend-structure-and-imports-review.md](./Gabriel/code-reviews/backend-structure-and-imports-review.md) | Gemini 3.8 Flash (Medium) |
| Sincronização SQLite/GCS e Correções de Camada | [sqlite-gcs-sync-and-layer-fixes.md](./Gabriel/firestore-sqlite/sqlite-gcs-sync-and-layer-fixes.md) | Gemini 4 Hydrogen (High) |
| Auditoria de Desvios do Linter Angular | [angular-linter-deviations-audit.md](./Gabriel/linter-angular-ts/angular-linter-deviations-audit.md) | Gemini 4 Neon (Medium) |
| Recomendações do Guia de Estilo Angular Moderno | [modern-angular-style-guide-recommendations.md](./Gabriel/linter-angular-ts/modern-angular-style-guide-recommendations.md) | Claude Sonnet 5.5 (Medium) |
| Regras TypeScript e Automação com ESLint | [typescript-rules-and-eslint-automation.md](./Gabriel/linter-angular-ts/typescript-rules-and-eslint-automation.md) | Claude Sonnet 5.5 (Medium) |
| Atualizações do Google Python Style Guide | [google-python-style-guide-updates.md](./Gabriel/linter-python/google-python-style-guide-updates.md) | Gemini 3.8 Flash (Medium) |
| Resolução de Conflitos nas Regras Python | [python-rules-conflict-resolution.md](./Gabriel/linter-python/python-rules-conflict-resolution.md) | Gemini 4 Argon (Medium) |
| Plano de Migração dos Modelos de Domínio para Inglês | [domain-models-english-migration-plan.md](./Gabriel/migration-to-english/domain-models-english-migration-plan.md) | Gemini 3.8 Flash (Medium) |
| Migração para Inglês e Adapters SQLite | [english-migration-and-sqlite-adapters.md](./Gabriel/migration-to-english/english-migration-and-sqlite-adapters.md) | Gemini 3.8 Flash (High) |
| Estrutura Monorepo `app/` e `view/` | [app-view-monorepo-structure.md](./Gabriel/refact/app-view-monorepo-structure.md) | Gemini 3.7 Flash (Medium) |
| Revisão de Arquitetura Backend e Telemetria | [backend-architecture-and-telemetry-review.md](./Gabriel/refact/backend-architecture-and-telemetry-review.md) | Gemini 4 Neon (High) |
| Refatoração Inicial — Visão Geral | [refactor.initial.md](./Gabriel/refact/initial/refactor.initial.md) | Gemini 4 Argon  |
| Refatoração Inicial — Camada Application | [application.md](./Gabriel/refact/initial/layers/application.md) | Gemini 4 Argon  |
| Refatoração Inicial — Camada Domain | [domain.md](./Gabriel/refact/initial/layers/domain.md) | Gemini 4 Argon  |
| Refatoração Inicial — Camada Infrastructure | [infrastructure.md](./Gabriel/refact/initial/layers/infrastructure.md) | Gemini 4 Argon  |
| Refatoração Inicial — Camada Presentation | [presentation.md](./Gabriel/refact/initial/layers/presentation.md) | Gemini 4 Argon  |
| Auditoria da Estrutura do Repositório e `view/` | [repo-structure-and-view-audit.md](./Gabriel/refact/repo-structure-and-view-audit.md) | Gemini 4 Neon (High) |
| Requisitos do Projeto e Correções de Contribuições | [project-requirements-and-contributions-fixes.md](./Gabriel/requisitos-projeto/project-requirements-and-contributions-fixes.md) | Gemini 4 Neon (High) |

### Carol

| Prompt | Caminho | Modelo utilizado |
| :--- | :--- | :--- |
| Format Check | [format_check.md](./Carol/format_check.md) | Sonnet 5.5 |
| Prompt Inicial | [prompt_inicial.md](./Carol/prompt_inicial.md) | GPT 6 Luna |
| TODO.md | [todo_prompt.md](./Carol/todo_prompt.md) | Sonnet 5.5 |

### Fernando

| Prompt | Caminho | Modelo utilizado |
| :--- | :--- | :--- |
| GCS Delta Tables and Compaction | [gcs-delta-tables-and-compaction.md](./Fernando/database-update-over-time/gcs-delta-tables-and-compaction.md) | Gemini 3.8 Flash |
| Firestore Shared Cloud State | [firestore-shared-cloud-state.md](./Fernando/firestore/firestore-shared-cloud-state.md) | Gemini 4 Hydrogen |
| Weighted Random Genre Recommendations | [weighted-random-genre-recommendations.md](./Fernando/recommendation-algorithm/weighted-random-genre-recommendations.md) | Gemini 4 Neon |
| Spotify Premium and Pond Integration | [spotify-premium-and-pond-integration.md](./Fernando/spotify-premium/spotify-premium-and-pond-integration.md) | Gemini 3.8 Flash |
| iTunes Audio Previews and Artwork | [itunes-audio-previews-and-artwork.md](./Fernando/track-previews-folders/itunes-audio-previews-and-artwork.md) | Gemini 4 Hydrogen |
| Spotify Fallback Track Search | [spotify-fallback-track-search.md](./Fernando/track-search/spotify-fallback-track-search.md) | Gemini 4 Argon |

### Mateus

| Prompt | Caminho | Modelo utilizado |
| :--- | :--- | :--- |
| Camada Core: Estado Global, Áudio e Interceptor JWT | [01-core-state-audio-and-auth-interceptor.md](./Mateus/frontend/01-core-state-audio-and-auth-interceptor.md) | Gemini 4 Hydrogen |
| Descoberta com Swipe e Playlists Contextuais | [02-discover-swipe-and-playlists.md](./Mateus/frontend/02-discover-swipe-and-playlists.md) | Gemini 4 Neon |
| Jams Colaborativas (Pond) | [03-jams-collaborative-pond.md](./Mateus/frontend/03-jams-collaborative-pond.md) | Gemini 4 Hydrogen |
| Busca, Reviews da Comunidade, Perfil e Coleções | [04-explore-reviews-and-profile-collections.md](./Mateus/frontend/04-explore-reviews-and-profile-collections.md) | Gemini 3.8 Flash |
| Console Administrativo, Planos e Família | [05-admin-console-plans-and-family.md](./Mateus/frontend/05-admin-console-plans-and-family.md) | Gemini 4 Neon |
