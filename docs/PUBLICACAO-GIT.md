# Publicação GitHub e estratégia de versões

## Objetivo

Criar um repositório privado de Homelab e versionar documentação e fontes verificadas. Repositório privado reduz exposição, mas não torna seguro publicar credenciais nem backups brutos.

A origem oficial Ansible é /opt/ansible; a origem do servidor CommandN1 é /opt/commandn1/app/server.py. Não presumir que a cópia Docker/CommandN1 Git, a árvore de desenvolvimento e a árvore oficial têm o mesmo conteúdo.

## 1. Preparação

- Verificar se já existe um repositório local de exportação.
- Repositório GitHub de destino: `JoaoXavier-AnalystM/Homelab-Arq`, criado vazio. Confirmar visibilidade privada antes do primeiro push.
- Confirmar conta, URL remota e branch antes do primeiro push.
- Não inicializar simultaneamente com README remoto quando já existe um histórico local a ser enviado.
- Configurar autenticação no ambiente autorizado por SSH ou GitHub CLI. Não incluir PAT na URL remota nem em arquivos de configuração versionados.

## 2. Escopo de exportação inicial

| Componente | Incluir após revisão | Evitar |
|---|---|---|
| Documentação | README, changelog, runbooks, decisões e backlog | Capturas com dados pessoais, tokens, domínios sensíveis |
| Ansible | Playbooks oficiais sanitizados; exemplos de inventário e overrides | Inventário real com credenciais, arquivos Vault sem política definida, .bak, chaves privadas |
| Semaphore | Manifesto de templates sem segredos, modos e inventários lógicos | Banco SQLite/PostgreSQL, tokens, dumps de configurações ou grupos de variáveis reais |
| CommandN1 | Fonte sanitizada, dependências declaradas, exemplos de instalação e configuração | venv, .env reais, certificados, systemd drop-ins reais com credenciais, publicações e backups |
| Git | Changelog e commits correspondentes às alterações verificadas | Histórico reconstruído com datas falsas ou versões não comprovadas |

## 3. Sequência sugerida de commits

1. `docs: documentar baseline homologada do homelab`
2. `chore: adicionar politica de exclusao de segredos e guias de configuracao`
3. `feat(ansible): versionar inventarios de exemplo e update-os validado`
4. `feat(ansible): versionar instalacao e validacao patchmon`
5. `feat(ansible): versionar agent2 com validacao e overrides`
6. `feat(semaphore): documentar manifesto dos templates`
7. `feat(commandn1): importar snapshots historicos verificados` — separar um commit por versão efetivamente recuperada.
8. `feat(commandn1): publicar baseline v1.9.0 homologada`

A ordem pode ser ajustada à árvore real. Somente adicionar tags de versão depois de verificar que o commit representa aquela versão. Não retroagir datas dos commits para simular um histórico.

## 4. Reconstrução do histórico CommandN1

Existem backups nomeados de versões anteriores. Procedimento:

1. Localizar arquivos fonte e backups em ambiente privado.
2. Extrair a versão declarada na função health ou no identificador de release.
3. Comparar conteúdo e hash, removendo duplicatas.
4. Confirmar a sequência de mudanças por diff e histórico real quando existente.
5. Examinar cada snapshot quanto a segredos e dados internos antes de importar.
6. Criar commits separados e registrar explicitamente o que foi recuperado e o que não foi possível comprovar.
7. Comparar a última versão com a fonte ativa v1.9.0.

O nome de um arquivo .bak pode descrever a versão anterior ou a etapa de migração; não é evidência suficiente para associar uma tag.

## 5. Revisão de segurança antes do push

- Observar `git status --short` e `git diff --cached --stat`.
- Revisar `git diff --cached` localmente com acesso autorizado, sem colar dados sensíveis em chats ou tickets.
- Inspecionar todos os arquivos candidatos, incluindo históricos anteriores.
- Excluir segredos por allowlist de caminhos e revisão do conteúdo; .gitignore não impede vazamento de segredos já rastreados.
- Usar scanner de segredos apropriado quando disponível e resolver todos os achados, inclusive falso positivo revisado.
- Não utilizar `git add .` sobre a árvore de produção, backups ou diretórios com credenciais antes da revisão.
- Se uma credencial já estiver em histórico Git remoto, removê-la do arquivo atual não basta; revogar/rotacionar e avaliar saneamento do histórico com procedimento próprio.

## 6. Publicação

Após a confirmação do repositório e da lista de arquivos autorizados:

- Criar ou selecionar a branch principal.
- Confirmar que a URL remota aponta para o repositório privado correto.
- Efetuar commits separados.
- Enviar somente a branch e tags explicitamente revisadas; não usar push --force.
- Verificar o conteúdo e a visibilidade do repositório no GitHub.

Esta documentação não executa commits nem push. A publicação de código dependerá da inspeção dos arquivos reais no servidor e da autenticação Git disponível.
