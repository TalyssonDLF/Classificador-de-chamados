"""SLA inicial em horas corridas, configurável por prioridade via código.

Prazos são contados desde a criação. Resposta é a primeira mensagem da equipe;
resolução é a primeira transição registrada para Resolvidos. Não pausa em espera.
"""
import time

POLICY = {0: (1, 4), 1: (4, 24), 2: (24, 72), 3: (48, 168)}


def calculate(created, level, first_response=None, resolved=None, now=None):
    now = int(time.time()) if now is None else now
    response_hours, resolution_hours = POLICY[level]
    response_due = created + response_hours * 3600
    resolution_due = created + resolution_hours * 3600

    def status(due, finished):
        if finished is not None:
            return "met" if finished <= due else "breached"
        if now > due:
            return "breached"
        if due - now <= 3600:
            return "warning"
        return "on_track"

    return {
        "response_due": response_due,
        "resolution_due": resolution_due,
        "response_status": status(response_due, first_response),
        "resolution_status": status(resolution_due, resolved),
        "response_at": first_response,
        "resolved_at": resolved,
    }
