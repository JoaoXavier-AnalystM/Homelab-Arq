# Runbook operacional

> Executar no servidor de automação autorizado, a partir de `/opt/ansible`. Os comandos abaixo são de inspeção ou validação, salvo indicação expressa. Não executar testes de aplicação em todos os hosts sem janela e autorização.

## 1. Inventário e conectividade

```bash
cd /opt/ansible
ansible-inventory -i inventories/production/hosts.ini --graph

for env in onprem cloud production; do
  ansible -i "inventories/$env/hosts.ini" all -m ping
done
```

Esperado: 15, 2 e 17 hosts, respectivamente. O comando `ansible -m ping` verifica a capacidade de execução do Ansible; não substitui um teste ICMP.

## 2. Update OS

Playbook oficial: `playbooks/update-os.yml`.

| Modo | Operação |
|---|---|
| validate | Audita estado APT, pacotes, timezone e necessidade de reboot |
| packages | Simula e aplica a transação autorizada, respeitando as proteções |
| timezone | Ajusta o timezone explicitamente, sem configurar NTP |

Proteções existentes:

- Pacotes críticos protegidos, salvo autorização explícita conforme a política do playbook.
- Preservação de pins e holds APT.
- Simulações de transações, revalidação de estado e bloqueio de remoções inesperadas.
- Reboot e autoremove automáticos desabilitados.
- Tratamento diferenciado de LXC e VMs/hypervisores.

Validação segura:

```bash
ansible-playbook playbooks/update-os.yml --syntax-check
ansible-playbook -i inventories/production/hosts.ini \
  playbooks/update-os.yml --list-hosts

ansible-playbook -i inventories/production/hosts.ini \
  playbooks/update-os.yml \
  -e '{"os_update_mode":"validate","os_update_reboot":false,"os_update_autoremove":false}'
```

Evidência de 18/12/2026: 17/17, changed=0, failed=0, unreachable=0. O modo de atualização real não foi testado nessa revisão. Contagens de pacotes pendentes no modo validate podem refletir o cache disponível; não equivalem necessariamente à consulta atualizada do repositório.

## 3. Zabbix Agent 2

Playbook oficial: `playbooks/zabbix-agent.yml`.

| Modo | Operação |
|---|---|
| validate (padrão) | Confere versão, sintaxe de configuração, serviço, porta, DNS e conectividade com proxies quando aplicável, além de overrides explícitos |
| apply | Instala/atualiza o pacote e plugins, ajusta configuração autorizada, valida e reinicia quando necessário |

- Rollout sequencial, proteção de pacotes de servidor/proxy e bancos.
- Inventário e seleção de plugins, simulação APT e retenção de versões.
- Preservação de configurações não gerenciadas, incluindo TLS e UserParameters.
- ServerActive existente preservado quando não há override explícito.
- Snapshot de configuração por execução e preservação do backup histórico.
- Rollback de configuração em condições previstas de falha, não rollback transacional dos pacotes.
- Perfil Server HA especial não exige resolução/conectividade de Proxy Group.
- Cloud conserva MagicDNS; o playbook não deve impor blocos /etc/hosts nesses hosts.

Validação:

```bash
ansible-playbook playbooks/zabbix-agent.yml --syntax-check

ansible-playbook -i inventories/production/hosts.ini \
  playbooks/zabbix-agent.yml --limit debian \
  -e zabbix_agent_mode=validate

ansible-playbook -i inventories/production/hosts.ini \
  playbooks/zabbix-agent.yml \
  -e zabbix_agent_mode=validate
```

Evidência: 17/17, changed=0, failed=0, unreachable=0. Dezesseis hosts executaram 14 tarefas de validação; o servidor HA executou 11 pela exceção de perfil. Divergências de configuração sem override explícito são reportadas para revisão e não são todas bloqueantes.

**Modo apply:** aguardar uma homologação separada. Não executar atualização ampla só porque a auditoria passou. Antes da primeira aplicação: verificar escopo, versão candidata, backup por execução, condições dos repositórios APT e plano de rollback de configuração. Usar um piloto explicitamente limitado e acompanhar o resultado da monitoração.

## 4. PatchMon

- `playbooks/patchmon-agent.yml`: instalação/enrollment controlado; não confundir com validação.
- `playbooks/patchmon-validate.yml`: valida estado do serviço, comunicação, configuração de integrações e OpenSCAP.
- Tokens de enrollment são credenciais temporárias. Devem vir de uma fonte segura; jamais versionar seus valores ou imprimi-los em logs.

```bash
ansible-playbook playbooks/patchmon-validate.yml --syntax-check
ansible-playbook -i inventories/production/hosts.ini \
  playbooks/patchmon-validate.yml
```

A avaliação detalhada de Compliance fica adiada. Não executar remediação automática a partir da severidade visual de uma regra sem verificar aplicabilidade e impacto.

## 5. Catálogo Semaphore

| Tecnologia | Operação | Ambiente | Modo / observação |
|---|---|---|---|
| Linux | Validar OS | Production | validate |
| Linux | Validar OS | Cloud | validate |
| Linux | Validar OS | On-Prem | validate |
| Linux | Atualizar OS | Cloud | packages, sujeito a janela de operação |
| Linux | Atualizar OS | On-Prem | packages, sujeito a janela de operação |
| Zabbix | Atualizar Agentes | On-Prem | apply (ID 6) |
| Zabbix | Validar Agentes | On-Prem | validate (ID 11) |
| Zabbix | Validar Agentes | Cloud | validate (ID 12) |
| Zabbix | Atualizar Agentes | Cloud | apply (ID 13) |
| PatchMon | Validar Agentes | On-Prem | ID 7 |
| PatchMon | Validar Agentes | Cloud | ID 8 |
| PatchMon | Instalar Agentes | On-Prem | Enrollment autorizado |
| PatchMon | Instalar Agentes | Cloud | Enrollment autorizado |

A nomenclatura de cada template combina as colunas: `Zabbix: Validar Agentes - Cloud`, por exemplo. Verificar os parâmetros reais dos templates antes de qualquer tarefa de atualização.

### Evidências de validação

| ID da tarefa | ID do template | Operação | Resultado |
|---:|---:|---|---|
| 5 | 7 | PatchMon On-Prem | success |
| 6 | 8 | PatchMon Cloud | success |
| 7 | 11 | Zabbix On-Prem | success |
| 8 | 12 | Zabbix Cloud | success |

IDs de tarefa e de template pertencem a categorias diferentes. O template Zabbix ID 6 foi renomeado, mantendo sua identidade histórica. Uma tarefa histórica anterior à revisão falhou; isso não é evidência de falha nos templates de validação atuais.

## 6. CommandN1

```bash
systemctl show commandn1.service --no-pager \
  -p ActiveState -p SubState -p User -p WorkingDirectory
```

Verificar a versão pela ferramenta health do MCP e o estado das quatro integrações por consultas de leitura:

- Ansible: inventários e playbooks oficiais.
- Semaphore: catálogo, tarefas, status e logs.
- Proxmox: nós e recursos.
- PatchMon: estado de hosts e resumo de atualizações.

Não exibir variáveis de ambiente do serviço nem colar arquivos de configuração contendo tokens.

## 7. Publicação e rollback

As revisões foram publicadas seletivamente com backups locais antes de trocar arquivos oficiais. Para recuperar uma alteração:

1. Identificar exatamente a publicação e o backup correspondente.
2. Confirmar que não há tarefa ativa utilizando os arquivos.
3. Comparar conteúdo e metadados atuais com o backup.
4. Restaurar somente os arquivos envolvidos, preservando permissões e ACLs.
5. Validar sintaxe, inventário e acesso do CommandN1.
6. Registrar motivo e evidência do rollback.

Não restaurar uma árvore completa de produção nem remover arquivos novos indiscriminadamente. O rollback de configuração não reverte automaticamente operações APT ou mudanças de banco de dados.
