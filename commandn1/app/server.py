from pathlib import Path
from shutil import disk_usage
import platform

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

BASE = Path("/opt/commandn1")
PLAYBOOKS = BASE / "playbooks"

mcp = FastMCP(
    "CommandN1",
    host="127.0.0.1",
    port=8085,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[
            "127.0.0.1",
            "127.0.0.1:*",
            "localhost",
            "localhost:*",
            "ansible.tailc8bc81.ts.net",
            "ansible.tailc8bc81.ts.net:*"
        ],
        allowed_origins=[
            "https://ansible.tailc8bc81.ts.net"
        ]
    ),
    stateless_http=True,
    json_response=True
)


@mcp.tool()
def health() -> dict:
    """Consulta o estado do CommandN1."""
    disk = disk_usage(BASE)

    return {
        "agent": "CommandN1",
        "version": "1.4.0",
        "status": "online",
        "hostname": platform.node(),
        "kernel": platform.release(),
        "disk_free_gb": round(disk.free / 1024**3, 2)
    }


@mcp.tool()
def list_playbooks() -> list[str]:
    """Lista os playbooks disponíveis."""
    return sorted(
        str(p.relative_to(PLAYBOOKS))
        for p in PLAYBOOKS.rglob("*")
        if p.is_file() and p.suffix in (".yml", ".yaml")
    )


@mcp.tool()
def read_playbook(name: str) -> str:
    """Consulta o conteúdo de um playbook."""
    path = (PLAYBOOKS / name).resolve()

    if not path.is_relative_to(PLAYBOOKS.resolve()):
        raise ValueError("Caminho não autorizado")

    if path.suffix not in (".yml", ".yaml"):
        raise ValueError("Formato não autorizado")

    if path.stat().st_size > 262144:
        raise ValueError("Arquivo muito grande")

    return path.read_text(encoding="utf-8")



import re
import yaml


@mcp.tool()
def write_playbook(name: str, content: str,
                   overwrite: bool = False) -> dict:
    """Cria ou atualiza um playbook no workspace do CommandN1."""

    if not re.fullmatch(r"[a-zA-Z0-9_-]+[.]ya?ml", name):
        raise ValueError("Nome de arquivo invalido")

    if len(content.encode()) > 262144:
        raise ValueError("Playbook muito grande")

    data = yaml.safe_load(content)

    if not isinstance(data, list) or not data:
        raise ValueError("Estrutura de playbook invalida")

    path = PLAYBOOKS / name

    if path.is_symlink():
        raise ValueError("Link simbolico nao autorizado")

    mode = "w" if overwrite else "x"

    with path.open(mode, encoding="utf-8") as file:
        file.write(content)

    return {
        "status": "saved",
        "file": name,
        "executed": False
    }


@mcp.tool()
def validate_playbook(name: str) -> dict:
    """Valida a estrutura YAML sem executar o Ansible."""

    try:
        data = yaml.safe_load(read_playbook(name))

        valid = (
            isinstance(data, list)
            and bool(data)
            and all(isinstance(play, dict) for play in data)
        )

        return {
            "file": name,
            "yaml_valid": valid,
            "executed": False
        }

    except Exception as error:
        return {
            "file": name,
            "yaml_valid": False,
            "error": str(error)
        }



import os
import json
from urllib.request import Request, urlopen


def semaphore_get(endpoint: str):
    url = os.environ["SEMAPHORE_URL"].rstrip("/")
    token = os.environ["SEMAPHORE_TOKEN"]

    request = Request(
        f"{url}/api/{endpoint}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json"
        },
        method="GET"
    )

    with urlopen(request, timeout=15) as response:
        return json.load(response)


@mcp.tool()
def semaphore_projects() -> list:
    """Lista os projetos do Ansible Semaphore."""
    return [
        {k: p.get(k) for k in ("id", "name")}
        for p in semaphore_get("projects")
    ]


@mcp.tool()
def semaphore_inventory(project_id: int = 1) -> list:
    """Lista os inventarios do projeto."""
    return [
        {k: i.get(k) for k in ("id", "name", "type")}
        for i in semaphore_get(
            f"project/{project_id}/inventory"
        )
    ]


@mcp.tool()
def semaphore_templates(project_id: int = 1) -> list:
    """Lista os templates Ansible do projeto."""
    return [
        {k: t.get(k) for k in (
            "id", "name", "playbook",
            "inventory_id", "repository_id"
        )}
        for t in semaphore_get(
            f"project/{project_id}/templates"
        )
    ]


@mcp.tool()
def semaphore_repositories(project_id: int = 1) -> list:
    """Lista os repositorios cadastrados."""
    return [
        {k: r.get(k) for k in (
            "id", "name", "git_branch"
        )}
        for r in semaphore_get(
            f"project/{project_id}/repositories"
        )
    ]



PRODUCTION = Path("/opt/ansible/playbooks")


@mcp.tool()
def list_production_playbooks() -> list[str]:
    """Lista os playbooks oficiais do Ansible."""
    return sorted(
        p.name for p in PRODUCTION.iterdir()
        if p.is_file()
        and not p.is_symlink()
        and p.suffix in (".yml", ".yaml")
    )


@mcp.tool()
def read_production_playbook(name: str) -> str:
    """Le um playbook oficial, sem permitir alteracoes."""

    if not re.fullmatch(r"[a-zA-Z0-9_-]+[.]ya?ml", name):
        raise ValueError("Nome invalido")

    path = PRODUCTION / name

    if path.is_symlink() or not path.is_file():
        raise ValueError("Arquivo nao autorizado")

    if path.stat().st_size > 262144:
        raise ValueError("Arquivo muito grande")

    return path.read_text(encoding="utf-8")



import shlex

INVENTORIES = Path("/opt/ansible/inventories")
ALLOWED_INVENTORIES = ("production", "cloud", "onprem")


@mcp.tool()
def list_ansible_inventories() -> list:
    """Lista os inventarios locais autorizados."""
    return list(ALLOWED_INVENTORIES)


@mcp.tool()
def inventory_hosts(inventory: str = "production") -> dict:
    """Lista hosts e grupos sem retornar senhas ou variaveis."""

    if inventory not in ALLOWED_INVENTORIES:
        raise ValueError("Inventario nao autorizado")

    path = INVENTORIES / inventory / "hosts.ini"

    if path.is_symlink():
        raise ValueError("Link simbolico nao autorizado")

    groups = {}
    group = "ungrouped"
    mode = "hosts"

    for line in path.read_text().splitlines():
        line = line.strip()

        if not line or line.startswith(("#", ";")):
            continue

        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            group, _, mode = section.partition(":")
            mode = mode or "hosts"
            continue

        if mode != "hosts":
            continue

        parts = shlex.split(line, comments=True)

        if parts:
            groups.setdefault(group, []).append(parts[0])

    hosts = sorted({
        host
        for members in groups.values()
        for host in members
    })

    return {
        "inventory": inventory,
        "total_hosts": len(hosts),
        "groups": groups,
        "hosts": hosts
    }



import hmac
import os
import uvicorn

from starlette.responses import JSONResponse

TOKEN = os.environ["COMMANDN1_TOKEN"]

if len(TOKEN) < 32:
    raise RuntimeError("Token invalido")

app = mcp.streamable_http_app()


from starlette.middleware.base import BaseHTTPMiddleware
async def authenticate(request, call_next):
    authorization = request.headers.get("Authorization", "")

    if not hmac.compare_digest(
        authorization.encode(),
        f"Bearer {TOKEN}".encode()
    ):
        return JSONResponse(
            {"error": "Unauthorized"},
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"}
        )

    return await call_next(request)


app.add_middleware(BaseHTTPMiddleware, dispatch=authenticate)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8085)
