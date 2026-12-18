# Homelab-Arq — Infraestrutura, observabilidade e automação

Projeto de laboratório para centralizar o gerenciamento de infraestrutura híbrida, monitoração, atualização controlada de sistemas, inventário de pacotes e automação operacional.

**Baseline de homologação: 18/12/2026.** Esta documentação registra o estado confirmado nesta fase. Não representa uma declaração de conformidade integral nem de homologação de todas as operações destrutivas.

## Stack

| Componente | Responsabilidade | Versão / estado confirmado |
|---|---|---|
| Proxmox VE | Virtualização, VMs e LXC | Em operação |
| Ansible | Inventário e configuração, auditorias e rollout | ansible-core 2.19.11 |
| Semaphore UI | Orquestração de playbooks e histórico de execução | Operacional; versão a registrar |
| Zabbix | Monitoração HA e proxies distribuídos | 8.0.0; Agent 2 8.0.0 |
| Grafana / Prometheus | Visualização e monitoração de métricas | Em operação |
| PatchMon | Inventário de software, patches e Compliance | Agentes 2.1.8 |
| CommandN1 | Agente de infraestrutura e integração MCP | 1.9.0 |
| Tailscale | Conectividade privada entre ambientes | Em operação |
| PostgreSQL / ClickHouse | Serviços de dados | Em operação |
| Docker | Execução de serviços em containers | Em operação |

## Visão geral

```mermaid
flowchart TD
    U[Operador] --> S[Semaphore UI]
    U --> C[CommandN1 MCP]
    S --> A[Ansible - repositório oficial]
    A --> L[On-Prem - 15 Linux]
    A --> O[Cloud - 2 Linux]
    S --> H[Histórico de tarefas]
    L --> P[Proxy Group prx-local]
    O --> PC[Proxy Cloud dedicado]
    P --> Z[Zabbix Server HA]
    PC --> Z
    L --> M[PatchMon]
    O --> M
    W[Windows 11] --> M
    C --> S
    C --> A
    C --> M
    C --> V[Proxmox API]
```

## Estado da implantação

| Capacidade | Resultado |
|---|---|
| Conectividade Ansible | 17/17 hosts Linux alcançáveis |
| Auditoria Linux Update OS | Homologada nos 17 Linux, sem mudanças |
| Auditoria Zabbix Agent 2 | Homologada nos 17 Linux, sem mudanças |
| Validação Zabbix via Semaphore | On-Prem e Cloud: sucesso |
| Validação PatchMon via Semaphore | On-Prem e Cloud: sucesso |
| CommandN1 | v1.9.0 implantada; smoke test das quatro integrações aprovado |
| Compliance | 17/18 dispositivos com ao menos um scan; avaliação detalhada adiada |
| Atualização real (modo apply) | Não homologada nesta revisão; execução controlada futura |
| Autorremediação | Planejada; não habilitada automaticamente |

## Documentação

- [Arquitetura e inventários](docs/ARQUITETURA.md)
- [Operação e validações](docs/RUNBOOK.md)
- [Histórico de alterações](CHANGELOG.md)
- [Backlog e próximos passos](docs/ROADMAP.md)
- [Política de versionamento e publicação](docs/PUBLICACAO-GIT.md)

## Segurança

O projeto utiliza configurações específicas por ambiente e preserva controles de pacotes críticos. Não versionar chaves SSH, tokens, senhas, arquivos de ambiente reais, inventários com credenciais ou backups brutos de produção. Endereços e domínios reais foram omitidos desta documentação. Arquivos de exemplo devem utilizar placeholders, e variáveis sensíveis devem ser geridas externamente ou criptografadas.

O modo de auditoria não deve ser confundido com autorização para executar atualizações, reboot, remediações de Compliance ou comandos remotos irrestritos.
