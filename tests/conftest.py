"""Prepara uma cópia do site pra teste e abre o app num Chrome sem tela.
A cópia ganha um "gancho" (window.__t) pra os testes mexerem por dentro; o site de verdade não muda."""
import functools, http.server, json, os, re, shutil, socket, threading
import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIM = "  setTimeout(maybeTut,1500);\n})();\n}\n</script>"
GANCHO = ("window.__t={get S(){return S},set S(v){S=v},mergeState,render,renderCorpo,"
          "setTab:v=>{tab=v},setSub:v=>{corpoSub=v},setOpen:v=>{open=v},setMe:v=>{me=v},"
          "sheet,closeSheet,lockSheet,foodSheet,fEdit,fDay,dobGord,previsao,blkOn,msgHTML,"
          "setKg,exVol,logWorkout,labFlag,ideiaSheet,wlProcess,maybeTut,tutList,swapToday,swapRestore,swapBack,hojeDay,myDatesArr,chInfo,habToggle,habBox,habConvert,terms,challengesHTML,chSheet,setSoc:v=>{soc=v},ptsSheet,isCardio,myScore,bodyNow,bodyWeeks,checkAch,MPARTS,musclesOf,muscleWeek,bodySVG,pushTest,startTimer,alarmOn,alarmOff,alarmAtivo:()=>!!alT,alarmeSheet,alVozOk:()=>!!alBuf,startSess,closeSess,setCur:v=>{cur=v},get X(){return X}};\n")


@pytest.fixture(scope="session")
def site(tmp_path_factory):
    d = tmp_path_factory.mktemp("site")
    for n in os.listdir(RAIZ):
        if n.startswith(".") or n in ("tests", "android"):
            continue
        src = os.path.join(RAIZ, n)
        (shutil.copytree if os.path.isdir(src) else shutil.copy)(src, os.path.join(d, n))
    p = os.path.join(d, "index.html")
    s = open(p, encoding="utf-8").read()
    assert s.count(FIM) == 1, "o fim do script principal mudou: atualize FIM em tests/conftest.py"
    s = s.replace(FIM, "  setTimeout(maybeTut,1500);\n})();\n" + GANCHO + "}\n</script>")
    open(p, "w", encoding="utf-8").write(s)
    sock = socket.socket(); sock.bind(("127.0.0.1", 0)); porta = sock.getsockname()[1]; sock.close()
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(d))
    h.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", porta), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{porta}"
    srv.shutdown()


@pytest.fixture
def app(site, browser):
    """Página com o app aberto em modo instalado, sem login e sem internet de fora."""
    ctx = browser.new_context(viewport={"width": 390, "height": 820}, has_touch=True, is_mobile=True)
    ctx.add_init_script("localStorage.setItem('mt-conf',JSON.stringify({pol:99,idade:'18+',sexo:'m',saude:true}));localStorage.setItem('mt-tut','99')")
    externos = []
    def bloqueia(route):
        externos.append(route.request.url); route.abort()
    ctx.route(re.compile(r"^https?://(?!127\.0\.0\.1).*"), bloqueia)
    pg = ctx.new_page()
    pg.erros = []
    pg.on("pageerror", lambda e: pg.erros.append(str(e)))
    pg.externos = externos
    pg.goto(site + "/?app=1")
    pg.wait_for_function("window.__t&&window.__t.S")
    pg.evaluate("document.documentElement.classList.remove('mt-land');document.documentElement.classList.add('mt-app','mt-in')")
    # sem login nos testes: a tela de entrar às vezes aparece depois e cobre os botões
    pg.add_style_tag(content="#login{display:none!important}")
    yield pg
    ctx.close()
