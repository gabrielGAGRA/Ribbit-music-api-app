Você é o engenheiro frontend responsável por arquitetar e implementar a camada `view/src/app/core/` do projeto **Ribbit**, utilizando **Angular 22**, **TypeScript estrito**, **Zoneless (`ChangeDetectionStrategy.OnPush`)**, **Signals** e injeção de dependências funcional via `inject()`.

### Objetivo
Construir toda a infraestrutura compartilhada da aplicação — gerenciamento de estado global, reprodução de áudio, armazenamento/injeção de token JWT, mapeamento de contratos HTTP e tratamento padronizado de erros — garantindo desacoplamento total entre os componentes de UI e os detalhes de transporte HTTP.

---

### Como Estruturar e Implementar Cada Módulo

#### 1. Modelos de Domínio de UI (`view/src/app/core/models/`)
- Separe os contratos por domínio em arquivos coesos (`auth.model.ts`, `track.model.ts`, `playlist.model.ts`, `jam.model.ts`, `admin.model.ts`, `ui.model.ts`) e reexporte-os em `index.ts`.
- Modele interfaces imutáveis com `readonly` para payloads de resposta e modelos normalizados usados pelos componentes, evitando que formatos crus do backend vazem para os templates.

#### 2. Mapeamento e Tratamento de Erros (`api-mappers.ts` e `api-error.ts`)
- **`api-mappers.ts`**: Implemente funções puras de transformação que convertem DTOs snake_case da API FastAPI para objetos camelCase tipados no frontend, aplicando valores padrão seguros para campos opcionais (ex.: artwork, preview URL, contagem de votos).
- **`api-error.ts`**: Crie um extrator centralizado de `HttpErrorResponse` que:
  1. Inspecione `payload.message` e `payload.error` quando estruturados pelo backend;
  2. Extraia detalhes de validação do FastAPI (`payload.detail` como string ou array de erros com `msg`);
  3. Aplique mensagens de fallback claras por código HTTP (`0` para erro de rede, `401` para sessão expirada, `403` para restrição de plano pago, etc.) retornando um objeto `{ code, message, details? }`.

#### 3. Autenticação, Armazenamento de Sessão e Interceptor (`auth-token.storage.ts`, `auth-session.notifier.ts`, `auth.interceptor.ts`)
- **`auth-token.storage.ts`**: Encapsule leitura, escrita e remoção do token JWT e metadados de sessão no `localStorage`, tratando exceções de acesso (ex.: SSR ou modo privado) sem quebrar a aplicação.
- **`auth-session.notifier.ts`**: Disponibilize um canal reativo para notificar expiração de sessão quando o backend retornar `401`, permitindo que o estado global limpe a sessão e redirecione/exiba o modal de login.
- **`auth.interceptor.ts`**: Implemente um `HttpInterceptorFn` funcional que leia o token via `inject()` do storage, clone a requisição adicionando o header `Authorization: Bearer <token>` apenas quando aplicável, e intercepte erros `401` via `catchError` para acionar o `authSessionNotifier` antes de propagar o erro normalizado.

#### 4. Estado Global Reativo (`ribbit-state.service.ts`)
- Implemente o serviço com `@Injectable({ providedIn: 'root' })` usando `signal()` privados para escrita controlada (`#user`, `#theme`, `#loading`, `#toast`) e `asReadonly()` / `computed()` públicos para leitura nos componentes.
- Nunca exponha `Subject` ou `BehaviorSubject` para estado síncrono de UI; derive propriedades como `isAuthenticated`, `isPremium`, `preferredTheme` e contadores de coleção exclusivamente via `computed()`.
- Utilize `effect()` apenas para sincronizações colaterais inevitáveis (como aplicar atributos/classes de tema no `document.documentElement` quando o Signal de tema mudar).

#### 5. Player de Áudio (`audio-player.service.ts`)
- Gerencie uma instância encapsulada de `HTMLAudioElement` controlada por Signals (`currentTrack`, `isPlaying`, `progress`, `duration`, `queue`).
- Ao trocar de faixa (`playTrack` / `togglePlay`), pause e limpe listeners da faixa anterior antes de iniciar o novo `src` de preview, atualizando o progresso de forma segura para ambiente Zoneless (via Signals atualizados nos eventos `timeupdate`, `ended` e `error`).
- Trate falhas de carregamento/reprodução (ex.: bloqueio de autoplay ou URL expirada) resetando `isPlaying` para `false` e emitindo feedback amigável em vez de deixar o estado travado.

---

### Critérios de Qualidade
- Nenhum componente ou serviço deve usar `constructor` para DI; utilize `inject()` no topo da classe.
- Toda a camada deve passar sem avisos ou erros em `npm run typecheck`, `npm run lint` e `npm run format:check`.
