Você deve implementar as features principais de consumo musical do **Ribbit**: a tela de **Descoberta com Swipe** (`view/src/app/features/discover/`) e a gestão de **Playlists Contextuais** (`view/src/app/features/playlists/`), integradas ao sistema de modais compartilhados (`view/src/app/shared/modals.component.*`).

### Arquitetura e Padrões Obrigatórios
- Utilize **Angular 22** com **standalone components**, `ChangeDetectionStrategy.OnPush` (Zoneless), `inject()` para DI e **Signals** (`signal`, `computed`) para todo o estado local.
- Co-loque os arquivos de cada componente (`.ts`, `.html`, `.css`) na pasta da respectiva feature.
- Nos templates HTML, use exclusivamente o novo control flow (`@if`, `@for` com `track`, `@switch`) e evite chamadas de função pesadas ou expressões complexas diretamente no template — extraia tudo para `computed()`.

---

### Como Implementar cada Parte

#### 1. Tela de Descoberta (`DiscoverComponent` + `SongService`)
- **Carregamento do Deck**: No `SongService` (`view/src/app/core/song.service.ts`), encapsule as chamadas HTTP para buscar a próxima faixa/deck de descoberta (`GET /api/descoberta/proxima`), registrar interações (`like`, `dislike`, `superlike`) e desfazer a última interação (`undo`). Mapeie todas as respostas via `api-mappers.ts`.
- **Estado do Card com Signals**: No `DiscoverComponent`, mantenha Signals para `currentTrack`, `isLoading`, `isSubmitting`, `canUndo` e `errorMessage`. Use `computed()` para derivar `hasTrack`, `formattedDuration` e o estado visual dos botões de ação (desabilitando-os durante `isSubmitting` para evitar duplo envio).
- **Interação de Swipe e Preview de Áudio**:
  - Ao carregar uma nova faixa, disponibilize o controle de preview integrado ao `AudioPlayerService` (play/pause sincronizado com o card ativo).
  - Ao clicar em **Curtir**, **Superlike** ou **Pular**, aplique feedback visual imediato (classe de animação/transição via Signal de direção do swipe), envie a requisição ao backend, pause o preview atual e avance para a próxima faixa.
  - Em caso de erro da API (ex.: limite de superlikes ou erro de rede), reverta o estado visual de transição e exiba um alerta via `toast.component` / `ribby-alert.component` usando a mensagem normalizada de `api-error.ts`.
- **Ação de Desfazer (`Undo`)**: Quando `canUndo()` for verdadeiro, permita restaurar a última faixa interagida chamando o endpoint de undo e reposicionando-a no topo do deck sem recarregar a página.

#### 2. Playlists Contextuais (`PlaylistsComponent` + `PlaylistService`)
- **Listagem e Detalhes**: No `PlaylistService` (`view/src/app/core/playlist.service.ts`), gerencie o catálogo de playlists do usuário, criação de deck contextual por parâmetros (nome, duração máxima, gêneros), adição/remoção de faixas e exportação para o Spotify.
- **Fluxo de Criação Contextual via Modal**:
  - Utilize o componente de modais em `view/src/app/shared/modals.component.ts` para coletar os parâmetros da playlist contextual (nome, duração alvo em minutos e filtros de gênero usando `genre-catalog.ts`).
  - Após criar a playlist, exiba o deck de sugestões gerado para que o usuário aprove (`like`/`superlike`) ou descarte faixas até atingir a duração configurada, exibindo uma barra de progresso com `width-percent.directive.ts`.
- **Visualização de Faixas e Exportação**:
  - Ao selecionar uma playlist, carregue suas faixas e duração total acumulada; permita remover faixas individualmente com atualização reativa da lista de Signals.
  - Integre o botão de exportação para o Spotify exibindo feedback claro caso o usuário ainda não tenha vinculado a conta ou caso a exportação seja concluída.

---

### Critérios de Aceite
- Garanta acessibilidade em todos os botões de ação (atributos `aria-label`, navegação por teclado e estados de foco visíveis).
- Valide tipagem estrita e regras de estilo com `npm run typecheck`, `npm run lint` e `npm run format:check`.
