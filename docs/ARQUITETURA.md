# Arquitetura do Homelab

## 1. Inventário de infraestrutura

O inventário Production agrega os ambientes On-Prem e Cloud. Foram confirmados 17 hosts Linux únicos; o Windows 11 é monitorado pelo PatchMon e Zabbix, mas não faz parte desta homologação dos playbooks Linux.

| Ambiente | Tipo | Quantidade |
|---|---|---:|
| On-Prem | VMs | 3 |
| On-Prem | LXC | 11 |
| On-Prem | Hypervisor | 1 |
| Cloud | VMs | 2 |
| Total Linux | | 17 |
| Workstation | Windows 11 | 1 |

### On-Prem

- VMs: Zabbix HA, Grafana/Prometheus e Docker.
- LXC: Ansible/Semaphore/CommandN1, HAProxy, Debian, PatchMon, três proxies Zabbix, dois PostgreSQL, Cloudflared e ClickHouse.
- Hypervisor: Proxmox VE.

### Cloud

- Dois servidores Linux, identificados operacionalmente como `dev-tools-ia` e `oci-tools`.
- Um proxy Zabbix dedicado acessível pela rede privada Tailscale.
- Interface do agente pela rede Tailscale como principal; interface pública adicional mantida no cadastro Zabbix. Uma interface adicional não estabelece failover automático por si só.

## 2. Organização do Ansible

| Caminho | Finalidade |
|---|---|
| `/opt/ansible` | Árvore oficial utilizada pelo Semaphore |
| `/root/ansible` | Área de desenvolvimento histórica e independente |
| `inventories/production/hosts.ini` | 17 hosts Linux |
| `inventories/onprem/hosts.ini` | 15 hosts On-Prem |
| `inventories/cloud/hosts.ini` | 2 hosts Cloud |
| `inventories/<ambiente>/host_vars/` | Overrides de configuração por host |
| `inventories/<ambiente>/group_vars/` | Variáveis por grupo |

A revisão foi publicada na origem oficial `/opt/ansible`. A árvore de desenvolvimento não foi sobrescrita automaticamente, pois os playbooks oficiais contêm proteções e funcionalidades mais extensas. Antes de versionar, comparar as árvores e exportar a versão oficial homologada.

Os nomes de inventário não precisam ser idênticos aos nomes técnicos cadastrados no Zabbix. Por exemplo, a origem de inventário do servidor HA e o respectivo nome técnico Zabbix podem ser distintos.

## 3. Monitoração

### Zabbix

- Agent 2 fixado em 8.0.0, incluindo controle de versão de plugins.
- Proxy Group On-Prem: `prx-local`, três proxies locais.
- Proxy Cloud dedicado, fora do Proxy Group On-Prem.
- Servidor Zabbix HA monitorado diretamente pelo Server; não deve receber o perfil padrão de agentes atrás de proxies.
- Hosts Cloud possuem listas passivas preservadas, comunicação ativa pelo proxy dedicado e hostname correspondente ao cadastro técnico.
- O servidor HA conserva seu Server personalizado, ausência de comunicação ativa configurada e DNS via Tailscale.
- O terceiro proxy On-Prem conserva a comunicação adicional via localhost.
- O grupo On-Prem possui outros objetos cadastrados, inclusive simulações SLA/WAN/SD-WAN. Não equivale aos 15 hosts do inventário Ansible. A revisão global dos endereços anunciados pelos proxies foi adiada.

A revisão corrigiu o agente Debian, antes com restrição de conexões incompatível com seu Proxy Group; a API confirmou disponibilidade ativa e passiva. Foram corrigidos hostnames divergentes em Cloud e em três hosts On-Prem após consulta ao cadastro técnico.

### PatchMon

- 18 dispositivos: 17 Linux e um Windows.
- Agentes 2.1.8; comunicação e relatórios validados via playbooks.
- Compliance configurado em intervalo de 1440 minutos para Linux.
- OpenSCAP ativo nos Linux; Docker Bench habilitado nos seis hosts com Docker.
- Os seis hosts Docker são os dois Cloud, Ansible, Docker, Cloudflared e Zabbix.
- Captura de 18/12/2026: 9 Compliant, 8 Warning, 0 Critical, 1 Never scanned (Windows).
- Cadastro e presença de scan confirmados, mas o histórico OpenSCAP dos seis hosts Docker não foi individualmente encerrado. A revisão de regras, exceções LXC e tratamento de falhas permanece no backlog.

## 4. Semaphore

Projeto: Ansible Homelab. Repositório local: `/opt/ansible`.

| Inventário lógico | ID |
|---|---:|
| Production | 1 |
| Cloud | 2 |
| On-Prem | 3 |

O Semaphore utiliza templates associados a um playbook, inventário e grupo de variáveis. Os templates foram padronizados em `Tecnologia: Operação - Ambiente`. Operações de validação e aplicação compartilham os playbooks, mas passam modos diferentes explicitamente.

## 5. CommandN1

| Item | Estado |
|---|---|
| Aplicação | `/opt/commandn1/app/server.py` |
| Serviço | `commandn1.service` |
| Usuário do serviço | `commandn1` |
| CLI administrativa | `commandn1-admin` |
| Workspace de propostas | `/opt/commandn1/playbooks` |
| Cópia Git de publicação | `/opt/commandn1/git` |
| Origem oficial de leitura | `/opt/ansible/playbooks` |
| Versão homologada | 1.9.0 |

O CommandN1 centraliza consultas à infraestrutura, permite analisar playbooks e organizar propostas de publicação. As ferramentas de leitura e diagnóstico não equivalem a autorização para executar mudanças na produção. A publicação administrativa mantém fluxo de revisão e aprovação.

Integrações testadas na implantação 1.9.0: Ansible, Semaphore, Proxmox e PatchMon. Ferramentas acrescentadas nessa revisão incluem resumo consolidado do Homelab, catálogo Semaphore e comparação de presença/sincronização de playbooks.

## 6. Fronteiras de segurança

- Credenciais de API e dados de autenticação ficam fora dos arquivos versionados.
- Contas de serviço devem receber apenas permissões necessárias.
- Configuração e backups por execução são preservados antes de mudanças controladas.
- O modo `validate` não aplica atualizações ou ajustes de configuração.
- O modo `apply` não constitui rollback completo de pacotes; a revisão atual prevê rollback de configuração do agente.
- Não há autorremediação automática habilitada nesta fase.
