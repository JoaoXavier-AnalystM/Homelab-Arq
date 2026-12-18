# Changelog

Registro de versões e alterações confirmadas. As datas são de implantação ou homologação observadas, não datas inventadas de releases do projeto.

## 2026-12-18 — baseline homologada

### Inventários e Linux Update OS

- Inventários consolidados em Production (17 Linux), On-Prem (15) e Cloud (2).
- Separação do hypervisor em grupo próprio; organização de VMs e LXC.
- Remoção de referências obsoletas e atualização do alias OCI para oci-tools.
- Revisão da lista de hosts autorizados no Update OS, incluindo Debian e OCI Tools.
- Preservação da lógica avançada de APT, simulações, pins, holds e pacotes críticos.
- Validação em dois hosts piloto seguida de 17/17 sem alterações ou falhas.
- Publicação do playbook oficial com backup e preservação das ACLs.

### Zabbix Agent 2 — 8.0.0

- Validação de instalação, serviço e conectividade dos agentes Linux.
- Debian: normalização do acesso pelos proxies do grupo On-Prem; API confirmou interfaces ativa/passiva disponíveis.
- Cloud: proxy dedicado alcançável pelo Tailscale; ajuste de ServerActive e nomes técnicos; IP público permanece interface secundária.
- Revisão de nomes técnicos de Cloudflared, HAProxy e ClickHouse.
- Perfil excepcional Server HA e override do terceiro proxy On-Prem.
- Revisão do playbook oficial, mantendo as 75 tarefas originais e incorporando modo validate, apply explícito, overrides e backup de configuração por execução.
- Homologação da auditoria em todos os 17 hosts.
- Publicação seletiva do playbook e de 14 arquivos host_vars.
- Modo apply não homologado por execução nesta revisão.

### Semaphore

- Padronização de nomes por tecnologia, operação e ambiente.
- Templates Zabbix: IDs 6, 11, 12 e 13; ID 6 preservado e renomeado.
- Templates PatchMon de instalação e validação separados por On-Prem e Cloud.
- Validações PatchMon via tarefas 5/6 e Zabbix via tarefas 7/8: success.
- Não houve execução dos novos templates Zabbix de atualização nessa homologação nem criação de agenda automática para eles.

### PatchMon — agentes 2.1.8

- Inscrição e comunicação de 18 dispositivos.
- Validação dos agentes Linux via Ansible e Semaphore.
- OpenSCAP presente e configurado no Linux; Docker Bench para seis hosts Docker.
- Captura de Compliance: 9 Compliant, 8 Warning, 0 Critical, 1 Nunca escaneado.
- Análise detalhada de resultados e decisão sobre remediação adiadas.

### CommandN1 — 1.9.0

- Evolução da versão 1.8.0 para 1.9.0.
- Consolidação de cliente de leitura Semaphore com acesso local controlado.
- Ferramenta de resumo consolidado do Homelab.
- Catálogo de recursos Semaphore.
- Comparação de estado dos playbooks em workspace, produção e Git.
- Confirmação da origem oficial /opt/ansible nas operações de consulta e sincronização de playbooks.
- Validação de proteção contra links simbólicos, tratamento de falhas isoladas e sintaxe do candidato.
- Deploy e smoke test real: Ansible, Semaphore, Proxmox e PatchMon aprovados.

## CommandN1 — versões anteriores

Foram observados backups locais de fontes identificados com v1.1, v1.2, v1.3, v1.4, v1.5.0, v1.5.1, v1.6.0, v1.7.0 e v1.8.0, além de cópias intermediárias e de pré-migração. A presença de um nome de backup não comprova que seu conteúdo seja a versão indicada no nome.

O histórico anterior será reconstruído após inspeção de cada snapshot e confirmação da versão declarada no código. Não atribuir funcionalidades, datas de release ou tags a snapshots ainda não verificados. A v1.8.0 foi identificada como versão em execução imediatamente anterior ao deploy da v1.9.0.

## Itens não encerrados

- Avaliação individual de Compliance e evidências OpenSCAP dos hosts Docker.
- Revisão global dos endereços anunciados pelos proxies do grupo prx-local.
- Homologação real de atualização controlada: Linux packages e Zabbix apply.
- Reconstrução histórica e publicação Git.
- Autorremediação Zabbix + Semaphore.
