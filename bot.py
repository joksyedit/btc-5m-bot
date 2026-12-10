import requests, os, datetime
TOKEN=os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT=os.environ.get("TELEGRAM_CHAT_ID")
FUND=7000.0
LEV0=10
CO=[("BTCUSDT","BTC"),("ETHUSDT","ETH"),("PAXGUSDT","GOLD")]
def N(x):
    return str(int(x))
def sd(m):
    try:
        u="https://api.telegram.org/bot"
        u+=TOKEN+"/sendMessage"
        requests.post(u,data={"chat_id":CHAT,"text":m},timeout=15)
    except Exception as e:
        print("TG Err:",e)
def gj(p):
    bs=["https://data-api.binance.vision"]
    bs.append("https://api.binance.us")
    for b in bs:
        try:
            r=requests.get(b+p,timeout=15)
            d=r.json()
            if isinstance(d,dict) and "code" in d:
                continue
            return d
        except Exception:
            continue
    return None
def em(cs,n=5):
    o=[]
    e=cs[0]
    k=2/(n+1)
    for c in cs:
        e=c*k+e*(1-k)
        o.append(e)
    return o
def cd(r):
    if len(r)<5:
        return ("N",0,"Normal")
    o2=float(r[-3][1])
    c2=float(r[-3][4])
    o1=float(r[-2][1])
    c1=float(r[-2][4])
    h1=float(r[-2][2])
    l1=float(r[-2][3])
    o=float(r[-1][1])
    c=float(r[-1][4])
    b1=abs(c1-o1)
    u1=h1-max(o1,c1)
    w1=min(o1,c1)-l1
    t1=h1-l1
    if c2<o2 and c>o and c>(o2+c2)/2:
        return ("MS",95,"MORNING STAR LONG")
    if c2>o2 and c<o and c<(o2+c2)/2:
        return ("ES",95,"EVENING STAR SHORT")
    if c2>o2 and c1>o1 and c>o:
        if c1>c2 and c>c1:
            return ("TW",90,"3 WHITE LONG")
    if c2<o2 and c1<o1 and c<o:
        if c1<c2 and c<c1:
            return ("TB",90,"3 BLACK SHORT")
    if c1>o1 and c2<o2 and c1>o2:
        if o1<c2:
            return ("BE",90,"BULL ENG LONG")
    if c1<o1 and c2>o2 and c1<o2:
        if o1>c2:
            return ("BE2",90,"BEAR ENG SHORT")
    if c2<o2 and c1>o1 and o1<c2:
        if c1>(o2+c2)/2:
            return ("PI",80,"PIERCING LONG")
    if c2>o2 and c1<o1 and o1>c2:
        if c1<(o2+c2)/2:
            return ("DC",80,"DARK CLOUD SHORT")
    if t1==0:
        return ("N",0,"Normal")
    if w1>b1*2 and u1<b1*0.5:
        if c1>o1:
            return ("HM",80,"HAMMER LONG")
    if u1>b1*2 and w1<b1*0.5:
        if c1<o1:
            return ("SS",80,"SHOOTING SHORT")
    if b1>t1*0.7 and c1>o1:
        return ("MB",70,"MARUBOZU BULL")
    if b1>t1*0.7 and c1<o1:
        return ("MB2",70,"MARUBOZU BEAR")
    if b1<t1*0.2:
        return ("DJ",20,"DOJI")
    if c1>o1:
        return ("BL",50,"Halki Bullish")
    return ("BR",50,"Halki Bearish")
def nw():
    n=datetime.datetime.utcnow()
    ist=n+datetime.timedelta(hours=5,minutes=30)
    h=ist.hour
    if h in [20,21,22,23,0]:
        return ("HIGH","NEWS Fed time. Entry mat lo.")
    if h in [12,13]:
        return ("MED","NEWS UK GDP time.")
    return ("NORMAL","NEWS Koi badi news nahi.")
def pt(cs,hs,ls):
    if len(cs)<30:
        return ("NO",0,"No Pattern",None)
    h=hs[-30:]
    l=ls[-30:]
    h1=max(h[-30:-15])
    h2=max(h[-15:])
    lm=min(l[-25:-10])
    l1=min(l[-30:-15])
    l2=min(l[-15:])
    hm=max(h[-25:-10])
    if abs(h1-h2)/h1<0.003:
        if (min(h1,h2)-lm)/min(h1,h2)>0.01:
            return ("DT",85,"DOUBLE TOP SHORT","SHORT")
    if abs(l1-l2)/l1<0.003:
        if (hm-max(l1,l2))/max(l1,l2)>0.01:
            return ("DB",85,"DOUBLE BOTTOM LONG","LONG")
    lh=max(h[-30:-20])
    hh=max(h[-20:-10])
    rh=max(h[-10:])
    nk=min([min(l[-30:-20]),min(l[-20:-10]),min(l[-10:])])
    if hh>lh and hh>rh:
        if abs(lh-rh)/hh<0.01:
            if (hh-nk)/hh>0.015:
                return ("HS",90,"HEAD SHOULDER SHORT","SHORT")
    ll=min(l[-30:-20])
    hl=min(l[-20:-10])
    rl=min(l[-10:])
    nk2=max([max(h[-30:-20]),max(h[-20:-10]),max(h[-10:])])
    if hl<ll and hl<rl:
        if abs(ll-rl)/abs(hl)<0.01:
            if (nk2-hl)/abs(hl)>0.015:
                return ("IHS",90,"INV HEAD LONG","LONG")
    lt=l[-15:]
    ht=h[-15:]
    if min(lt[:5])<min(lt[-5:]):
        if abs(max(ht)-max(ht[:5]))/max(ht)<0.003:
            return ("AT",80,"ASC TRI LONG","LONG")
    if max(ht[:5])>max(ht[-5:]):
        if abs(min(lt)-min(lt[:5]))/min(lt)<0.003:
            return ("DT2",80,"DESC TRI SHORT","SHORT")
    if max(ht[:5])>max(ht[-5:]):
        if min(lt[:5])>min(lt[-5:]):
            return ("FW",78,"FALL WEDGE LONG","LONG")
    if max(ht[:5])<max(ht[-5:]):
        if min(lt[:5])<min(lt[-5:]):
            return ("RW",78,"RISE WEDGE SHORT","SHORT")
    if cs[-25]!=0:
        if (cs[-15]-cs[-25])/cs[-25]>0.03:
            return ("BF",75,"BULL FLAG LONG","LONG")
    if cs[-25]!=0:
        if (cs[-15]-cs[-25])/cs[-25]<-0.03:
            return ("BF2",75,"BEAR FLAG SHORT","SHORT")
    return ("NO",0,"No Pattern",None)
def bg(sym):
    try:
        out={}
        for tf,k in [("1w","W"),("1d","D"),("4h","4H"),("1h","1H")]:
            r=gj("/api/v3/klines?symbol="+sym+"&interval="+tf+"&limit=100")
            if not isinstance(r,list) or len(r)<30:
                continue
            cs=[float(x[4]) for x in r]
            hs=[float(x[2]) for x in r]
            ls=[float(x[3]) for x in r]
            p=cs[-1]
            e5=em(cs,5)[-1]
            e20=em(cs,20)[-1]
            if p>e5 and e5>e20:
                tr="UP"
            elif p<e5 and e5<e20:
                tr="DOWN"
            else:
                tr="SIDE"
            sup=max([x for x in ls[-30:] if x<p],default=min(ls[-20:]))
            res=min([x for x in hs[-30:] if x>p],default=max(hs[-20:]))
            a,b,ctxt,dside=pt(cs,hs,ls)
            e,f,gtxt=cd(r)
            out[k]={"p":p,"tr":tr,"e5":e5,"e20":e20}
            out[k]["sup"]=sup
            out[k]["res"]=res
            out[k]["ps"]=b
            out[k]["ptx"]=ctxt
            out[k]["pside"]=dside
            out[k]["cs"]=f
            out[k]["ctx"]=gtxt
        if "1H" not in out:
            return None
        out["p"]=out["1H"]["p"]
        out["s1"]=out["1H"]["sup"]
        out["r1"]=out["1H"]["res"]
        out["t1"]=out["1H"]["tr"]
        out["t4"]=out.get("4H",{}).get("tr","SIDE")
        out["td"]=out.get("D",{}).get("tr","SIDE")
        out["tw"]=out.get("W",{}).get("tr","SIDE")
        return out
    except Exception:
        return None
class TR:
    def __init__(self,tot):
        self.tot=tot
        self.bal=tot
        self.used=0.0
        self.op={}
        self.td=[]
        self.pnl=0.0
        self.w=0
        self.l=0
    def av(self):
        return self.tot-self.used
    def lv(self,sc,st,ns):
        lv=LEV0
        rs=[]
        if sc>=90:
            lv=20
            rs.append("Strong 20x")
        elif sc>=80:
            lv=15
            rs.append("Strong 15x")
        elif sc>=70:
            lv=12
            rs.append("Pattern 12x")
        else:
            rs.append("Normal 10x")
        if st:
            lv=min(lv+5,25)
            rs.append("+5x Trend")
        if ns=="HIGH":
            lv=5
            rs.append("News 5x")
        return lv," | ".join(rs)
    def ot(self,coin,side,en,sl,tp1,tp2,qty,fu,lv,lr,pa,sr,nw2,big,pat):
        if coin in self.op:
            return coin+" trade khula hai"
        self.used+=fu
        t={"coin":coin,"side":side,"en":en,"sl":sl}
        t["tp1"]=tp1
        t["tp2"]=tp2
        t["qty"]=qty
        t["fu"]=fu
        t["lv"]=lv
        t["pa"]=pa
        t["sr"]=sr
        t["nw"]=nw2
        t["tr"]=False
        self.op[coin]=t
        m="TRADE OPEN "+coin+" "+side
        m+=" "+str(lv)+"x\n"
        m+="En "+N(en)+" SL "+N(sl)
        m+=" TP1 "+N(tp1)+" TP2 "+N(tp2)+"\n"
        m+="Fund "+N(fu)+" Bacha "+N(self.av())
        m+=" Qty "+N(qty)+"\n"
        m+="Lev: "+lr+"\n"
        m+="Candle: "+pa+"\n"
        m+="Pattern: "+pat+"\n"
        m+="SR "+N(sr)+"\n"
        m+=big+"\n"+nw2
        return m
    def ck(self,coin,price):
        if coin not in self.op:
            return None
        t=self.op[coin]
        side=t["side"]
        if side=="LONG":
            if price<=t["sl"]:
                pnl=-self.tot*0.01*t["lv"]/10
                r="SR toot gaya ya News ulta."
                cm=self.cl(t,pnl,"LOSS",r)
                m="FAIL LONG "+coin+"\n"
                m+="Loss "+N(pnl)+"\n"
                m+=r+"\n"+cm
                return m
            if price>=t["tp1"] and not t["tr"]:
                t["sl"]=t["en"]
                t["tr"]=True
                pp=self.tot*0.01*t["lv"]/10
                m="TP1 HIT "+coin+" LONG\n"
                m+="Profit +"+N(pp)+"\n"
                m+="SL Entry pe. Risk Free."
                return m
            if price>=t["tp2"]:
                pnl=self.tot*0.01*2*t["lv"]/10
                cm=self.cl(t,pnl,"WIN","TP2 hit")
                m="WIN LONG "+coin+"\n"
                m+="Profit +"+N(pnl)+"\n"+cm
                return m
        else:
            if price>=t["sl"]:
                pnl=-self.tot*0.01*t["lv"]/10
                r="SR toot gaya ya News ulta."
                cm=self.cl(t,pnl,"LOSS",r)
                m="FAIL SHORT "+coin+"\n"
                m+="Loss "+N(pnl)+"\n"
                m+=r+"\n"+cm
                return m
            if price<=t["tp1"] and not t["tr"]:
                t["sl"]=t["en"]
                t["tr"]=True
                pp=self.tot*0.01*t["lv"]/10
                m="TP1 HIT "+coin+" SHORT\n"
                m+="Profit +"+N(pp)+"\n"
                m+="SL Entry pe. Risk Free."
                return m
            if price<=t["tp2"]:
                pnl=self.tot*0.01*2*t["lv"]/10
                cm=self.cl(t,pnl,"WIN","TP2 hit")
                m="WIN SHORT "+coin+"\n"
                m+="Profit +"+N(pnl)+"\n"+cm
                return m
        return None
    def cl(self,t,pnl,res,reason):
        self.used-=t["fu"]
        self.bal+=pnl
        self.pnl+=pnl
        if res=="WIN":
            self.w+=1
        else:
            self.l+=1
        self.td.append({"coin":t["coin"],"side":t["side"]})
        self.td[-1]["pnl"]=pnl
        self.td[-1]["res"]=res
        self.td[-1]["reason"]=reason
        self.td[-1]["lv"]=t["lv"]
        del self.op[t["coin"]]
        m="Bal "+N(self.bal)
        m+=" P&L "+N(self.pnl)
        m+=" W "+str(self.w)
        m+=" L "+str(self.l)
        return m
    def dy(self):
        if not self.td:
            return "DAILY REPORT - Aaj koi trade band nahi."
        tot=len(self.td)
        wins=[x for x in self.td if x["res"]=="WIN"]
        losses=[x for x in self.td if x["res"]=="LOSS"]
        m="DAILY REPORT\n"
        m+="Tot "+str(tot)
        m+=" W "+str(len(wins))
        m+=" L "+str(len(losses))+"\n"
        m+="Profit +"+N(sum([x['pnl'] for x in wins]))
        m+=" Loss "+N(sum([x['pnl'] for x in losses]))+"\n"
        m+="Net "+N(self.pnl)+" Bal "+N(self.bal)+"\n"
        for x in wins:
            m+="WIN "+x["coin"]+" "+x["side"]
            m+=" +"+N(x['pnl'])+"\n"
        for x in losses:
            m+="LOSS "+x["coin"]+" "+x["side"]
            m+=" "+N(x['pnl'])+" "+x["reason"]+"\n"
        return m
def pa(sym,disp):
    try:
        big=bg(sym)
        if not big:
            return None
        ms=[]
        for k,lab in [("W","WEEKLY"),("D","DAILY"),("4H","4H"),("1H","1H")]:
            if k not in big:
                continue
            inf=big[k]
            if inf["ps"]>=75:
                m="PATTERN ALERT "+disp+" "+lab+"\n"
                m+="Pattern: "+inf["ptx"]+"\n"
                m+="Trend: "+inf["tr"]
                m+=" Price "+N(inf["p"])+"\n"
                m+="Candle: "+inf["ctx"]
                ms.append(m)
        if ms:
            return "\n\n".join(ms)
        return None
    except Exception:
        return None
def c5(sym,disp,tr):
    try:
        big=bg(sym)
        if not big:
            return None
        r5=gj("/api/v3/klines?symbol="+sym+"&interval=5m&limit=100")
        if not isinstance(r5,list) or len(r5)<20:
            return None
        cs=[float(x[4]) for x in r5]
        hs=[float(x[2]) for x in r5]
        ls=[float(x[3]) for x in r5]
        p5=cs[-1]
        el=em(cs,5)
        lo=float(r5[-2][1])
        lc=float(r5[-2][4])
        lh=float(r5[-2][2])
        ll=float(r5[-2][3])
        eat=el[-2]
        ct,cs2,ctx=cd(r5)
        a,ps,ptx,pside=pt(cs,hs,ls)
        bp=""
        bps=0
        bside=None
        for k in ["W","D","4H","1H"]:
            if k in big and big[k]["ps"]>bps:
                bps=big[k]["ps"]
                bp=k+" "+big[k]["ptx"]
                bside=big[k]["pside"]
        fp=ptx
        fps=ps
        fside=pside
        if bps>ps:
            fp="BIG PAT "+bp
            fps=bps
            fside=bside
        ns,nt=nw()
        cm=tr.ck(disp,p5)
        if cm:
            return cm
        bt="BIG: W "+big["tw"]
        bt+=" D "+big["td"]
        bt+=" 4H "+big["t4"]
        bt+=" 1H "+big["t1"]
        sc=0
        rs=[]
        il=False
        ish=False
        r5e=""
        if lh<eat and lc>lo:
            il=True
            sc+=40
            r5e="5m 5EMA LONG"
            rs.append("5EMA +40")
        elif ll>eat and lc<lo:
            ish=True
            sc+=40
            r5e="5m 5EMA SHORT"
            rs.append("5EMA +40")
        else:
            if abs(p5-eat)/p5<0.002:
                sc+=15
                rs.append("5EMA paas +15")
        ds=abs(p5-big["s1"])/p5
        dr=abs(p5-big["r1"])/p5
        at=None
        sr=None
        if ds<0.005:
            at="SUPPORT"
            sr=big["s1"]
            sc+=30
            rs.append("Sup +30")
        elif dr<0.005:
            at="RESIST"
            sr=big["r1"]
            sc+=30
            rs.append("Res +30")
        elif ds<0.01 or dr<0.01:
            sc+=10
            rs.append("SR paas +10")
        if cs2>=90:
            sc+=20
            rs.append("Candle +20")
        elif cs2>=80:
            sc+=20
            rs.append("Candle +20")
        elif cs2>=70:
            sc+=15
            rs.append("Candle +15")
        elif cs2>=50:
            sc+=5
            rs.append("Halki +5")
        if fps>=85:
            sc+=35
            rs.append("Pattern +35")
        elif fps>=75:
            sc+=25
            rs.append("Pattern +25")
        side="LONG" if il else "SHORT" if ish else None
        if not side:
            if ct in ["HM","BE","MS","PI"] or fside=="LONG":
                side="LONG"
            elif ct in ["SS","BE2","ES","DC"] or fside=="SHORT":
                side="SHORT"
            elif at=="SUPPORT" and lc>lo:
                side="LONG"
            elif at=="RESIST" and lc<lo:
                side="SHORT"
        if side=="LONG" and big["td"]=="UP":
            if big["t4"]=="UP":
                sc+=10
                rs.append("Trend +10")
        elif side=="SHORT" and big["td"]=="DOWN":
            if big["t4"]=="DOWN":
                sc+=10
                rs.append("Trend +10")
        if ns=="HIGH":
            sc-=30
            rs.append("News -30")
        if sc<50:
            return None
        if not side:
            return None
        if sc>=50 and sc<70:
            m="IMPORTANT ALERT "+disp+" Move aa sakta hai\n"
            m+="Price "+N(p5)+" Side "+side
            m+=" Score "+str(sc)+"\n"
            m+=r5e+"\nPattern: "+fp+"\n"
            m+="Candle: "+ctx+"\n"
            m+=bt+"\nScore: "+", ".join(rs)+"\n"+nt
            return m
        en=lh if side=="LONG" else ll
        sl=ll if side=="LONG" else lh
        if not il and not ish:
            en=p5
            sl=ll if side=="LONG" else lh
        risk=abs(en-sl) if en!=sl else p5*0.005
        tp1=en+risk if side=="LONG" else en-risk
        tp2=en+risk*2 if side=="LONG" else en-risk*2
        st=(big["t1"]==big["t4"])
        lv,lr=tr.lv(cs2,st,ns)
        av=tr.av()
        if av<=0:
            return "Fund khatam "+N(av)
        ra=FUND*0.01*lv/10
        qty=ra/risk if risk else 0
        fu=qty*en/lv
        if fu>av*0.4 and len(tr.op)>0:
            fu=av*0.4
            qty=fu*lv/en if en else 0
        if ns=="HIGH" and cs2<90:
            m="Setup mila par News se roki "
            m+=disp+" "+side+" Score "+str(sc)+"\n"+nt
            return m
        al="ENTRY CONFIRM Score "+str(sc)
        al+=" "+disp+" "+side+"\n"
        al+=r5e+"\nPattern: "+fp+"\n"
        al+="Candle: "+ctx+"\n"
        al+="Score: "+", ".join(rs)+"\n"
        al+=bt+"\n"
        tm=tr.ot(disp,side,en,sl,tp1,tp2,qty,fu,lv,lr,ctx,sr if sr else p5,nt,bt,fp)
        return al+"\n"+tm
    except Exception as e:
        return None
def fa(sym,disp,iv,lb,tr):
    r=gj("/api/v3/klines?symbol="+sym+"&interval="+iv+"&limit=100")
    if not isinstance(r,list) or len(r)<20:
        return disp+" "+lb+" Data nahi"
    cs=[float(x[4]) for x in r]
    hs=[float(x[2]) for x in r]
    ls=[float(x[3]) for x in r]
    p=cs[-1]
    e5=em(cs,5)[-1]
    e20=em(cs,20)[-1]
    sup=max([x for x in ls[-30:] if x<p],default=min(ls[-20:]))
    res=min([x for x in hs[-30:] if x>p],default=max(hs[-20:]))
    a,b,ctx=cd(r)
    c,d,ptx,e=pt(cs,hs,ls)
    _,nt=nw()
    if p>e5 and e5>e20:
        trd="UP"
    elif p<e5 and e5<e20:
        trd="DOWN"
    else:
        trd="SIDE"
    o=tr.op.get(disp,{}).get("side","Koi nahi")
    out="--- "+disp+" "+lb+" ---\n"
    out+="Price "+N(p)+" Trend "+trd+"\n"
    out+="5EMA "+N(e5)+" 20EMA "+N(e20)+"\n"
    out+="Candle: "+ctx+"\n"
    out+="Pattern: "+ptx+"\n"
    out+="Sup "+N(sup)+" Res "+N(res)+"\n"
    out+=nt+"\n"
    out+="Open: "+o+" Bal "+N(tr.bal)
    out+=" Bacha "+N(tr.av())+"\n"
    return out
try:
    nu=datetime.datetime.utcnow()
    ist=nu+datetime.timedelta(hours=5,minutes=30)
    hr=ist.hour
    mi=ist.minute
    tr=TR(FUND)
    msgs=[]
    for s,d in CO:
        pm=pa(s,d)
        if pm:
            msgs.append(pm)
    for s,d in CO:
        m=c5(s,d,tr)
        if m:
            msgs.append(m)
    if msgs:
        msg="\n\n".join(msgs)
        print(msg)
        sd(msg)
    elif hr==23 and mi<10:
        msg=tr.dy()
        print(msg)
        sd(msg)
    elif mi<10:
        msg="FULL ANALYSIS\n"
        msg+="TEENO EK SAATH - 1H + 4H + 1D\n\n"
        for s,d in CO:
            msg+=fa(s,d,"1h","1 HOUR",tr)+"\n"
            msg+=fa(s,d,"4h","4 HOUR",tr)+"\n"
            msg+=fa(s,d,"1d","1 DAY",tr)+"\n"
        print(msg)
        sd(msg)
    else:
        print("Is run me koi Analysis nahi")
        print("sirf 5m Entry + Pattern check")
except Exception as e:
    print("Error:",e)
    sd("Bot Error: "+str(e))
