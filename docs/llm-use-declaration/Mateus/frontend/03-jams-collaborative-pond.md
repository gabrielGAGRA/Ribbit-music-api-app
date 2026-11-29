Implemente a feature de **Jams Colaborativas** em `view/src/app/features/jams/` (`JamsComponent`, `JamService`) permitindo que usuários criem salas compartilhadas de escuta, entrem por código numérico, adicionem faixas à fila e votem coletivamente no que toca a seguir.

### Diretrizes de Implementação (Angular 22 + Signals + Zoneless)
- Todo o estado da sala ativa deve viver em Signals dentro do `JamService` / `JamsComponent`, garantindo que atualizações periódicas ou decorrentes de ações do usuário reflitam imediatamente na interface com `ChangeDetectionStrategy.OnPush`.
- Injete dependências exclusivamente via `inject()` e mantenha os membros acessados apenas pelo template marcados como `protected readonly`.

---

### Como Construir os Fluxos da Feature

#### 1. Camada de Serviço (`jam.service.ts`)
- Centralize todas as chamadas HTTP relacionadas a Jams:
  - Criar sala (`POST /api/jams`) com nome obrigatório, duração total, limite de superlikes e meta de votos para skip;
  - Entrar em sala existente via código numérico (`POST /api/jams/entrar`);
  - Consultar estado completo da sala (`GET /api/jams/{id}/estado`), retornando fila ordenada por pontuação, faixa em reprodução, código da sala, duração acumulada vs. configurada e contagem de votos de skip;
  - Buscar deck para adicionar faixas (`GET /api/jams/{id}/deck-adicionar`) respeitando a fonte selecionada (minhas playlists, minhas curtidas ou catálogo livre);
  - Registrar interação no deck (`POST /api/jams/{id}/interagir-deck`), votar para pular a faixa atual (`POST /api/jams/{id}/votar-pular`), salvar faixa da fila nas curtidas/playlist (`POST /api/jams/{id}/curtir-fila`) e encerrar a sala como host (`POST /api/jams/{id}/encerrar`).
- Mapeie todos os payloads com funções tipadas em `api-mappers.ts` usando as interfaces de `view/src/app/core/models/jam.model.ts`.

#### 2. Entrada, Criação e Gestão de Estado da Sala (`JamsComponent`)
- **Estado Inicial (Lobby)**: Quando não houver sala ativa (`activeJam() === null`), apresente duas abas ou painéis claros: um formulário para **Entrar com Código** e outro para **Criar Nova Jam**, validando campos obrigatórios antes do envio e exibindo erros inline extraídos por `api-error.ts`.
- **Sincronização da Sala Ativa**:
  - Ao entrar ou criar uma sala, armazene o estado retornado em um Signal (`jamState`) e derive via `computed()`: `isHost`, `currentPlayingTrack`, `orderedQueue`, `skipProgressPercent` e `remainingDuration`.
  - Implemente atualização automática controlada (polling com limpeza automática via `DestroyRef` / `takeUntilDestroyed()`) para manter a fila e os votos sincronizados entre participantes sem vazar timers ao sair da rota.

#### 3. Fila Colaborativa, Votação e Adição de Faixas
- **Fila Ordenada e Controles do Player**:
  - Renderize a fila com `@for (item of orderedQueue(); track item.trackId)` destacando a posição, pontuação acumulada e botões para salvar a faixa nas curtidas/playlists.
  - Exiba o indicador de progresso dos votos para skip usando os dados de `skipVotes` vs. `skipThreshold`, desabilitando o botão após o usuário registrar seu voto na faixa atual.
- **Deck de Adição na Jam**:
  - Permita alternar a fonte de sugestões (curtidas, playlists ou livre) e aprovar faixas com `like` (+1 ponto) ou `superlike` (+2 pontos, respeitando o limite restante da sala mostrado em UI).
  - Quando o host clicar em **Encerrar Jam**, solicite confirmação, chame o endpoint de encerramento, limpe o estado da sala ativa e notifique o usuário via `toast.component`.

---

### Critérios de Qualidade
- Garanta que nenhum `setInterval` ou `Subscription` permaneça ativo após a destruição do `JamsComponent`.
- Valide com `npm run typecheck`, `npm run lint` e `npm run format:check`.
