Quero que você faça uma auditoria completa de todo o repositório, analisando a arquitetura, o frontend, o backend, o banco de dados e as integrações existentes.

Objetivo

Identificar tudo o que ainda falta implementar, conectar ou configurar no backend em relação às APIs externas e gerar um arquivo TODO.md detalhado com todas as pendências.

1. Análise completa do repositório
Explore toda a estrutura de pastas e arquivos.
Identifique as tecnologias, frameworks e arquitetura utilizados.
Analise controllers, services, routes, repositories, models e configurações.
Identifique endpoints existentes e suas respectivas responsabilidades.
Identifique integrações externas já implementadas.

Não se limite aos arquivos mais óbvios. Siga o fluxo de execução entre frontend, backend, banco de dados e serviços externos.

2. Mapeamento das APIs externas

Identifique:

APIs parcialmente integradas.
APIs mencionadas no código, mas ainda não implementadas.
Funcionalidades que possuem estrutura no frontend, mas não possuem integração real no backend.
Services, métodos ou endpoints com implementações incompletas ou mocks.
Integrações que precisam de autenticação, tokens, webhooks ou configuração de variáveis de ambiente.
Funcionalidades que dependem de serviços externos e ainda não possuem implementação.

3. Identificação de pendências

Para cada pendência encontrada, informe:

Funcionalidade envolvida.
Onde ela está localizada no projeto (arquivos e diretórios).
O que já está implementado.
O que ainda falta implementar.
Qual API ou serviço externo precisa ser conectado.
Quais endpoints, métodos ou serviços precisam ser criados ou ajustados.
Quais configurações e credenciais serão necessárias.
Dependências técnicas e possíveis bloqueios.

Importante: Diferencie problemas comprovados pelo código de sugestões ou necessidades inferidas. Não invente integrações que não tenham evidências no projeto.

4. Geração do TODO.md

Crie um arquivo TODO.md na raiz do repositório.

5. Relatório final

Ao finalizar:

Liste todas as APIs identificadas.
Mostre as integrações concluídas, parciais e pendentes.
Destaque os principais gargalos.
Informe quantas tarefas foram identificadas por prioridade.
Aponte possíveis riscos técnicos e dependências externas.

REGRAS IMPORTANTES
Não altere a implementação existente.
Não crie funcionalidades novas.
Não invente endpoints, APIs ou credenciais.
Não considere uma integração concluída apenas porque existe um arquivo ou service com seu nome.
Verifique se a integração realmente funciona e se está conectada ao fluxo da aplicação.
Não ignore mocks, dados estáticos ou respostas simuladas.
Analise também os arquivos de configuração e .env.example, sem expor valores de segredos.
Evite duplicar tarefas no TODO.md.
Seja específico e técnico, evitando tarefas genéricas como "finalizar integração".
Não marque como concluído algo que não foi efetivamente validado.

O objetivo não é implementar nada agora, mas produzir um diagnóstico técnico completo e confiável do que falta conectar entre o backend e as APIs externas.