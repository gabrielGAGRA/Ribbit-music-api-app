Implemente o **Console Administrativo** completo em `view/src/app/features/admin/` e as telas de **Planos e Plano Família** em `view/src/app/features/plans/` e `view/src/app/features/family/`, garantindo isolamento de domínio, proteção de rotas e gerenciamento reativo com Signals.

### Diretrizes de Arquitetura
- O módulo administrativo deve ter seu próprio estado (`AdminStateService`), mapeadores (`admin-mappers.ts`), tratamento de erros de domínio (`admin-domain-error.ts`) e guarda de rota (`adminAuthGuard`), sem poluir o estado do ouvinte comum no `RibbitStateService`.
- Todos os componentes devem ser standalone, usar `ChangeDetectionStrategy.OnPush`, `inject()`, Signals e sintaxe `@if`/`@for`.

---

### Como Implementar cada Parte

#### 1. Proteção de Rotas e Shell Administrativo (`features/admin/`)
- **`adminAuthGuard` (`admin-auth.guard.ts`)**: Implemente um `CanActivateFn` e `CanActivateChildFn` que verifique se há sessão administrativa válida no `AdminStateService`; caso contrário, redirecione para `/admin/login` usando `Router.createUrlTree`.
- **`AdminLoginComponent`**: Crie o formulário de login administrativo isolado, tratando credenciais inválidas via `admin-domain-error.ts` e redirecionando para `/admin/dashboard` após autenticação.
- **`AdminShellComponent`**: Estruture o layout persistente com barra lateral de navegação (`RouterLink`, `RouterLinkActive`) para `dashboard`, `users`, `plans` e `moderation`, botão de logout e `<router-outlet />` para as rotas filhas configuradas em `app.routes.ts`.

#### 2. Telas de Governança e Moderação do Admin
- **`AdminDashboardComponent`**: Carregue métricas executivas, relatórios de audiência e logs de auditoria via `AdminStateService`, usando `computed()` para formatar KPIs, totais e estados de carregamento/erro.
- **`AdminUsersComponent`**: Liste usuários e administradores com filtros/busca, permitindo promover usuários a admin, alterar papéis administrativos e registrar novos administradores com atualização otimista ou recarregamento controlado dos Signals.
- **`AdminPlansComponent`**: Exiba e permita editar parâmetros/preços dos planos cadastrados, validando valores numéricos antes do envio.
- **`AdminModerationComponent`**: Liste as reviews sinalizadas/top reviews e faixas bloqueadas; permita bloquear/desbloquear faixas, atualizar flags explícitas/gênero e excluir reviews impróprias com confirmação clara na UI.
- **`admin-mappers.ts`**: Normalize todas as respostas da API administrativa para os tipos definidos em `view/src/app/core/models/admin.model.ts`.

#### 3. Planos e Gestão de Família (`features/plans/` e `features/family/`)
- **`PlanService` (`view/src/app/core/plan.service.ts`)**: Centralize a listagem de planos disponíveis, alteração/assinatura de plano, cancelamento de assinatura e gestão de membros do plano Família.
- **`PlansComponent`**: Apresente os planos lado a lado destacando o plano ativo do usuário (derivado via `computed()` do `RibbitStateService`), limites de perfis e botões contextuais para assinar, fazer upgrade ou cancelar assinatura.
- **`FamilyComponent`**: Permita ao titular do plano Família visualizar os membros vinculados, validar o limite de vagas do plano, adicionar novos membros por e-mail e remover membros existentes com feedback imediato via `toast.component`.

---

### Critérios de Aceite
- Garanta que usuários comuns não consigam acessar nenhuma rota filha de `/admin` sem passar pelo `adminAuthGuard`.
- Valide toda a implementação com `npm run typecheck`, `npm run lint` e `npm run format:check`.
