"""Install and connect the agents used by the hosted board."""

import errno
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from tempfile import NamedTemporaryFile
from urllib.parse import parse_qs, urlsplit


PACKAGES = {
    "codex": "@openai/codex@0.174.0",
    "claude": "@anthropic-ai/claude-code@2.1.336",
    "opencode": "@opencode/cli@2.4.4",
}
LABELS = {"codex": "Codex", "claude": "Claude Code", "opencode": "OpenCode"}
SLUG = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}")
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
URL = re.compile(r"""https://[^\s<>"'\x1b]+""")
DEVICE_CODE = re.compile(r"(?<![A-Z0-9-])[A-Z0-9]{4,8}-[A-Z0-9]{4,8}(?![A-Z0-9-])")
PROBE_TTL = 15
JOB_TIMEOUT = 15 * 60


@dataclass
class Job:
    agent: str
    action: str
    state: str = "running"
    link: str = ""
    code: str = ""
    terminal: int = -1
    sent: bool = False
    cancelled: threading.Event = field(default_factory=threading.Event)


def has_opencode_credentials(value):
    if isinstance(value, dict):
        return bool(value.get("credential")) or any(has_opencode_credentials(item) for item in value.values())
    return isinstance(value, list) and any(has_opencode_credentials(item) for item in value)


class Agents:
    def __init__(self, data):
        self.prefix = data / ".agent-cli"
        self.opencode_config = data / ".agent-config" / "opencode.json"
        self.lock = threading.RLock()
        self.job = None
        self.cache = {}
        self.worker = None

    @property
    def supported(self):
        return sys.platform.startswith("linux") and os.geteuid() != 0

    def environment(self):
        env = {**os.environ, "PATH": os.pathsep.join((str(self.prefix / "bin"), os.environ.get("PATH", "")))}
        if self.opencode_config.is_file() or not env.get("OPENCODE_CONFIG"):
            env["OPENCODE_CONFIG"] = str(self.opencode_config)
        return env

    def save_opencode_config(self, content):
        if not self.supported:
            raise ValueError("La gestión de agentes requiere Linux y una cuenta sin privilegios.")
        try:
            config = json.loads(content)
            encoded = json.dumps(config, allow_nan=False).encode("utf-8")
        except (ValueError, RecursionError):
            raise ValueError("El archivo debe contener JSON válido.") from None
        if not isinstance(config, dict):
            raise ValueError("La configuración de OpenCode debe ser un objeto JSON.")
        with self.lock:
            if not self.executable("opencode"):
                raise ValueError("Instala OpenCode antes de cargar su configuración.")
            if self.job and self.job.state == "running":
                raise ValueError("Ya hay una operación de agentes en curso.")
            self.opencode_config.parent.mkdir(exist_ok=True, mode=0o700)
            pending = NamedTemporaryFile(dir=self.opencode_config.parent, delete=False)
            try:
                with pending:
                    pending.write(encoded)
                os.replace(pending.name, self.opencode_config)
            finally:
                if os.path.exists(pending.name):
                    os.unlink(pending.name)

    def executable(self, agent):
        return shutil.which(agent, path=self.environment()["PATH"])

    def available(self, name):
        with self.lock:
            return bool(self.executable(name)) and not (
                self.job and self.job.agent == name and self.job.state == "running")

    def probe(self, argv):
        try:
            return subprocess.run(argv, cwd=self.prefix, env=self.environment(), stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                  encoding="utf-8", errors="replace", timeout=5)
        except (OSError, subprocess.SubprocessError):
            return None

    def status(self, name):
        executable = self.executable(name)
        if not executable:
            return "", "Sin instalar"
        with self.lock:
            now = time.monotonic()
            cached = self.cache.get(name)
            if cached and cached[0] == executable and now - cached[1] < PROBE_TTL:
                return cached[2]
            if not self.supported or (self.job and self.job.state == "running"):
                return "", "Instalado"
        self.prefix.mkdir(exist_ok=True, mode=0o700)
        result = self.probe([executable, "--version"])
        version_match = re.search(r"\bv?(\d+\.\d+\.\d+(?:[-+][\w.-]+)?)\b", result.stdout) if result and result.returncode == 0 else None
        version = version_match[1] if version_match else ""
        command = {
            "codex": ["login", "status"],
            "claude": ["auth", "status"],
            "opencode": ["auth", "list", "--format", "json", "--standalone"],
        }[name]
        result = self.probe([executable, *command])
        ready = result is not None and result.returncode == 0
        if result is None:
            state = "Estado de conexión indisponible"
        elif name == "opencode" and ready:
            try:
                ready = has_opencode_credentials(json.loads(ANSI.sub("", result.stdout)))
                state = "Listo" if ready else "Sin credenciales guardadas"
            except ValueError:
                state = "Estado de conexión indisponible"
        else:
            state = "Listo" if ready else "Pendiente de conectar"
        with self.lock:
            self.cache[name] = (executable, now, (version, state))
        return version, state

    def view(self):
        with self.lock:
            if self.job is None:
                return None
            job = self.job
            return job.agent, job.action, job.state, job.link, job.code, job.terminal >= 0

    def start(self, name, action, provider="", method=""):
        if not self.supported:
            raise ValueError("La gestión de agentes requiere Linux y una cuenta sin privilegios.")
        if name not in PACKAGES or action not in {"install", "login"}:
            raise ValueError("Acción de agente desconocida.")
        with self.lock:
            if self.job and self.job.state == "running":
                raise ValueError("Ya hay una operación de agentes en curso.")
            executable = self.executable(name)
            if action == "install":
                if executable:
                    raise ValueError("Este agente ya está instalado.")
                npm = self.executable("npm")
                if not npm:
                    raise ValueError("Instala Node.js 22 o posterior con npm en el entorno del servidor y comprueba el PATH del servicio.")
                argv = [npm, "install", "--global", "--prefix", str(self.prefix), "--no-audit", "--no-fund",
                        "--registry", "https://registry.npmjs.org/", PACKAGES[name]]
            else:
                if not executable:
                    raise ValueError("Instala el agente antes de conectarlo.")
                if name == "opencode" and (not SLUG.fullmatch(provider) or not SLUG.fullmatch(method)):
                    raise ValueError("Indica el identificador del proveedor y del método de OpenCode.")
                argv = [executable, *{
                    "codex": ["login", "--device-auth"],
                    "claude": ["auth", "login"],
                    "opencode": ["auth", "login", provider, "--method", method, "--standalone"],
                }[name]]
            self.prefix.mkdir(exist_ok=True, mode=0o700)
            self.job = Job(name, action)
            self.worker = threading.Thread(target=self.run, args=(self.job, argv), daemon=True)
            self.worker.start()

    def cancel(self, name):
        with self.lock:
            if self.job and self.job.agent == name and self.job.state == "running":
                self.job.cancelled.set()

    def shutdown(self):
        with self.lock:
            worker = self.worker
            if self.job:
                self.job.cancelled.set()
        if worker:
            worker.join()

    def submit(self, name, value):
        if not re.fullmatch(r"[!-~]{0,2048}", value):
            raise ValueError("El código o la clave debe ocupar una sola línea.")
        with self.lock:
            job = self.job
            if not job or job.agent != name or job.terminal < 0 or job.cancelled.is_set():
                raise ValueError("El agente no está esperando una respuesta.")
            try:
                data = value.encode() + b"\r"
                if os.write(job.terminal, data) != len(data):
                    raise ValueError("No se pudo enviar la respuesta completa. Reinicia la conexión.")
            except OSError:
                raise ValueError("La sesión de inicio de sesión ya ha terminado.") from None
            job.sent = True

    def challenge(self, job, output):
        with self.lock:
            if job.sent:
                return
            for match in URL.finditer(output):
                link = match[0].rstrip(".,)]")
                try:
                    url = urlsplit(link)
                except ValueError:
                    continue
                if not url.hostname or url.username or url.password:
                    continue
                if job.agent == "codex" and (url.hostname != "auth.openai.com" or url.path != "/codex/device"):
                    continue
                if job.agent == "claude":
                    if not (url.hostname in {"claude.ai", "claude.com"}
                            or url.hostname.endswith((".claude.ai", ".claude.com", ".anthropic.com"))):
                        continue
                    if "oauth" not in url.path:
                        continue
                    # The manual URL can follow the browser URL, which uses a callback on the server.
                    if parse_qs(url.query).get("code") == ["true"]:
                        job.link = link
                        break
                if not job.link or link.startswith(job.link):
                    job.link = link
                if job.agent != "claude":
                    break
            if job.link and job.agent != "claude":
                # Device codes are displayed separately from the authorization URL.
                for line in output.splitlines():
                    if "https://" not in line and (match := DEVICE_CODE.search(line)):
                        job.code = match[0]
                        break

    def run(self, job, argv):
        import pty
        import termios

        terminal = slave = -1
        state = "failed"
        process = None
        try:
            interactive = job.action == "login" and job.agent != "codex"
            if job.action == "login":
                terminal, slave = pty.openpty()
                settings = termios.tcgetattr(slave)
                settings[3] &= ~(termios.ECHO | termios.ECHONL)
                termios.tcsetattr(slave, termios.TCSANOW, settings)
                os.set_blocking(terminal, False)
            process = subprocess.Popen(
                argv, cwd=self.prefix, env={**self.environment(), "BROWSER": "/bin/false", "TERM": "dumb"},
                stdin=slave if interactive else subprocess.DEVNULL,
                stdout=slave if slave >= 0 else subprocess.DEVNULL, stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            if slave >= 0:
                os.close(slave)
                slave = -1
            with self.lock:
                job.terminal = terminal if interactive else -1
            deadline = time.monotonic() + JOB_TIMEOUT
            output = b""
            while process.poll() is None and not job.cancelled.is_set() and time.monotonic() < deadline:
                if terminal < 0 or not select.select([terminal], [], [], 0.2)[0]:
                    job.cancelled.wait(0.2)
                    continue
                try:
                    chunk = os.read(terminal, 4096)
                except OSError as error:
                    if error.errno not in (errno.EIO, errno.EAGAIN):
                        raise
                    job.cancelled.wait(0.2)
                    continue
                output = (output + chunk)[-16384:]
                self.challenge(job, ANSI.sub("", output.decode("utf-8", errors="replace")))
            if job.cancelled.is_set():
                state = "cancelled"
            elif process.returncode == 0:
                state = "done"
                if job.action == "install":
                    executable = self.executable(job.agent)
                    version = self.probe([executable, "--version"]) if executable else None
                    if not version or version.returncode != 0:
                        state = "failed"
            elif process.returncode is None:
                state = "expired"
        except OSError:
            pass
        finally:
            with self.lock:
                job.terminal = -1
            if process and process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
            for fd in (terminal, slave):
                if fd >= 0:
                    os.close(fd)
            with self.lock:
                job.link = job.code = ""
                job.state = state
                self.cache.pop(job.agent, None)
