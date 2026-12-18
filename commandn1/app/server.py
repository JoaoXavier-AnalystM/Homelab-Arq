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
def semaphore_catalog() -> dict:
    """Lista templates e identifica os recursos associados."""

    base = "project/1"

    templates = semaphore_get(f"{base}/templates")
    inventories = semaphore_get(f"{base}/inventory")
    repositories = semaphore_get(f"{base}/repositories")

    try:
        environments = semaphore_get(f"{base}/environment")
        environments_available = True
    except RuntimeError:
        environments = []
        environments_available = False

    def names(items):
        return {
            str(item["id"]): item.get("name")
            for item in items
        }

    inv = names(inventories)
    repo = names(repositories)
    env = names(environments)

    return {
        "project_id": 1,
        "total_templates": len(templates),
        "total_inventories": len(inventories),
        "variable_groups_available": environments_available,
        "templates": [
            {
                "id": t.get("id"),
                "name": t.get("name"),
                "playbook": t.get("playbook"),
                "inventory": inv.get(str(t.get("inventory_id"))),
                "repository": repo.get(str(t.get("repository_id"))),
                "variable_group": env.get(str(t.get("environment_id")))
            }
            for t in sorted(
                templates,
                key=lambda item: str(item.get("name", ""))
            )
        ]
    }


def _playbook_snapshot(directory):

    import hashlib

    result = {}

    if directory.is_symlink() or not directory.is_dir():
        raise RuntimeError("Diretorio indisponivel")

    for path in sorted(directory.iterdir()):

        if not re.fullmatch(r"[a-zA-Z0-9_-]+[.]ya?ml", path.name):
            continue

        if path.is_symlink():
            result[path.name] = None
            continue

        try:
            fd = os.open(
                path,
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            )

            with os.fdopen(fd, "rb") as stream:

                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                    result[path.name] = None
                    continue

                content = stream.read(262145)

                result[path.name] = (
                    hashlib.sha256(content).hexdigest()
                    if len(content) <= 262144 else None
                )

        except OSError:
            result[path.name] = None

    return result


@mcp.tool()
def playbook_sync_status() -> dict:
    """Compara playbooks sem retornar conteudo ou modificar arquivos."""

    directories = {
        "workspace": PLAYBOOKS,
        "production": PRODUCTION,
        "git": GIT_REPO / "playbooks"
    }

    snapshots = {}

    for name, directory in directories.items():
        try:
            snapshots[name] = _playbook_snapshot(directory)
        except (OSError, RuntimeError):
            snapshots[name] = None

    files = sorted({
        filename
        for snapshot in snapshots.values()
        if snapshot is not None
        for filename in snapshot
    })

    def compare(origin, filename):

        current = snapshots[origin]
        production = snapshots["production"]

        if current is None:
            return "indisponivel"

        if filename not in current:
            return "ausente"

        if current[filename] is None:
            return "nao_legivel"

        if origin == "production":
            return "presente"

        if production is None or not production.get(filename):
            return "sem_referencia"

        return (
            "identico"
            if current[filename] == production[filename]
            else "diferente"
        )

    return {
        "reference": "production",
        "total_playbooks": len(files),
        "playbooks": [
            {
                "name": filename,
                **{
                    origin: compare(origin, filename)
                    for origin in directories
                }
            }
            for filename in files
        ]
    }


@mcp.tool()
def homelab_summary() -> dict:
    """Consolida Ansible, Semaphore, Proxmox e PatchMon."""

    def collect(callback):
        try:
            return {"status": "ok", "data": callback()}
        except Exception as exc:
            return {
                "status": "error",
                "error_type": type(exc).__name__
            }

    def ansible_summary():
        return {
            name: inventory_hosts(name)["total_hosts"]
            for name in ALLOWED_INVENTORIES
        }

    def semaphore_summary():
        catalog = semaphore_catalog()

        return {
            "project_id": catalog["project_id"],
            "total_templates": catalog["total_templates"],
            "total_inventories": catalog["total_inventories"]
        }

    def proxmox_summary():
        return {
            "node": "pe",
            "vms": len(proxmox_vms("pe")),
            "lxc": len(proxmox_lxc("pe"))
        }

    def patchmon_summary():
        summary = patchmon_update_summary()

        return {
            key: summary.get(key)
            for key in (
                "total_hosts",
                "pending_updates",
                "security_updates",
                "hosts_needing_reboot"
            )
        }

    return {
        "version": "1.9.0",
        "ansible": collect(ansible_summary),
        "semaphore": collect(semaphore_summary),
        "proxmox": collect(proxmox_summary),
        "patchmon": collect(patchmon_summary)
    }


@mcp.tool()
def health() -> dict:
    """Consulta o estado do CommandN1."""
    disk = disk_usage(BASE)

    return {
        "agent": "CommandN1",
        "version": "1.9.0",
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


def semaphore_get(endpoint):

    if not re.fullmatch(
        r"[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*",
        endpoint
    ):
        raise ValueError("Endpoint invalido")

    request = urllib.request.Request(
        f"http://127.0.0.1:3000/api/{endpoint}",
        headers={
            "Authorization": "Bearer " + os.environ["SEMAPHORE_TOKEN"],
            "Accept": "application/json"
        },
        method="GET"
    )

    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        SemaphoreTaskNoRedirect()
    )

    try:
        with opener.open(request, timeout=15) as response:
            raw = response.read(8388609)

            if len(raw) > 8388608:
                raise RuntimeError("Resposta excedeu limite de 8 MiB")

            return json.loads(raw)

    except urllib.error.HTTPError as exc:
        raise RuntimeError(
            f"Semaphore API HTTP {exc.code}"
        ) from None

    except (urllib.error.URLError, TimeoutError):
        raise RuntimeError(
            "Falha de comunicacao com Semaphore"
        ) from None

    except ValueError:
        raise RuntimeError(
            "Resposta JSON invalida"
        ) from None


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


import subprocess
import tempfile
import difflib
import stat
import threading

GIT_REPO = Path("/opt/commandn1/git")
SYNTAX_LOCK = threading.Lock()

CLEAN_ENV = {
    "PATH": "/usr/bin:/bin",
    "HOME": "/tmp",
    "LANG": "C.UTF-8",
    "USER": "commandn1",
    "LOGNAME": "commandn1",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_TERMINAL_PROMPT": "0"
}


def safe_playbook_read(directory, name):

    if not re.fullmatch(r"[a-zA-Z0-9_-]+[.]ya?ml", name):
        raise ValueError("Nome invalido")

    path = directory / name

    fd = os.open(
        path,
        os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    )

    with os.fdopen(fd, "rb") as file:
        if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
            raise ValueError("Arquivo nao autorizado")

        data = file.read(262145)

    if len(data) > 262144:
        raise ValueError("Arquivo muito grande")

    return data.decode("utf-8")


def run_git(args):

    command = [
        "/usr/bin/git",
        "-c", "safe.directory=/opt/commandn1/git",
        "--no-optional-locks",
        "--no-pager",
        "-C", str(GIT_REPO)
    ] + args

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=15,
        env=CLEAN_ENV,
        stdin=subprocess.DEVNULL
    )

    if result.returncode != 0:
        raise RuntimeError(result.stderr[:4000])

    return result.stdout.strip()


@mcp.tool()
def git_status() -> dict:
    """Consulta o estado do repositorio Git."""

    output = run_git(["status", "--porcelain"])

    return {
        "branch": run_git(["branch", "--show-current"]),
        "commit": run_git(["rev-parse", "--short", "HEAD"]),
        "clean": not bool(output),
        "changes": output
    }


@mcp.tool()
def git_history(limit: int = 10) -> str:
    """Consulta o historico de commits."""

    limit = max(1, min(limit, 50))

    return run_git([
        "log",
        f"-{limit}",
        "--format=%h | %ad | %s",
        "--date=short"
    ])


@mcp.tool()
def playbook_diff(name: str) -> dict:
    """Compara um playbook em desenvolvimento com producao."""

    development = safe_playbook_read(PLAYBOOKS, name)

    try:
        production = safe_playbook_read(PRODUCTION, name)
        exists = True
    except FileNotFoundError:
        production = ""
        exists = False

    diff = "".join(difflib.unified_diff(
        production.splitlines(keepends=True),
        development.splitlines(keepends=True),
        fromfile=f"production/{name}",
        tofile=f"development/{name}"
    ))

    return {
        "playbook": name,
        "exists_in_production": exists,
        "identical": exists and production == development,
        "diff": diff[:65536],
        "truncated": len(diff) > 65536
    }


@mcp.tool()
def ansible_syntax_check(name: str) -> dict:
    """Valida sintaxe Ansible em sandbox sem rede."""

    content = safe_playbook_read(PLAYBOOKS, name)


    import hashlib

    if hashlib.sha256(content.encode()).hexdigest() != "e69ff8f846df2152165cf08146c1199afe0e2b0c1416ab362b1960998ea7afca":
        return {
            "playbook": name,
            "syntax_valid": None,
            "error": "Validacao de conteudo arbitrario temporariamente bloqueada"
        }

    if not SYNTAX_LOCK.acquire(blocking=False):
        return {"error": "Outra validacao em andamento"}

    try:
        with tempfile.TemporaryDirectory() as directory:
            snapshot = Path(directory) / "playbook.yml"
            snapshot.write_text(content, encoding="utf-8")

            command = [
                "/usr/bin/prlimit",
                "--cpu=20",
                "--fsize=1048576",
                "--nofile=128",
                "--core=0",
                "--",
                "/usr/bin/bwrap",
                "--unshare-all",
                "--unshare-user",
                "--unshare-net",
                "--die-with-parent",
                "--new-session",
                "--ro-bind", "/usr", "/usr",
                "--symlink", "usr/bin", "/bin",
                "--symlink", "usr/lib", "/lib",
                "--symlink", "usr/lib64", "/lib64",
                "--proc", "/proc",
                "--dev", "/dev",
                "--size", "67108864",
                "--tmpfs", "/tmp",
                "--dir", "/etc",
                "--dir", "/work",
                "--ro-bind", str(snapshot), "/work/playbook.yml",
                "--clearenv",
                "--setenv", "PATH", "/usr/bin:/bin",
                "--setenv", "HOME", "/tmp",
                "--setenv", "USER", "commandn1",
                "--setenv", "LOGNAME", "commandn1",
                "--setenv", "LANG", "C.UTF-8",
                "--chdir", "/work",
                "/usr/bin/ansible-playbook",
                "-i", "localhost,",
                "--syntax-check",
                "playbook.yml"
            ]

            with tempfile.TemporaryFile() as output:
                try:
                    result = subprocess.run(
                        command,
                        stdout=output,
                        stderr=subprocess.STDOUT,
                        stdin=subprocess.DEVNULL,
                        timeout=30,
                        env=CLEAN_ENV
                    )
                except subprocess.TimeoutExpired:
                    return {
                        "playbook": name,
                        "syntax_valid": False,
                        "error": "Timeout de validacao"
                    }

                output.seek(0)
                message = output.read(16384).decode(
                    "utf-8", errors="replace"
                )

            return {
                "playbook": name,
                "syntax_valid": result.returncode == 0,
                "returncode": result.returncode,
                "output": message,
                "sandbox": True
            }

    finally:
        SYNTAX_LOCK.release()



import hashlib
import uuid
import json

from datetime import datetime, timezone

PUBLICATIONS = Path("/opt/commandn1/publications")
PUBLICATION_LOCK = threading.Lock()


def publication_digest(content):
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def publication_timestamp():
    return datetime.now(timezone.utc).isoformat()


def publication_data(name):

    content = safe_playbook_read(PLAYBOOKS, name)

    try:
        production = safe_playbook_read(PRODUCTION, name)
        production_hash = publication_digest(production)
    except FileNotFoundError:
        production = ""
        production_hash = None

    diff = "".join(difflib.unified_diff(
        production.splitlines(keepends=True),
        content.splitlines(keepends=True),
        fromfile=f"production/{name}",
        tofile=f"development/{name}"
    ))

    return {
        "playbook": name,
        "sha256": publication_digest(content),
        "production_sha256": production_hash,
        "exists_in_production": production_hash is not None,
        "identical": production_hash == publication_digest(content),
        "diff": diff[:65536],
        "diff_truncated": len(diff) > 65536,
        "content": content
    }


def read_publication_record(directory, request_id):

    if not re.fullmatch(r"[a-f0-9]{32}", request_id):
        raise ValueError("Identificador invalido")

    path = PUBLICATIONS / directory / f"{request_id}.json"

    fd = os.open(
        path,
        os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    )

    with os.fdopen(fd, "rb") as file:
        if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
            raise ValueError("Registro invalido")

        data = file.read(2097153)

    if len(data) > 2097152:
        raise ValueError("Registro muito grande")

    return json.loads(data)


@mcp.tool()
def publication_preview(name: str) -> dict:
    """Prepara uma proposta sem publicar ou alterar arquivos."""

    data = publication_data(name)
    data.pop("content")

    return {
        **data,
        "status": "PREVIEW",
        "approval_required": True,
        "publication_enabled": False
    }


@mcp.tool()
def publication_request(
    name: str,
    expected_sha256: str,
    reason: str
) -> dict:
    """Registra solicitacao pendente vinculada ao hash revisado."""

    if not reason.strip() or len(reason) > 1000:
        raise ValueError("Justificativa invalida")

    with PUBLICATION_LOCK:

        data = publication_data(name)

        if data["sha256"] != expected_sha256:
            raise ValueError("Conteudo alterado apos preview")

        if data["identical"]:
            return {"status": "NO_CHANGES"}

        pending = PUBLICATIONS / "pending"

        if sum(1 for _ in pending.iterdir()) >= 100:
            raise ValueError("Limite de solicitacoes atingido")

        request_id = uuid.uuid4().hex

        record = {
            **data,
            "request_id": request_id,
            "created_at": publication_timestamp(),
            "reason": reason,
            "status": "PENDING",
            "approval_required": True,
            "publication_enabled": False
        }

        target = pending / f"{request_id}.json"

        with target.open("x", encoding="utf-8") as file:
            json.dump(record, file, ensure_ascii=False, indent=2)

        return {
            "request_id": request_id,
            "playbook": name,
            "sha256": data["sha256"],
            "status": "PENDING",
            "published": False
        }


@mcp.tool()
def publication_status(request_id: str) -> dict:
    """Consulta o estado de uma solicitacao."""

    for directory in ("approved", "rejected", "pending"):

        try:
            record = read_publication_record(directory, request_id)
        except FileNotFoundError:
            continue

        return {
            "request_id": request_id,
            "playbook": record.get("playbook"),
            "sha256": record.get("sha256"),
            "created_at": record.get("created_at"),
            "status": directory.upper(),
            "trusted_record": directory != "pending"
        }

    return {
        "request_id": request_id,
        "status": "NOT_FOUND"
    }


@mcp.tool()
def publication_history(limit: int = 20) -> dict:
    """Consulta registros oficiais de publicacao."""

    limit = max(1, min(limit, 100))
    history = PUBLICATIONS / "history"
    records = []

    for path in sorted(
        history.glob("*.json"),
        reverse=True
    ):

        if not re.fullmatch(r"[a-f0-9]{32}", path.stem):
            continue

        record = read_publication_record("history", path.stem)

        records.append({
            "request_id": path.stem,
            "playbook": record.get("playbook"),
            "status": record.get("status"),
            "sha256": record.get("sha256"),
            "created_at": record.get("created_at")
        })

        if len(records) >= limit:
            break

    return {
        "total_returned": len(records),
        "records": records
    }



import ssl
import urllib.request
import urllib.error


class ProxmoxNoRedirect(urllib.request.HTTPRedirectHandler):

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def proxmox_get(endpoint):

    base_url = os.environ["PROXMOX_URL"].rstrip("/")
    token_id = os.environ["PROXMOX_TOKEN_ID"]
    token_secret = os.environ["PROXMOX_TOKEN_SECRET"]

    context = ssl.create_default_context(
        cafile=os.environ["PROXMOX_CA"]
    )

    request = urllib.request.Request(
        f"{base_url}/{endpoint}",
        headers={
            "Authorization": f"PVEAPIToken={token_id}={token_secret}",
            "Accept": "application/json"
        },
        method="GET"
    )

    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPSHandler(context=context),
        ProxmoxNoRedirect()
    )

    try:
        with opener.open(request, timeout=15) as response:
            raw = response.read(4194305)

            if len(raw) > 4194304:
                raise RuntimeError("Resposta muito grande")

            return json.loads(raw)["data"]

    except urllib.error.HTTPError as error:
        raise RuntimeError(
            f"Proxmox API HTTP {error.code}"
        ) from None

    except urllib.error.URLError:
        raise RuntimeError(
            "Falha de comunicacao com Proxmox API"
        ) from None


def proxmox_validate_node(node):

    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", node):
        raise ValueError("Node invalido")

    return node


def proxmox_fields(data, fields):
    return {
        key: data[key]
        for key in fields
        if key in data
    }


PROXMOX_GUEST_FIELDS = (
    "vmid", "name", "node", "type", "status",
    "cpu", "cpus", "maxcpu",
    "mem", "maxmem", "disk", "maxdisk",
    "uptime", "netin", "netout",
    "diskread", "diskwrite", "template"
)


@mcp.tool()
def proxmox_health() -> dict:
    """Consulta disponibilidade e versao do Proxmox."""

    data = proxmox_get("version")

    return {
        "status": "online",
        "access": "read-only",
        **proxmox_fields(
            data, ("version", "release", "repoid")
        )
    }


@mcp.tool()
def proxmox_nodes() -> list:
    """Lista nodes e utilizacao de recursos."""

    return [
        proxmox_fields(item, (
            "node", "status", "cpu", "maxcpu",
            "mem", "maxmem", "disk", "maxdisk",
            "uptime", "level"
        ))
        for item in proxmox_get("nodes")
    ]


@mcp.tool()
def proxmox_vms(node: str = "pe") -> list:
    """Lista maquinas virtuais QEMU."""

    node = proxmox_validate_node(node)

    return [
        proxmox_fields(item, PROXMOX_GUEST_FIELDS)
        for item in proxmox_get(f"nodes/{node}/qemu")
    ]


@mcp.tool()
def proxmox_lxc(node: str = "pe") -> list:
    """Lista containers LXC."""

    node = proxmox_validate_node(node)

    return [
        proxmox_fields(item, PROXMOX_GUEST_FIELDS)
        for item in proxmox_get(f"nodes/{node}/lxc")
    ]


@mcp.tool()
def proxmox_storage(node: str = "pe") -> list:
    """Consulta capacidade e disponibilidade dos storages."""

    node = proxmox_validate_node(node)
    result = []

    for item in proxmox_get(f"nodes/{node}/storage"):

        record = proxmox_fields(item, (
            "storage", "type", "active",
            "enabled", "shared", "content",
            "total", "used", "avail"
        ))

        total = item.get("total", 0)
        used = item.get("used", 0)

        if total > 0:
            record["used_percent"] = round(
                used / total * 100, 2
            )

        result.append(record)

    return result


@mcp.tool()
def proxmox_resources(node: str = "pe") -> dict:
    """Consulta recursos do node e inventario de guests."""

    node = proxmox_validate_node(node)

    status = proxmox_get(f"nodes/{node}/status")

    resources = [
        proxmox_fields(item, PROXMOX_GUEST_FIELDS)
        for item in proxmox_get("cluster/resources")
        if item.get("node") == node
        and item.get("type") in ("qemu", "lxc")
    ]

    return {
        "node": node,
        "host": proxmox_fields(status, (
            "cpu", "cpuinfo", "memory", "swap",
            "rootfs", "uptime", "loadavg",
            "kversion", "pveversion"
        )),
        "total_guests": len(resources),
        "running": sum(
            item.get("status") == "running"
            for item in resources
        ),
        "guests": resources
    }


@mcp.tool()
def proxmox_guest_details(
    vmid: int,
    guest_type: str = "lxc",
    node: str = "pe"
) -> dict:
    """Consulta estado e metricas de uma VM ou LXC."""

    node = proxmox_validate_node(node)

    if guest_type not in ("qemu", "lxc"):
        raise ValueError("Tipo deve ser qemu ou lxc")

    if not 100 <= vmid <= 999999999:
        raise ValueError("VMID invalido")

    data = proxmox_get(
        f"nodes/{node}/{guest_type}/{vmid}/status/current"
    )

    return {
        **proxmox_fields(
            data, PROXMOX_GUEST_FIELDS + (
                "swap", "maxswap", "ha",
                "qmpstatus", "pid"
            )
        ),
        "node": node,
        "vmid": vmid,
        "type": guest_type
    }



import base64
import urllib.parse


class PatchMonNoRedirect(urllib.request.HTTPRedirectHandler):

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def patchmon_get(endpoint):

    base_url = os.environ["PATCHMON_URL"].rstrip("/")
    key = os.environ["PATCHMON_TOKEN_KEY"]
    secret = os.environ["PATCHMON_TOKEN_SECRET"]

    credentials = base64.b64encode(
        f"{key}:{secret}".encode()
    ).decode()

    request = urllib.request.Request(
        f"{base_url}/{endpoint}",
        headers={
            "Authorization": f"Basic {credentials}",
            "Accept": "application/json"
        },
        method="GET"
    )

    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        PatchMonNoRedirect()
    )

    try:
        with opener.open(request, timeout=15) as response:
            raw = response.read(8388609)

            if len(raw) > 8388608:
                raise RuntimeError("Resposta muito grande")

            return json.loads(raw)

    except urllib.error.HTTPError as error:
        raise RuntimeError(
            f"PatchMon API HTTP {error.code}"
        ) from None

    except urllib.error.URLError:
        raise RuntimeError(
            "Falha de comunicacao com PatchMon"
        ) from None


def patchmon_validate_host(host_id):

    if not re.fullmatch(
        r"[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-"
        r"[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-"
        r"[a-fA-F0-9]{12}", host_id
    ):
        raise ValueError("UUID do host invalido")

    return host_id


def patchmon_fields(data, fields):

    return {
        key: data[key]
        for key in fields
        if key in data
    }


PATCHMON_HOST_FIELDS = (
    "id", "hostname", "friendly_name",
    "ip", "host_groups", "os_type",
    "os_version", "agent_version",
    "status", "last_update", "needs_reboot",
    "updates_count", "security_updates_count",
    "total_packages", "update_state"
)


PATCHMON_PACKAGE_FIELDS = (
    "id", "name", "current_version",
    "available_version", "is_security_update",
    "needs_update", "source"
)


@mcp.tool()
def patchmon_health() -> dict:
    """Verifica disponibilidade e autenticacao da API."""

    data = patchmon_get("hosts")

    return {
        "status": "online",
        "access": "read-only",
        "total_hosts": len(data["hosts"])
    }


@mcp.tool()
def patchmon_hosts() -> list:
    """Lista hosts monitorados e estatisticas de atualizacao."""

    data = patchmon_get("hosts?include=stats")

    return [
        patchmon_fields(host, PATCHMON_HOST_FIELDS)
        for host in data["hosts"]
    ]


@mcp.tool()
def patchmon_host_details(host_id: str) -> dict:
    """Consulta detalhes de um host pelo UUID."""

    host_id = patchmon_validate_host(host_id)

    data = patchmon_get(f"hosts/{host_id}/info")

    return patchmon_fields(
        data, PATCHMON_HOST_FIELDS + ("config_version",)
    )


@mcp.tool()
def patchmon_host_stats(host_id: str) -> dict:
    """Consulta estatisticas de pacotes e atualizacoes."""

    host_id = patchmon_validate_host(host_id)

    return patchmon_fields(
        patchmon_get(f"hosts/{host_id}/stats"),
        (
            "host_id", "total_installed_packages",
            "outdated_packages", "security_updates",
            "total_repos"
        )
    )


def patchmon_package_list(host_id, updates_only=False):

    host_id = patchmon_validate_host(host_id)

    endpoint = f"hosts/{host_id}/packages"

    if updates_only:
        endpoint += "?updates_only=true"

    return patchmon_get(endpoint)["packages"]


def patchmon_paginate(packages, limit, offset):

    limit = max(1, min(limit, 200))
    offset = max(0, offset)

    selected = packages[offset:offset + limit]

    return {
        "total": len(packages),
        "offset": offset,
        "returned": len(selected),
        "has_more": offset + len(selected) < len(packages),
        "packages": [
            patchmon_fields(pkg, PATCHMON_PACKAGE_FIELDS)
            for pkg in selected
        ]
    }


@mcp.tool()
def patchmon_packages(
    host_id: str,
    limit: int = 100,
    offset: int = 0
) -> dict:
    """Lista pacotes instalados com paginacao local."""

    return patchmon_paginate(
        patchmon_package_list(host_id),
        limit, offset
    )


@mcp.tool()
def patchmon_pending_updates(
    host_id: str,
    limit: int = 100,
    offset: int = 0
) -> dict:
    """Lista pacotes com atualizacoes disponiveis."""

    return patchmon_paginate(
        patchmon_package_list(host_id, True),
        limit, offset
    )


@mcp.tool()
def patchmon_security_updates(
    host_id: str,
    limit: int = 100,
    offset: int = 0
) -> dict:
    """Lista atualizacoes classificadas como seguranca."""

    packages = patchmon_package_list(host_id, True)

    if any("is_security_update" not in pkg for pkg in packages):
        raise RuntimeError(
            "API nao retornou classificacao de seguranca"
        )

    security = [
        pkg for pkg in packages
        if pkg["is_security_update"] is True
    ]

    return patchmon_paginate(security, limit, offset)


@mcp.tool()
def patchmon_update_summary() -> dict:
    """Consolida atualizacoes e necessidade de reboot."""

    hosts = patchmon_get("hosts?include=stats")["hosts"]

    updates = [
        host.get("updates_count") for host in hosts
    ]

    security = [
        host.get("security_updates_count") for host in hosts
    ]

    def total_known(values):
        if any(type(value) is not int for value in values):
            return None
        return sum(values)

    return {
        "total_hosts": len(hosts),
        "pending_updates": total_known(updates),
        "security_updates": total_known(security),
        "hosts_needing_reboot": [
            host.get("friendly_name") or host.get("hostname")
            for host in hosts
            if host.get("needs_reboot") is True
        ],
        "hosts": [
            patchmon_fields(host, PATCHMON_HOST_FIELDS)
            for host in hosts
        ]
    }



import re
import json
import urllib.request
import urllib.error


class SemaphoreTaskNoRedirect(urllib.request.HTTPRedirectHandler):

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def semaphore_task_get(endpoint):
    return semaphore_get(f"project/1/{endpoint}")


def semaphore_valid_task_id(task_id):

    if type(task_id) is not int or task_id < 1:
        raise ValueError("Task ID invalido")

    return task_id


def semaphore_task_fields(task):

    fields = (
        "id", "template_id", "status",
        "created", "start", "end",
        "user_id", "inventory_id"
    )

    return {
        field: task[field]
        for field in fields
        if field in task
    }


@mcp.tool()
def semaphore_task_history(limit: int = 20) -> dict:
    """Consulta historico recente do projeto Ansible Homelab."""

    limit = max(1, min(limit, 100))

    tasks = semaphore_task_get("tasks/last")

    if not isinstance(tasks, list):
        raise RuntimeError("Formato inesperado do historico")

    tasks = sorted(
        tasks,
        key=lambda task: task.get("id", 0),
        reverse=True
    )

    return {
        "project_id": 1,
        "returned": min(limit, len(tasks)),
        "tasks": [
            semaphore_task_fields(task)
            for task in tasks[:limit]
        ]
    }


@mcp.tool()
def semaphore_task_status(task_id: int) -> dict:
    """Consulta status de uma tarefa Semaphore."""

    task_id = semaphore_valid_task_id(task_id)

    task = semaphore_task_get(f"tasks/{task_id}")

    if not isinstance(task, dict):
        raise RuntimeError("Formato inesperado da tarefa")

    return semaphore_task_fields(task)


@mcp.tool()
def semaphore_task_logs(task_id: int) -> dict:
    """Consulta resumo seguro dos resultados Ansible de uma tarefa."""

    task_id = semaphore_valid_task_id(task_id)

    output = semaphore_task_get(
        f"tasks/{task_id}/output"
    )

    if not isinstance(output, list):
        raise RuntimeError("Formato inesperado dos logs")

    recaps = []

    pattern = re.compile(
        r"^([a-zA-Z0-9_.-]{1,253})\s*:\s*"
        r"ok=(\d+)\s+changed=(\d+)\s+"
        r"unreachable=(\d+)\s+failed=(\d+)\s+"
        r"skipped=(\d+)\s+rescued=(\d+)\s+"
        r"ignored=(\d+)$"
    )

    for item in output:

        if not isinstance(item, dict):
            continue

        text = item.get("output", "")

        if not isinstance(text, str):
            continue

        for line in text.splitlines():

            match = pattern.fullmatch(re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", line).strip())

            if match:
                values = match.groups()

                recaps.append({
                    "host": values[0],
                    "ok": int(values[1]),
                    "changed": int(values[2]),
                    "unreachable": int(values[3]),
                    "failed": int(values[4]),
                    "skipped": int(values[5]),
                    "rescued": int(values[6]),
                    "ignored": int(values[7])
                })

    return {
        "task_id": task_id,
        "output_entries": len(output),
        "recap_found": bool(recaps),
        "recaps": recaps[-200:],
        "raw_logs_exposed": False
    }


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
