Implemente as features de **Exploração & Comunidade** (`view/src/app/features/explore/`), **Autenticação** (`view/src/app/features/auth/`) e **Perfil, Coleções, Dashboard e Configurações** (`view/src/app/features/profile/`, `view/src/app/features/dashboard/`, `view/src/app/features/settings/`), conectando-as às rotas definidas em `view/src/app/app.routes.ts`.

### Diretrizes Técnicas
- Siga estritamente **Angular 22** (standalone, `OnPush` Zoneless, Signals, `inject()`, `@if`/`@for`).
- Utilize `ProfileApiService` e `AuthApiService` para isolar chamadas HTTP e `ExploreFilterStateService` para compartilhar filtros avançados entre a tela `ExploreComponent` e o modal de filtros.

---

### Como Implementar cada Módulo

#### 1. Autenticação e Integração OAuth (`features/auth/`)
- **`AuthApiService` e `GoogleIdentityService`**: Implemente login com e-mail/senha, cadastro de usuário (validando data de nascimento e formato de e-mail no formulário antes do envio) e fluxo de login com Google Identity.
- **`AuthComponent`**: Controle o modo ativo (`login` vs. `register`) com um Signal; ao autenticar com sucesso, persista o token via `auth-token.storage.ts`, hidrate o `RibbitStateService` e feche o fluxo/redirecione mantendo feedback claro em caso de erro `401`/`409`/`422`.

#### 2. Busca, Filtros Estendidos e Reviews da Comunidade (`features/explore/`)
- **`ExploreFilterStateService`**: Mantenha Signals globais para `album`, `country`, `minDuration` e `maxDuration`, além de um método `clear()` para resetar todos os filtros de forma atômica.
- **`ExploreComponent`**:
  - Implemente a barra de busca com **debounce de 500ms** (usando `rxJS` `debounceTime` + `distinctUntilChanged` ou controle reativo com limpeza via `DestroyRef`) para evitar chamadas excessivas durante a digitação.
  - Derive via `computed()` se há filtros avançados ativos no `ExploreFilterStateService` para exibir badge indicador na UI e combinar os parâmetros na busca do catálogo.
  - Exiba o **feed de top reviews da comunidade**, permita curtir comentários (`POST /api/reviews/{id}/like`), abrir os detalhes de uma faixa para publicar/excluir a própria review e salvar faixas encontradas diretamente nas curtidas ou playlists.

#### 3. Perfil, Coleções Reutilizáveis, Dashboard e Configurações
- **`CollectionComponent` (Rotas `/likes`, `/loved`, `/rejected`)**:
  - Leia o parâmetro `data['kind']` da rota (`'like' | 'love' | 'reject'`) via `ActivatedRoute` para reutilizar o mesmo componente nas três visões, adaptando título, estado vazio e ações disponíveis (ex.: permitir reclassificar uma interação para usuários Premium).
- **`ProfileComponent` e `DashboardComponent`**:
  - Exiba resumo cadastral, plano atual, últimas interações e estatísticas do usuário (gêneros favoritos, total de playlists e métricas do `DashboardService`), atualizando o formulário de edição de perfil sem recarregar a página.
- **`SettingsComponent` (Rotas `/settings` e `/callback`)**:
  - Gerencie preferências de tema (claro/escuro sincronizado com `RibbitStateService`), gêneros favoritos/bloqueados, vinculação/desvinculação da conta Spotify (tratando o retorno de callback OAuth em `/callback` com validação de origem via `spotify-oauth-origin.ts`) e fluxo seguro de exclusão de conta com confirmação explícita.

---

### Critérios de Aceite
- Evite duplicação de lógica entre `/likes`, `/loved` e `/rejected` parametrizando o `CollectionComponent`.
- Valide com `npm run typecheck`, `npm run lint` e `npm run format:check`.
