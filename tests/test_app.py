"""Testes do Meu Treino. Rodam sozinhos no GitHub a cada atualização (Actions › Testes).
Regra de ouro: nenhum teste aqui pode aceitar perda de dados."""
import os, re, subprocess
import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = open(os.path.join(RAIZ, "index.html"), encoding="utf-8").read()


# ---------- arquivos ----------

def test_scripts_sem_erro_de_sintaxe(tmp_path):
    for i, js in enumerate(re.findall(r"<script>(.*?)</script>", INDEX, re.S)):
        f = tmp_path / f"s{i}.js"
        f.write_text(js, encoding="utf-8")
        r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
        assert r.returncode == 0, f"script {i} com erro:\n{r.stderr[:800]}"


def test_sw_guarda_arquivos_que_existem():
    sw = open(os.path.join(RAIZ, "sw.js"), encoding="utf-8").read()
    shell = re.search(r"const SHELL=\[(.*?)\];", sw).group(1)
    for f in re.findall(r"'\./([^']*)'", shell):
        if f:
            assert os.path.exists(os.path.join(RAIZ, f)), f"o sw.js manda guardar {f}, mas o arquivo não existe"


def test_versao_do_sw_sobe_quando_o_app_muda():
    """Se o index.html mudou no último envio, o sw.js também tem que mudar (senão a galera fica com a versão velha)."""
    r = subprocess.run(["git", "diff", "--name-only", "HEAD~1", "HEAD"], cwd=RAIZ, capture_output=True, text=True)
    if r.returncode != 0:
        pytest.skip("sem histórico do git aqui")
    mudou = set(r.stdout.split())
    if mudou & {"index.html", "app.js"}:
        assert "sw.js" in mudou, "index.html/app.js mudou mas a versão (V) do sw.js não subiu"


def test_fontes_estao_dentro_do_app():
    assert "fonts.googleapis.com" not in INDEX, "fonte do Google de novo: trava a abertura com internet ruim"


@pytest.mark.parametrize("arq", ["firestore.rules", "firestore-etapa2.rules"])
def test_regras_bem_formadas(arq):
    s = open(os.path.join(RAIZ, arq), encoding="utf-8").read()
    assert s.startswith("rules_version"), arq
    assert s.count("{") == s.count("}"), f"{arq}: chaves desbalanceadas"
    assert "match /reports/{id}" in s


# ---------- app aberto ----------

def test_abre_sem_erro_e_sem_buscar_fonte_de_fora(app):
    app.wait_for_timeout(800)
    assert app.erros == [], app.erros
    assert not [u for u in app.externos if "fonts.g" in u]


def test_junta_dados_sem_perder_nada(app):
    r = app.evaluate("""(()=>{const T=__t,base=JSON.parse(JSON.stringify(T.S)),A=JSON.parse(JSON.stringify(base)),B=JSON.parse(JSON.stringify(base));
      A.log=[{d:1,vol:1},{d:2,vol:2}];B.log=[{d:2,vol:2},{d:3,vol:3}];
      A.hist={x:[{d:1,kg:10}]};B.hist={x:[{d:2,kg:12}],y:[{d:3,kg:5}]};
      A.body=[{d:1,peso:80}];B.body=[{d:2,peso:79}];
      A.bio=[{id:'a',d:1,at:1},{id:'z',d:5,at:1}];B.bio=[{id:'b',d:2,at:1}];B.bioDel=['z'];
      A.sd={lab:[{id:'l1',d:1,at:1,itens:[]}],dob:[],pa:[{id:'p1',d:1,at:1}],fis:[]};B.sd={lab:[{id:'l2',d:2,at:1,itens:[]}],dob:[],pa:[{id:'p1',d:1,at:1},{id:'p2',d:2,at:1}],fis:[]};B.sdDel=['p1'];
      A.cfg.gseen={g:500};B.cfg.gseen={g:100,h:9};A.mod=1;B.mod=2;
      A.cfg.blk={u1:{on:true,at:5}};B.cfg.blk={u1:{on:false,at:2},u2:{on:true,at:1}};
      const M=T.mergeState(A,B),N=T.mergeState(B,A);
      const r=M=>({log:M.log.map(x=>x.d),hist:Object.keys(M.hist).sort().map(k=>k+M.hist[k].length),body:M.body.length,bio:M.bio.map(x=>x.id).sort(),
        lab:M.sd.lab.map(x=>x.id).sort(),pa:M.sd.pa.map(x=>x.id),gseen:M.cfg.gseen,blk:[M.cfg.blk.u1.on,M.cfg.blk.u2.on]});
      return [r(M),r(N)]})()""")
    for m in r:
        assert m["log"] == [1, 2, 3]
        assert m["hist"] == ["x2", "y1"]
        assert m["body"] == 2
        assert m["bio"] == ["a", "b"]           # 'z' foi apagado de propósito
        assert m["lab"] == ["l1", "l2"]
        assert m["pa"] == ["p2"]                # 'p1' foi apagado de propósito
        assert m["gseen"] == {"g": 500, "h": 9}  # leitura mais recente vence
        assert m["blk"] == [True, True]         # bloqueio mais recente vence


def test_peso_por_serie_vem_da_serie_anterior(app):
    app.evaluate("""(()=>{const S=__t.S,d=new Date().getDay();S.cfg.wu=false;S.cfg.mode='std';
      S.days[d]={name:'Teste',ex:[{id:'e1',name:'Supino reto',sets:3,reps:'10',kg:30,rest:0,note:'',done:[],dk:[],link:false,drop:0,dropPct:20}]};
      __t.setTab('hoje');__t.setOpen('e1');__t.render()})()""")
    ex = "__t.S.days[new Date().getDay()].ex[0]"
    app.click(force=True,selector='[data-a="set"][data-s="0"]')
    app.click(force=True,selector='[data-a="skg"][data-v="2.5"]')
    app.click(force=True,selector='[data-a="rep"]')
    app.click(force=True,selector='[data-a="set"][data-s="1"]')
    assert app.evaluate(ex + ".dk") == [32.5, 32.5]
    app.click(force=True,selector='[data-a="skg"][data-v="2.5"]')
    assert app.evaluate(ex + ".dk") == [32.5, 35]
    assert app.evaluate(f"__t.exVol({ex})") == 32.5 * 10 + 35 * 10
    assert app.erros == []


def test_contador_de_calorias_com_horario_e_edicao(app):
    app.evaluate("__t.S.food={};__t.setTab('corpo');__t.setSub('diet');__t.render()")
    app.evaluate("__t.foodSheet()")
    app.fill("#fhr", "12:30"); app.dispatch_event("#fhr", "change")
    app.fill("#fq", "arroz"); app.wait_for_timeout(150)
    app.click('#fres [data-fr="0"]', force=True); app.click("#fok", force=True)
    k = app.evaluate("Object.keys(__t.S.food)[0]")
    it = app.evaluate(f"__t.fDay('{k}')[0]")
    assert it["h"] == "12:30" and it["kcal"] > 0
    app.evaluate(f"__t.fEdit('{it['id']}')")
    g = float(app.input_value("#feg").replace(",", "."))
    app.fill("#feg", str(g * 2).replace(".", ",")); app.dispatch_event("#feg", "input")
    app.fill("#fe2", "13:10"); app.click("#feok", force=True)
    novo = app.evaluate(f"__t.fDay('{k}')[0]")
    assert novo["h"] == "13:10" and abs(novo["kcal"] - it["kcal"] * 2) <= 1
    assert app.erros == []


def _arrasta(app, x, y0, y1):
    cdp = app.context.new_cdp_session(app)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y0}]})
    for i in range(1, 11):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y0 + (y1 - y0) * i / 10}]})
        app.wait_for_timeout(25)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    app.wait_for_timeout(150)


def test_janela_fecha_arrastando_e_obrigatoria_nao(app):
    aberta = lambda: app.evaluate("document.getElementById('ov').classList.contains('on')")
    app.evaluate("""__t.sheet('<h2>Teste</h2><div style="height:260px"></div>')""")
    top = app.evaluate("document.getElementById('sheet').getBoundingClientRect().top")
    _arrasta(app, 195, top + 15, top + 50)
    assert aberta()
    _arrasta(app, 195, top + 15, top + 300)
    assert not aberta()
    app.evaluate("""__t.sheet('<h2>Travada</h2><div style="height:260px"></div>');__t.lockSheet(true)""")
    top = app.evaluate("document.getElementById('sheet').getBoundingClientRect().top")
    _arrasta(app, 195, top + 15, top + 300)
    assert aberta()
    app.evaluate("__t.lockSheet(false);__t.closeSheet()")


def test_aba_saude_abre_e_calcula(app):
    r = app.evaluate("""(()=>{const S=__t.S,D=864e5,n=Date.now();
      S.bio=[{id:'b1',d:n-60*D,gord:22,musc:35,peso:82},{id:'b2',d:n-10*D,gord:20,musc:36,peso:80}];
      S.sd={lab:[{id:'l',d:n,itens:[{nome:'Glicose',v:101,u:'mg/dL',min:70,max:99}]}],dob:[],pa:[],fis:[],meta:{k:'gord',alvo:15,at:n}};
      __t.setTab('corpo');__t.setSub('saude');__t.render();
      return {dob:__t.dobGord(3,'m',30,{peit:10,abd:20,coxa:15}),flag:__t.labFlag({v:101,min:70,max:99}),txt:document.getElementById('main').innerText}})()""")
    assert r["dob"] == 13.6
    assert r["flag"] == "alto"
    assert "Exame de sangue" in r["txt"] and "Meta" in r["txt"]
    assert app.erros == []


def test_bloqueio_esconde_mensagem(app):
    r = app.evaluate("""(()=>{__t.setMe('eu');const S=__t.S;S.cfg.blk={chato:{on:true,at:1,n:'Chato'}};
      return [__t.blkOn('chato'),__t.blkOn('amigo'),__t.msgHTML({by:'chato',k:'msg',text:'oi',at:1},false,true),__t.msgHTML({by:'amigo',nick:'Amigo',k:'msg',text:'oi',at:1},false,true).includes('oi')]})()""")
    assert r[0] is True and r[1] is False
    assert "escondida" in r[2]
    assert r[3] is True


def test_mandar_ideia_nao_perde_o_texto_ao_escolher_tema(app):
    app.evaluate("__t.ideiaSheet()")
    app.fill("#idT", "Queria ver o volume do mês")
    app.click('[data-it="Treino"]', force=True)
    assert app.input_value("#idT") == "Queria ver o volume do mês"
    assert app.evaluate("document.querySelector('[data-it=Treino]').classList.contains('on')")
    assert app.erros == []


def test_link_da_semana_troca_so_os_dias_do_link(app):
    r = app.evaluate("""(()=>{const S=__t.S;S.days[1]={name:'Meu treino de segunda',ex:[{id:'x',name:'Supino',sets:3,reps:'10',kg:40,rest:60,note:'',done:[],dk:[],link:false,drop:0,dropPct:20}]};
      const w={n:'Flexibilidade',w:{'3':{n:'Espacates',e:[['Borboleta sentada',2,'40 s',0,15]]},'6':{n:'Leve',e:[['Gato e vaca',2,'10',0,15],['Cobra',2,'20 s',0,15]]}}};
      const b=btoa(unescape(encodeURIComponent(JSON.stringify(w)))).replace(/\\+/g,'-').replace(/\\//g,'_').replace(/=+$/,'');
      localStorage.setItem('mt-wl',JSON.stringify({w:b,n:'Jean',at:Date.now()}));__t.wlProcess();return document.getElementById('sheet').innerText})()""")
    assert "Usar na minha semana" in r and "Quarta" in r and "Sábado" in r
    app.click("#wwOk", force=True)
    app.click("#cy", force=True)
    d = app.evaluate("__t.S.days.map(x=>x.name)")
    assert d[3] == "Espacates" and d[6] == "Leve"
    assert d[1] == "Meu treino de segunda"          # dia fora do link não muda
    assert app.evaluate("__t.S.prevDays[1].name") == "Meu treino de segunda"  # dá pra voltar
    assert app.evaluate("localStorage.getItem('mt-wl')") is None
    assert app.erros == []


def test_aulinha_curta_pra_quem_e_novo(app):
    """Quem é novo vê só o tour curto (sem pular passo); quem já usa vê só o que mudou."""
    pg = app
    assert pg.evaluate("__t.tutList(0).length") <= 13
    assert pg.evaluate("__t.tutList(10)[0][1]") == "O app mudou bastante"
    assert pg.evaluate("__t.tutList(39).length") == 1
    pg.evaluate("const _t=new Date().getDay();if(!__t.S.days[_t].ex.length)__t.S.days[_t].ex=[{id:'q1',name:'Supino reto',sets:3,reps:'10',kg:40,rest:90,note:'',done:[],link:false,drop:0,dropPct:20}];localStorage.setItem('mt-tut','0');__t.S.cfg.tut=0;__t.maybeTut()")
    pg.wait_for_selector("#tut.on", timeout=8000)
    vistos = []
    for _ in range(20):
        if not pg.evaluate("document.getElementById('tut').classList.contains('on')"):
            break
        vistos.append(pg.inner_text("#tut .tn"))
        c = pg.evaluate("(()=>{const h=document.querySelector('#tut .th');if(h.classList.contains('none'))return null;const r=h.getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()")
        pg.mouse.click(*(c or (195, 700)))
        pg.wait_for_timeout(500)
    total = pg.evaluate("__t.tutList(0).length")
    assert vistos == [f"{i} de {total}" for i in range(1, total + 1)], vistos
    assert not pg.erros


def test_trocar_exercicio_so_hoje_e_depois_volta(app):
    """Trocar só hoje não mexe no plano: depois de finalizar (ou no dia seguinte) o exercício de antes volta."""
    pg = app
    r = pg.evaluate("""()=>{const t=new Date().getDay(),S=__t.S;
      S.days[t].ex=[{id:'a1',name:'Supino reto',sets:3,reps:'10',kg:60,rest:90,note:'',done:[],link:false,drop:0,dropPct:20},
                    {id:'a2',name:'Crucifixo',sets:3,reps:'12',kg:14,rest:60,note:'',done:[],link:false,drop:0,dropPct:20}];
      __t.setTab('hoje');__t.render();
      __t.swapToday(0,{name:'Supino com halter'});
      const durante=S.days[t].ex.map(e=>e.name+(e.tmp?'*':''));
      S.swapT.date='2000-01-01';__t.render();
      const depois=S.days[t].ex.map(e=>e.name+(e.tmp?'*':''));
      return {durante,depois,kg:S.days[t].ex[0].kg,sobrou:!!S.swapT}}""")
    assert r["durante"] == ["Supino com halter*", "Crucifixo"]
    assert r["depois"] == ["Supino reto", "Crucifixo"]
    assert r["kg"] == 60 and not r["sobrou"]
    # finalizou hoje: volta na hora; e trocar de volta pro mesmo nome desfaz
    r2 = pg.evaluate("""()=>{const t=new Date().getDay(),S=__t.S;
      __t.swapToday(1,{name:'Voador'});const a=S.days[t].ex[1].name;
      __t.swapToday(1,{name:'Crucifixo'});const b=S.days[t].ex[1].name+(S.days[t].ex[1].tmp?'*':'');
      __t.swapToday(1,{name:'Voador'});S.swapT.fin=Date.now();__t.render();
      return [a,b,S.days[t].ex[1].name,!!S.swapT]}""")
    assert r2 == ["Voador", "Crucifixo", "Crucifixo", False]
    assert not pg.erros


def test_trocar_treino_de_hoje_nao_volta_sozinho(app):
    """O treino escolhido no "trocar" do Hoje fica salvo (sobrevive a recarregar o app) e vale só no dia."""
    pg = app
    r = pg.evaluate("""()=>{const t=new Date().getDay(),o=(t+2)%7,S=__t.S;S.days[o].ex=[{id:'z1',name:'Remada',sets:3,reps:'10',kg:40,rest:60,note:'',done:[],link:false,drop:0,dropPct:20}];
      S.cfg.hj={d:new Date().toISOString().slice(0,10),i:o};
      S.cfg.hj={d:'2000-01-01',i:o};const b=__t.hojeDay();
      delete S.cfg.hj;S.days[o].t0=Date.now()-600e3;const c=__t.hojeDay();delete S.days[o].t0;
      return {o,t,b,c}}""")
    assert r["b"] == r["t"]          # outro dia: volta pro treino do dia
    assert r["c"] == r["o"]          # treino começado em outro dia continua aparecendo
    # pelo menu "trocar": escolhe, recarrega a página e continua no escolhido
    pg.evaluate("const _t=new Date().getDay();if(!__t.S.days[_t].ex.length)__t.S.days[_t].ex=[{id:'q1',name:'Supino reto',sets:3,reps:'10',kg:40,rest:90,note:'',done:[],link:false,drop:0,dropPct:20}];__t.setTab('hoje');__t.render()")
    o = r["o"]
    pg.eval_on_selector('a[data-a="troca"]', 'e=>e.click()'); pg.eval_on_selector(f'[data-hd="{o}"]', 'e=>e.click()'); pg.wait_for_timeout(300)
    nome = pg.evaluate(f"__t.S.days[{o}].name")
    pg.reload(); pg.wait_for_function("window.__t&&window.__t.S")
    pg.evaluate("document.documentElement.classList.add('mt-app','mt-in');__t.setTab('hoje');__t.render()")
    assert pg.evaluate("__t.hojeDay()") == o
    assert nome in pg.inner_text('.tcard')


def test_dia_conta_pelo_inicio_do_treino(app):
    """Começou 23h e finalizou depois da meia-noite: o dia é o do começo (não some um dia)."""
    pg = app
    r = pg.evaluate("""()=>{const S=__t.S,q=new Date(2026,10,25,23,10).getTime(),fim=new Date(2026,10,26,0,40).getTime(),dia2=new Date(2026,10,26,22,0).getTime();
      S.log=[{d:fim,st:q,day:3,name:'A',n:1,sets:3,vol:0,min:90},{d:dia2,st:dia2-3600e3,day:4,name:'B',n:1,sets:3,vol:0,min:60},{d:new Date(2026,10,20,10).getTime(),day:5,name:'C',n:1,sets:1,vol:0,min:0}];
      return __t.myDatesArr()}""")
    assert r == ["2026-11-20", "2026-11-25", "2026-11-26"]
    pg.evaluate("__t.ptsSheet()")
    assert "dias de treino × 10" in pg.inner_text("#sheet")
    assert not pg.erros


def test_cardio_conta_tempo(app):
    pg = app
    r = pg.evaluate("""()=>{const t=new Date().getDay(),S=__t.S;
      S.days[t].ex=[{id:'c1',name:'Esteira',sets:3,reps:'25 min',kg:0,rest:60,note:'',done:[],link:false,drop:0,dropPct:20},
                    {id:'c2',name:'Caminhada lateral com elástico',sets:3,reps:'12',kg:0,rest:60,note:'',done:[],link:false,drop:0,dropPct:20}];
      __t.setTab('hoje');__t.setOpen('c1');__t.render();return [__t.isCardio(S.days[t].ex[0]),__t.isCardio(S.days[t].ex[1])]}""")
    assert r == [True, False]
    assert "25 min de cardio" in pg.inner_text("main")
    pg.eval_on_selector('.set.setc', 'e=>e.click()'); pg.wait_for_timeout(200)
    assert "Quanto tempo você fez?" in pg.inner_text("main")
    pg.eval_on_selector('button[data-a="rep"][data-n="30"]', 'e=>e.click()'); pg.wait_for_timeout(200)
    assert "✓ 30 min" in pg.inner_text("main")
    assert not pg.erros


def test_treino_curto_nao_conta_o_dia(app):
    """Treino com menos de 20 min (a partir da regra nova) não conta dia nem pontos; os antigos continuam valendo."""
    pg = app
    r = pg.evaluate("""()=>{const S=__t.S,n=Date.now(),velho=new Date(2026,9,10,10).getTime();
      const r0=1796353200000+86400e3;
      S.log=[{d:r0,st:r0-12*6e4,day:1,name:'A',n:1,sets:1,vol:0,min:12},
             {d:r0+86400e3,st:r0+86400e3-40*6e4,day:2,name:'B',n:1,sets:9,vol:0,min:40},
             {d:velho,st:velho-5*6e4,day:3,name:'C',n:1,sets:1,vol:0,min:5}];
      return __t.myDatesArr().length}""")
    assert r == 2


def test_desafio_corpo_inteiro(app):
    """Todas as partes pintadas na mesma semana: fecha o desafio, +20 pts e conquista."""
    pg = app
    r = pg.evaluate("""()=>{const S=__t.S,n=Date.now();S.log=[];S.hist={};S.mx={};S.ach={};S.achP={};
      const P=__t.MPARTS.filter(p=>!p[4]).map(p=>p[0]);  /* extras (canela) não entram na meta */
      P.slice(0,-1).forEach((k,i)=>{S.mx['ex '+k]={[k]:1};S.hist['h'+i]=[{d:n,n:'Ex '+k,kg:10,reps:[10]}]});
      const antes=__t.bodyNow().n,p0=__t.myScore().pts;
      const k=P[P.length-1];S.mx['ex '+k]={[k]:1};S.hist.hz=[{d:n,n:'Ex '+k,kg:10,reps:[10]}];
      const b=__t.bodyNow();__t.checkAch();
      return {tot:P.length,antes,depois:b.n,falta:b.miss.length,ganho:__t.myScore().pts-p0,sem:__t.bodyWeeks().length,ach:!!S.ach.cb1}}""")
    assert r["antes"] == r["tot"] - 1 and r["depois"] == r["tot"] and r["falta"] == 0
    assert r["ganho"] == 20 and r["sem"] == 1 and r["ach"]
    pg.evaluate("__t.setTab('corpo');__t.render()")
    assert "Desafio Corpo inteiro" in pg.inner_text("main")
    assert not pg.erros


def test_canela_e_agachamento_russo_mostram_o_que_trabalham(app):
    """Elevação de ponta de pé = canela (tibial), não panturrilha; agachamento russo (cossaco) pega adutor e glúteo forte.
    A canela pinta no boneco, mas não vira obrigação do "corpo inteiro" (não muda semanas e pontos já ganhos)."""
    r = app.evaluate("""()=>{const T=__t,S=T.S;
      const ps=T.musclesOf('Elevação de ponta de pé'),pp=T.musclesOf('Elevação na ponta dos pés'),ar=T.musclesOf('Agachamento russo');
      S.mx={'elevacao de ponta de pe':{gastro:1}};const velho=T.musclesOf('Elevação de ponta de pé');S.mx={};
      const outros=['Elevação tibial na parede','Tibialis raise','Flexão dorsal com elástico','Flexão dorsal na polia baixa','Flexão dorsal com Tib Bar','Dorsiflexão com anilha'].filter(n=>!T.musclesOf(n).tibial);
      return {ps,pp,ar,velho,outros,fd:T.musclesOf('Flexão dorsal'),body:T.bodyNow().miss.some(p=>p[0]==='tibial'),
        svg:(T.bodySVG?T.bodySVG(T.muscleWeek()):'')}}""")
    assert r["ps"] == {"tibial": 1} and r["velho"] == {"tibial": 1} and r["fd"] == {"tibial": 1}
    assert r["pp"].get("gastro") == 1
    assert r["outros"] == [], r["outros"]
    assert r["ar"].get("adutores") == 1 and r["ar"].get("glut_max") == 1 and r["ar"].get("quad_vl") == 1
    assert not r["body"]
    if r["svg"]:
        assert 'data-mp="tibial"' in r["svg"]


def test_series_marcadas_sem_internet_nao_somem_ao_reabrir(app):
    """Celular marcou séries e a nuvem ficou pra trás: ao juntar, as séries do celular ficam (antes o empate dava pra nuvem e zerava)."""
    r = app.evaluate("""(()=>{const T=__t,base=JSON.parse(JSON.stringify(T.S));
      const ex=()=>[{id:'e1',name:'Remada',sets:3,reps:'10',kg:40,rest:60,done:[],dk:[]}];
      base.days[6]={name:'Costas',ex:ex()};base.dmod=100;delete base.pmod;
      const cel=JSON.parse(JSON.stringify(base)),nuvem=JSON.parse(JSON.stringify(base));
      cel.days[6].ex[0].done=[10,10,null];cel.days[6].ex[0].dk=[40,42.5];cel.days[6].t0=5000;cel.pmod=9000;
      const a=T.mergeState(cel,nuvem).days[6],b=T.mergeState(nuvem,cel).days[6];
      const vel=JSON.parse(JSON.stringify(cel));delete vel.pmod;const c=T.mergeState(vel,nuvem).days[6];
      const fin=JSON.parse(JSON.stringify(nuvem));fin.log=[{d:7000,st:5000,day:6}];fin.pmod=8000;
      const d=T.mergeState(JSON.parse(JSON.stringify(vel)),fin).days[6];
      return [a.ex[0].done,b.ex[0].done,c.ex[0].done,a.t0,d.ex[0].done]})()""")
    assert r[0][:2] == [10, 10] and r[1][:2] == [10, 10]
    assert r[2][:2] == [10, 10]   # cópia antiga sem pmod também não perde
    assert r[3] == 5000
    assert r[4] == []             # treino já finalizado em outro aparelho não volta


def test_treino_em_andamento_continua_no_hoje_depois_da_meia_noite(app):
    r = app.evaluate("""(()=>{const S=__t.S,td=new Date().getDay(),o=(td+6)%7,n=Date.now();
      S.days[o]={name:'Ontem',ex:[{id:'o1',name:'Remada',sets:3,reps:'10',kg:40,rest:60,done:[10,null,null],dk:[40],link:false,drop:0,dropPct:20}],t0:n-5*3600e3};
      S.pmod=n-30*6e4;const a=__t.hojeDay();S.pmod=n-7*3600e3;const b=__t.hojeDay();return [a===o,b===td]})()""")
    assert r == [True, True]


def test_exercicio_em_tela_cheia_fecha_sozinho_quando_termina(app):
    app.evaluate("""(()=>{const S=__t.S,d=new Date().getDay();S.cfg.wu=false;S.cfg.mode='std';delete S.cfg.big;
      S.days[d]={name:'Teste',ex:[{id:'f1',name:'Supino reto',sets:2,reps:'10',kg:30,rest:0,note:'',done:[],dk:[],link:false,drop:0,dropPct:20},
        {id:'f2',name:'Crucifixo',sets:2,reps:'12',kg:10,rest:0,note:'',done:[],dk:[],link:false,drop:0,dropPct:20}]};
      __t.setTab('hoje');__t.setOpen('f1');__t.render()})()""")
    assert app.evaluate("document.body.classList.contains('foco')")
    assert app.evaluate("getComputedStyle(document.querySelector('.ex.open')).position") == "fixed"
    for s in (0, 1):
        app.click(force=True, selector=f'.ex.open [data-a="set"][data-s="{s}"]')
        app.click(force=True, selector='.ex.open [data-a="rep"]')
    assert not app.evaluate("document.body.classList.contains('foco')")
    assert app.evaluate("__t.S.days[new Date().getDay()].ex[0].done.filter(Boolean).length") == 2


def test_libras_da_maquina_ficam_no_cantinho(app):
    app.evaluate("""(()=>{const S=__t.S,d=new Date().getDay();S.cfg.wu=false;S.cfg.big=false;
      S.days[d]={name:'Teste',ex:[{id:'m1',name:'Crucifixo inverso na máquina',sets:3,reps:'12',kg:90.7,rest:0,note:'',done:[],dk:[],link:false,drop:0,dropPct:20,lb:{p:[],bar:'0',sides:0,m:200,kg:90.7}}]};
      __t.setTab('hoje');__t.setOpen(null);__t.render()})()""")
    assert app.inner_text(".ex .lbtag") == "200 lb"
    app.evaluate("__t.S.days[new Date().getDay()].ex[0].kg=95;__t.render()")
    assert app.evaluate("document.querySelector('.ex .lbtag')") is None   # peso mudou: não mostra libra velha


def test_ultima_carga_e_recorde_no_cantinho(app):
    app.evaluate("""(()=>{const S=__t.S,d=new Date().getDay(),D=864e5;S.cfg.wu=false;S.cfg.big=false;delete S.cfg.kgc;
      S.days[d]={name:'Teste',ex:[{id:'k1',name:'Supino reto',sets:3,reps:'10',kg:40,rest:0,note:'',done:[],dk:[],link:false,drop:0,dropPct:20}]};
      S.hist.k1=[{d:Date.now()-14*D,kg:45,reps:[8,8,8],n:'Supino reto'},{d:Date.now()-7*D,kg:40,reps:[10,10,10],n:'Supino reto'}];
      __t.setTab('hoje');__t.setOpen(null);__t.render()})()""")
    tx = app.inner_text(".ex .kgtag")
    assert "40 kg" in tx and "45 kg" in tx and "novo" not in tx
    # hoje passou do recorde: mostra o novo
    app.evaluate("(()=>{const e=__t.S.days[new Date().getDay()].ex[0];e.done=[10];e.dk=[47.5];__t.render()})()")
    assert "47,5 kg" in app.inner_text(".ex .kgtag") and "novo" in app.inner_text(".ex .kgtag")
    # desligado em Configurações
    app.evaluate("__t.S.cfg.kgc=false;__t.render()")
    assert app.evaluate("document.querySelector('.ex .kgtag')") is None
    assert app.erros == []


def test_testar_notificacoes_abre_e_mostra_resultado(app):
    app.evaluate("__t.setMe('u-teste')")
    app.evaluate("__t.pushTest()")
    app.wait_for_function("document.querySelector('#sheet') && /Testar notificações/.test(document.querySelector('#sheet').innerText) && !/Testando…/.test(document.querySelector('#sheet').innerText)", timeout=15000)
    tx = app.inner_text("#sheet")
    assert "✅" in tx or "❌" in tx
    assert app.erros == []


def test_desafio_habito_conta_todo_dia_sem_treino(app):
    """Desafio de hábito ("sem X"): conta pelo ✓ marcado no dia, não pelo treino. Dá pra marcar hoje e ontem, não antes."""
    pg = app
    r = pg.evaluate("""()=>{const S=__t.S,DAY=864e5,dk=t=>{const d=new Date(t);return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')};
      __t.setMe('eu');S.log=[];S.soc.hab={};
      const c={id:'h1',title:'Sem refri',metric:'hab',start:dk(Date.now()-5*DAY),end:dk(Date.now()+5*DAY),prize:'Orgulho',loser:'',members:['eu'],by:'eu',at:Date.now()};
      S.soc.chs=[c];S.soc.acc.h1=__t.terms(c);
      const i0=__t.chInfo(c);
      __t.habToggle('h1',dk(Date.now()));__t.habToggle('h1',dk(Date.now()-DAY));__t.habToggle('h1',dk(Date.now()-3*DAY));
      const i1=__t.chInfo(c);
      __t.habToggle('h1',dk(Date.now()));
      const i2=__t.chInfo(c);
      const m=__t.mergeState({days:[],soc:{hab:{h1:['a']}}},{days:[],soc:{hab:{h1:['b'],h2:['c']}}});
      return {st:i0.st,n0:i0.M[0].n,n1:i1.M[0].n,n2:i2.M[0].n,box:__t.habBox(c),merge:m.soc.hab}}""")
    assert r["st"] == "rol" and r["n0"] == 0
    assert r["n1"] == 2  # hoje + ontem; 3 dias atrás não pode
    assert r["n2"] == 1  # desmarcou hoje
    assert "Cumpri hoje" in r["box"]
    assert r["merge"] == {"h1": ["a", "b"], "h2": ["c"]}
    assert not pg.erros


def test_converter_desafio_antigo_pra_habito_mantem_dias(app):
    """Desafio 'mais dias na academia' vira Hábito diário: os dias de treino já contados no período continuam."""
    pg = app
    r = pg.evaluate("""()=>{const S=__t.S,DAY=864e5,n=Date.now(),dk=t=>{const d=new Date(t);return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')};
      __t.setMe('eu');S.soc.hab={};S.log=[{d:n-2*DAY,min:60,sets:10},{d:n-4*DAY,min:60,sets:10},{d:n-20*DAY,min:60,sets:10}];
      const c={id:'v1',title:'Sem masturbação',metric:'dias',start:dk(n-6*DAY),end:dk(n+20*DAY),prize:'Pizza',loser:'',members:['eu'],by:'eu',at:n-6*DAY};
      S.soc.chs=[c];S.soc.acc.v1=__t.terms(c);
      const antes=__t.chInfo(c).M[0].n;
      __t.habConvert('v1');document.getElementById('cy').click();
      const c2=S.soc.chs[0],i=__t.chInfo(c2);
      return {antes,metric:c2.metric,depois:i.M[0].n,st:i.st}}""")
    assert r["antes"] == 2 and r["metric"] == "hab" and r["depois"] == 2 and r["st"] == "rol"
    assert not pg.erros


def test_alarme_do_descanso_toca_ate_tocar_na_tela(app):
    """Fim do descanso (modo padrão): som e vibração repetem até a pessoa tocar na tela; aí o timer some."""
    pg = app
    pg.evaluate("""()=>{window.__vib=[];navigator.vibrate=p=>{window.__vib.push(p);return true};__t.startTimer(0)}""")
    pg.wait_for_timeout(3600)
    r = pg.evaluate("()=>({on:__t.alarmAtivo(),txt:document.getElementById('tleft').textContent,vib:window.__vib.filter(p=>Array.isArray(p)&&p.length).length,vis:document.getElementById('timer').classList.contains('on')})")
    assert r["on"] and r["txt"] == "Bora!" and r["vis"]
    assert r["vib"] >= 2  # vibrou mais de uma vez: é contínuo, não um bip só
    pg.evaluate("document.body.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}))")
    pg.wait_for_timeout(1500)
    r = pg.evaluate("()=>({on:__t.alarmAtivo(),vis:document.getElementById('timer').classList.contains('on')})")
    assert not r["on"] and not r["vis"]
    assert not pg.erros


def test_alarme_para_sozinho_e_no_pular(app):
    pg = app
    r = pg.evaluate("""()=>{__t.alarmOn('');const a=__t.alarmAtivo();__t.alarmOff();return {a,b:__t.alarmAtivo()}}""")
    assert r == {"a": True, "b": False}
    assert not pg.erros


def test_alarme_no_otimizar_tempo(app):
    """Otimizar tempo: quando o descanso acaba sozinho, toca até tocar na tela; se a pessoa pular, só bipa."""
    pg = app
    r = pg.evaluate("""async()=>{const S=__t.S;S.days[1].ex=[{id:'a1',name:'Supino',sets:3,reps:'10',kg:20,rest:60,done:[],dk:[]}];S.cfg.target=30;
      __t.setCur(1);__t.startSess('cont');const X=__t.X;
      const k=X.st.findIndex(p=>p.t==='rest');X.k=k-1;document.getElementById('pvmain').click();
      const em=X.ph;X.end=Date.now()-1;await new Promise(f=>setTimeout(f,600));
      const a={em,fase:X.ph,on:__t.alarmAtivo()};
      document.body.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}));a.depois=__t.alarmAtivo();
      __t.closeSess(false);return a}""")
    assert r == {"em": "rest", "fase": "work", "on": True, "depois": False}
    assert not pg.erros


def test_escolher_som_do_alarme_voz(app):
    """Configurações › Alarme do descanso: escolher a voz carrega a gravação "Let's go, baby!"; o alarme alto é o padrão."""
    pg = app
    r = pg.evaluate("""async()=>{const padrao=__t.S.cfg.alSom||'alarme';
      __t.alarmeSheet();const b=[...document.querySelectorAll('#sheet [data-al]')];
      const nomes=b.map(x=>x.textContent);b.find(x=>x.dataset.al==='voz').click();
      for(let i=0;i<40&&!__t.alVozOk();i++)await new Promise(f=>setTimeout(f,100));
      __t.alarmOn('');await new Promise(f=>setTimeout(f,100));__t.alarmOff();
      return {padrao,nomes,som:__t.S.cfg.alSom,ok:__t.alVozOk(),marcado:[...document.querySelectorAll('#sheet [data-al]')].find(x=>x.dataset.al==='voz').textContent.includes('✓')}}""")
    assert r["padrao"] == "alarme"
    assert len(r["nomes"]) == 4 and "Alarme" in r["nomes"][0]
    assert r["som"] == "voz" and r["marcado"] and r["ok"]
    assert not pg.erros


def test_testar_alarme_mostra_dica_de_vibracao(app):
    pg = app
    pg.evaluate("()=>{navigator.vibrate=()=>true;__t.alarmeSheet();document.getElementById('alT').click()}")
    pg.wait_for_timeout(8000)
    assert "silencioso" in pg.inner_text("#alMsg")
    assert not pg.erros
