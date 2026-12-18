# Roadmap e pendências

## Fase atual — homologação operacional

- [x] Consolidar inventários Ansible.
- [x] Revisar e publicar Update OS.
- [x] Padronizar agentes Zabbix On-Prem e Cloud.
- [x] Revisar e publicar Zabbix Agent 2 e overrides.
- [x] Validar os 17 Linux em modo de auditoria.
- [x] Homologar templates de validação no Semaphore.
- [x] Implantar CommandN1 1.9.0.
- [x] Preparar documentação técnica.
- [ ] Publicar no GitHub privado após revisão de segurança e origem dos arquivos.
- [ ] Reconstruir histórico verificável das versões anteriores do CommandN1.

## Pendências deliberadamente adiadas

| Atividade | Pré-condições |
|---|---|
| Compliance PatchMon | Revisar histórico OpenSCAP dos hosts Docker, regras não aplicáveis a LXC, falhas de regras e exceção Windows |
| Ajustes globais no Proxy Group | Confirmar alcance de agentes adicionais, inclusive Windows e dispositivos fora do inventário Ansible |
| Linux packages | Homologar piloto, verificar simulação e janela de manutenção |
| Zabbix apply | Homologar piloto restrito, simular APT, confirmar backups e monitoração pós-execução |
| Desenvolvimento /root/ansible | Comparar com origem oficial e sincronizar seletivamente, sem substituir playbooks avançados por versões simplificadas |

## Próxima fase — autorremediação Zabbix + Semaphore

Proposta, não implementada:

1. Definir alertas candidatos, como indisponibilidade de um agente ou capacidade de filesystem.
2. Criar playbooks específicos de diagnóstico/remediação, separados dos templates de atualização geral.
3. Mapear nome técnico Zabbix para alias Ansible mediante allowlist explícita.
4. Validar que cada operação seleciona exatamente o host autorizado. Não confiar apenas em uma string de limite enviada pelo alerta.
5. Utilizar credencial de menor privilégio e template específico, com argumentos e ambiente controlados.
6. Registrar ID do evento, host, tarefa Semaphore, tentativa, resultado e evidência de recuperação.
7. Aplicar idempotência, prevenção de repetição, cooldown, limite de tentativas e exclusão de eventos em manutenção.
8. Validar o estado novamente no Zabbix após a remediação; não fechar alertas artificialmente.
9. Começar em modo manual/aprovado e promover para automação apenas após evidências de sucesso e revisão de riscos.

### Fora do escopo de autorremediação inicial

- Atualização em massa de pacotes por alerta.
- Reboot ou autoremove automáticos.
- Exclusões genéricas de arquivos, volumes, bancos e logs.
- Remediação CIS em massa, mudanças de SSH, firewall, boot ou parâmetros de kernel sem análise de aplicabilidade.
- Comandos, templates ou destinos arbitrários fornecidos diretamente por um alerta.

### Caso de estudo: filesystem cheio

Separar diagnóstico de correção. Coletar uso de disco e inodes, diretórios consumidores, logs e capacidade do storage. Avaliar se a causa exige expansão planejada do volume ou limpeza de dados comprovadamente descartáveis. Não remover dados automaticamente apenas porque o filesystem passou de um limiar.
