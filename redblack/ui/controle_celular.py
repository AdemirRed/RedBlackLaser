"""Controle pelo celular: página web na rede da casa para acompanhar o corte, pausar, continuar, PARAR, mover o
cabeçote e ver a câmera. Tudo passa pela MESMA conexão e pelas mesmas funções dos botões do PC (mesmas travas):
o que aparece no celular é o que está no PC.

Segurança: só responde com o PIN mostrado no PC (6 dígitos, novo a cada vez que liga); depois de muitos PINs errados
recusa tudo por 5 minutos. Mover continua exigindo "Liberar controle da máquina" no PC, e mover com trabalho em
andamento é recusado pela conexão (igual no PC). Iniciar trabalho NÃO existe pelo celular: alguém deve estar na máquina.

O servidor HTTP roda numa thread; os comandos entram numa fila e são executados na thread da interface (QTimer).
"""
import hmac
import json
import queue
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from PySide6.QtCore import QBuffer, QObject, QTimer

from .. import conexao as cx

PORTA = 8766
PASSOS = (0.1, 1.0, 10.0, 50.0)
MAX_ERROS, BLOQUEIO_S = 20, 300


def ip_local():
    """IP deste PC na rede da casa (UDP sem enviar nada só escolhe a interface de saída)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return socket.gethostbyname(socket.gethostname())
    finally:
        s.close()


class ControleCelular(QObject):
    def __init__(self, janela, porta=PORTA):
        super().__init__(janela)
        self.j = janela
        self.pin = f"{secrets.randbelow(10 ** 6):06d}"
        self.estado_json = b"{}"
        self.jpeg, self._img, self._t_jpeg = b"", None, 0.0
        self._cmds = queue.Queue()
        self._erros, self._bloqueado_ate = 0, 0.0
        self._trava = threading.Lock()
        self.timer = QTimer(self, interval=150, timeout=self._passo)
        self.timer.start()
        self._passo()
        dono = self

        class Pedido(BaseHTTPRequestHandler):
            def _pin_ok(self):
                pin = self.headers.get("X-PIN") or parse_qs(urlparse(self.path).query).get("k", [""])[0]
                return dono.conferir_pin(pin)

            def _resp(self, codigo, corpo=b"", tipo="application/json"):
                self.send_response(codigo)
                self.send_header("Content-Type", tipo)
                self.send_header("Content-Length", str(len(corpo)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(corpo)

            def do_GET(self):
                rota = urlparse(self.path).path
                if rota == "/":
                    return self._resp(200, PAGINA.encode("utf-8"), "text/html; charset=utf-8")
                if not self._pin_ok():
                    return self._resp(401, b'{"erro":"PIN"}')
                if rota == "/estado":
                    return self._resp(200, dono.estado_json)
                if rota == "/camera.jpg":
                    return self._resp(200, dono.jpeg, "image/jpeg") if dono.jpeg else self._resp(404)
                self._resp(404)

            def do_POST(self):
                if urlparse(self.path).path != "/cmd":
                    return self._resp(404)
                if not self._pin_ok():
                    return self._resp(401, b'{"erro":"PIN"}')
                try:
                    n = min(int(self.headers.get("Content-Length", 0)), 1000)
                    cmd = validar(json.loads(self.rfile.read(n) or b"{}"))
                except (ValueError, TypeError):
                    return self._resp(400, b'{"erro":"comando"}')
                dono._cmds.put(cmd)
                self._resp(200, b'{"ok":true}')

            def log_message(self, *_):  # o .exe não tem console
                pass

        self.servidor = ThreadingHTTPServer(("", porta), Pedido)
        self.servidor.daemon_threads = True
        self.porta = self.servidor.server_address[1]
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()

    @property
    def endereco(self):
        return f"http://{ip_local()}:{self.porta}/"

    def conferir_pin(self, pin):
        with self._trava:
            agora = time.monotonic()
            if agora < self._bloqueado_ate:
                return False
            if hmac.compare_digest(str(pin), self.pin):
                self._erros = 0
                return True
            self._erros += 1
            if self._erros >= MAX_ERROS:
                self._erros, self._bloqueado_ate = 0, agora + BLOQUEIO_S
            return False

    def parar(self):
        self.timer.stop()
        self.servidor.shutdown()
        self.servidor.server_close()

    # ---------- thread da interface ----------
    def quadro(self, img):
        """Câmera do RedBlack mandou um quadro: guarda; o JPEG sai no máximo ~4 por segundo."""
        self._img = img

    def _passo(self):
        while not self._cmds.empty():
            self.executar(self._cmds.get())
        if self._img is not None and time.monotonic() - self._t_jpeg > 0.25:
            self._t_jpeg = time.monotonic()
            img = self._img.scaledToWidth(min(self._img.width(), 960))
            buf = QBuffer()
            buf.open(QBuffer.WriteOnly)
            img.save(buf, "JPG", 75)
            self.jpeg = bytes(buf.data())
        self.estado_json = json.dumps(self.estado()).encode("utf-8")

    def estado(self):
        c = self.j.conexao
        d = {"conexao": c.estado if c else cx.DESCONECTADO, "controle": bool(c and c.controle),
             "trabalho": c.trabalho if c else cx.TRABALHO_PARADO, "progresso": 0.0, "linha": 0, "total": 0,
             "maquina": "", "pos": None, "alarme": False, "camera": bool(self.jpeg),
             "msg": self.j.statusBar().currentMessage()}
        if c:
            d.update(progresso=round(c.progresso, 4), linha=c.trabalho_ok, total=len(c._job))
            if c.status is not None:
                d.update(maquina=c.status.estado, alarme=c.status.em_alarme)
            p = c.posicao
            d["pos"] = [round(p[0], 2), round(p[1], 2)] if p else None
        return d

    def executar(self, cmd):
        """Mesmas funções dos botões do PC: as mensagens (e recusas) aparecem na barra de status e no celular."""
        j, c, acao = self.j, self.j.conexao, cmd["acao"]
        if acao == "parar":
            j._parar_maquina()
        elif c is None or c.estado != cx.CONECTADO:
            j.statusBar().showMessage("Celular: a máquina não está conectada.")
        elif acao == "pausar":
            if c.trabalho == cx.TRABALHO_RODANDO:
                c.pausar()
                j.statusBar().showMessage("Pausado pelo celular (o laser apaga na pausa).")
        elif acao == "retomar":
            if c.trabalho == cx.TRABALHO_PAUSADO:
                j._comando_maquina(lambda c: c.retomar(), "Retomado pelo celular.")
        elif acao == "jog":
            j._mover_cabecote((cmd["dx"], cmd["dy"]), cmd["passo"])
        elif acao == "origem":
            j._mover_cabecote(None)
        elif acao == "parar_jog":
            c.parar_jog()
        j._atualizar_maquina()


def validar(d):
    """Só os comandos conhecidos, com valores dentro do permitido (o celular é um aparelho da rede, não confiável)."""
    acao = d.get("acao")
    if acao in ("parar", "pausar", "retomar", "origem", "parar_jog"):
        return {"acao": acao}
    if acao == "jog":
        dx, dy, passo = int(d.get("dx", 0)), int(d.get("dy", 0)), float(d.get("passo", 0))
        if dx in (-1, 0, 1) and dy in (-1, 0, 1) and (dx or dy) and passo in PASSOS:
            return {"acao": "jog", "dx": dx, "dy": dy, "passo": passo}
    raise ValueError(acao)


PAGINA = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>RedBlack Laser — celular</title>
<style>
:root{color-scheme:dark}*{box-sizing:border-box}
body{margin:0;font:16px system-ui,sans-serif;background:#121212;color:#eee;padding:12px;max-width:560px;margin:auto}
h1{font-size:18px;margin:4px 0 10px;color:#e53935}
.card{background:#1e1e1e;border-radius:12px;padding:12px;margin-bottom:12px}
.linha{display:flex;justify-content:space-between;margin:3px 0}.rot{color:#aaa}
.barra{height:14px;background:#333;border-radius:7px;overflow:hidden;margin-top:8px}
.barra div{height:100%;width:0;background:#e53935;transition:width .4s}
button{font:inherit;font-weight:600;border:0;border-radius:12px;padding:16px 8px;color:#fff;background:#333;
 touch-action:manipulation;min-height:56px}
button:active{filter:brightness(1.3)}button:disabled{opacity:.35}
.acoes{display:grid;grid-template-columns:1fr 1fr;gap:10px}
#parar{grid-column:1/3;background:#c62828;font-size:22px;min-height:72px}
#pausar{background:#ef6c00}#retomar{background:#2e7d32}
.pad{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;max-width:300px;margin:auto}
.passos{display:flex;gap:6px;justify-content:center;margin-bottom:10px}
.passos button{min-height:40px;padding:8px 12px}.passos .sel{background:#e53935}
#cam{width:100%;border-radius:8px;display:block;background:#000}
#msg{color:#ffb74d;min-height:20px;font-size:14px}
.alarme{color:#ff5252;font-weight:700}
#login{display:none}input{font:inherit;font-size:28px;width:100%;padding:10px;border-radius:10px;border:1px solid #555;
 background:#000;color:#fff;text-align:center;letter-spacing:6px}
</style></head><body>
<h1>RedBlack Laser</h1>
<div id="login" class="card"><p>Digite o PIN mostrado no PC (Ferramentas › Controle pelo celular):</p>
<input id="pin" inputmode="numeric" maxlength="6" autocomplete="off" aria-label="PIN">
<p><button id="entrar" style="width:100%">Entrar</button></p></div>
<div id="app" style="display:none">
<div class="card" aria-live="polite">
<div class="linha"><span class="rot">Máquina</span><span id="conexao">—</span></div>
<div class="linha"><span class="rot">Estado</span><span id="maquina">—</span></div>
<div class="linha"><span class="rot">Trabalho</span><span id="trabalho">—</span></div>
<div class="linha"><span class="rot">Posição</span><span id="pos">—</span></div>
<div class="barra" role="progressbar" aria-label="Progresso"><div id="prog"></div></div>
<div class="linha"><span class="rot" id="linhas"></span><span id="pct"></span></div>
<div id="msg"></div></div>
<div class="card acoes">
<button id="parar">■ PARAR</button>
<button id="pausar">❚❚ Pausar</button><button id="retomar">▶ Continuar</button></div>
<div class="card"><img id="cam" alt="Câmera da máquina"><p id="semcam" class="rot" style="margin:6px 0 0">
Sem câmera: abra a Câmera no RedBlack (Fundo ao vivo mantém ligada).</p></div>
<div class="card"><div class="rot" style="text-align:center;margin-bottom:6px">Mover o cabeçote (laser desligado)</div>
<div class="passos" id="passos"></div>
<div class="pad">
<span></span><button data-d="0,1" aria-label="Para trás">▲</button><span></span>
<button data-d="-1,0" aria-label="Esquerda">◀</button><button id="origem" aria-label="Ir para a origem">⌂</button>
<button data-d="1,0" aria-label="Direita">▶</button>
<span></span><button data-d="0,-1" aria-label="Para frente">▼</button><span></span></div>
<p id="travado" class="rot" style="text-align:center"></p></div></div>
<script>
let PIN=localStorage.getItem("rbpin")||"",passo=10,camOcupada=false;
const $=id=>document.getElementById(id);
function login(){ $("login").style.display="block"; $("app").style.display="none"; }
$("entrar").onclick=()=>{PIN=$("pin").value.trim();localStorage.setItem("rbpin",PIN);atualizar();};
async function cmd(c){ try{ const r=await fetch("/cmd",{method:"POST",headers:{"X-PIN":PIN,"Content-Type":"application/json"},
 body:JSON.stringify(c)}); if(r.status==401) login(); }catch(e){ $("msg").textContent="Sem conexão com o PC."; } }
$("parar").onclick=()=>cmd({acao:"parar"});
$("pausar").onclick=()=>cmd({acao:"pausar"});
$("retomar").onclick=()=>cmd({acao:"retomar"});
$("origem").onclick=()=>cmd({acao:"origem"});
document.querySelectorAll("[data-d]").forEach(b=>b.onclick=()=>{const [dx,dy]=b.dataset.d.split(",").map(Number);
 cmd({acao:"jog",dx,dy,passo});});
[0.1,1,10,50].forEach(p=>{const b=document.createElement("button");b.textContent=String(p).replace(".",",")+" mm";
 b.onclick=()=>{passo=p;marcar();};b.dataset.p=p;$("passos").appendChild(b);});
function marcar(){document.querySelectorAll("#passos button").forEach(b=>b.classList.toggle("sel",+b.dataset.p===passo));}
marcar();
async function atualizar(){
 try{ const r=await fetch("/estado",{headers:{"X-PIN":PIN}});
  if(r.status==401){ login(); return; }
  const e=await r.json(); $("login").style.display="none"; $("app").style.display="block";
  $("conexao").textContent=e.conexao+(e.controle?" · controle liberado":"");
  $("maquina").textContent=e.maquina||"—"; $("maquina").className=e.alarme?"alarme":"";
  $("trabalho").textContent=e.trabalho;
  $("pos").textContent=e.pos?("X "+e.pos[0].toFixed(1)+"  Y "+e.pos[1].toFixed(1)+" mm"):"—";
  const pct=Math.round(e.progresso*1000)/10; $("prog").style.width=pct+"%";
  $("pct").textContent=e.total?pct.toString().replace(".",",")+" %":"";
  $("linhas").textContent=e.total?("linha "+e.linha+" de "+e.total):"";
  $("msg").textContent=e.msg||"";
  const rodando=e.trabalho=="Rodando",pausado=e.trabalho=="Pausado",ok=e.conexao=="Conectado";
  $("pausar").disabled=!rodando; $("retomar").disabled=!pausado;
  const mover=ok&&e.controle&&!rodando&&!pausado;
  document.querySelectorAll(".pad button").forEach(b=>b.disabled=!mover);
  $("travado").textContent=!ok?"Máquina desconectada.":!e.controle?"Para mover: \\"Liberar controle\\" no PC.":
   (rodando||pausado)?"Mover só com o trabalho parado (pare antes).":"";
  $("semcam").style.display=e.camera?"none":"block"; $("cam").style.display=e.camera?"block":"none";
  if(e.camera&&!camOcupada){ camOcupada=true; const i=new Image();
   i.onload=()=>{$("cam").src=i.src;camOcupada=false;}; i.onerror=()=>camOcupada=false;
   i.src="/camera.jpg?k="+encodeURIComponent(PIN)+"&t="+Date.now(); }
 }catch(err){ $("msg").textContent="Sem conexão com o PC."; }
}
setInterval(atualizar,500); atualizar();
</script></body></html>
"""
