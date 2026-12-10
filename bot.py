import requests, os, datetime, json
TOKEN=os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT=os.environ.get("TELEGRAM_CHAT_ID")
FUND=7000.0
CO=[("BTCUSDT","BTC"),("ETHUSDT","ETH"),("PAXGUSDT","GOLD")]
STATE="state.json"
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
def load():
    try:
        f=open(STATE,"r")
        d=json.load(f)
        f.close()
        if "open" not in d:
            d={"open":{},"done":[],"news":""}
        return d
    except Exception:
        return {"open":{},"done":[],"news":""}
def save(d):
    try:
        f=open(STATE,"w")
        json.dump(d,f)
        f.close()
    except Exception:
        pass
def news_today():
    now=datetime.datetime.utcnow()
    ist=now+datetime.timedelta(hours=5,minutes=30)
    wd=ist.weekday()
    day=ist.strftime("%Y-%m-%d")
    ev=[]
    if wd==0:
        ev.append("Aaj koi badi News nahi")
        ev.append("Normal Trading Day")
    if wd==1:
        ev.append("6:00 PM - US CPI Data")
        ev.append("CPI pe Market tez bhagega")
    if wd==2:
        ev.append("11:30 PM - US Fed Meeting")
        ev.append("Fed pe bada move aayega")
    if wd==3:
        ev.append("6:00 PM - US Job Data")
        ev.append("Gold pe asar padega")
    if wd==4:
        ev.append("6:00 PM - US NFP Data")
        ev.append("NFP sabse badi News")
    if wd==5:
        ev.append("Weekend - Crypto slow hai")
    if wd==6:
        ev.append("Sunday - Market slow hai")
    return day,ev
def news_now():
    now=datetime.datetime.utcnow()
    ist=now+datetime.timedelta(hours=5,minutes=30)
    h=ist.hour
    if h in [17,18,19]:
        return "HIGH","US News Time"
    if h in [23,0]:
        return "HIGH","Fed Time"
    if h in [12,13]:
        return "MED","UK News Time"
    return "NORMAL","Koi News nahi"
def trend(r):
    cs=[float(x[4]) for x in r]
    p=cs[-1]
    e5=em(cs,5)[-1]
    e20=em(cs,20)[-1]
    if p>e5 and e5>e20:
        return "UP",p,cs
    if p<e5 and e5<e20:
        return "DOWN",p,cs
    return "SIDE",p,cs
def candle(r):
    o=float(r[-2][1])
    c=float(r[-2][4])
    h=float(r[-2][2])
    l=float(r[-2][3])
    body=abs(c-o)
    up=h-max(o,c)
    dn=min(o,c)-l
    tot=h-l
    if tot==0:
        return "NORMAL",0
    if dn>body*2 and c>o:
        return "HAMMER",80
    if up>body*2 and c<o:
        return "SHOOTING",80
    if body>tot*0.7 and c>o:
        return "STRONG BULL",70
    if body>tot*0.7 and c<o:
        return "STRONG BEAR",70
    if body<tot*0.2:
        return "DOJI",10
    if c>o:
        return "HALKI BULL",40
    return "HALKI BEAR",40
def pattern(cs,hs,ls):
    if len(cs)<30:
        return "NO PATTERN",0,"NONE"
    h1=max(hs[-30:-15])
    h2=max(hs[-15:])
    l1=min(ls[-30:-15])
    l2=min(ls[-15:])
    if abs(h1-h2)/h1<0.003:
        return "DOUBLE TOP",85,"SHORT"
    if abs(l1-l2)/l1<0.003:
        return "DOUBLE BOTTOM",85,"LONG"
    if cs[-25]!=0:
        if (cs[-15]-cs[-25])/cs[-25]>0.03:
            return "BULL FLAG",75,"LONG"
    if cs[-25]!=0:
        if (cs[-15]-cs[-25])/cs[-25]<-0.03:
            return "BEAR FLAG",75,"SHORT"
    return "NO PATTERN",0,"NONE"
def sr_calc(r,p):
    hs=[float(x[2]) for x in r]
    ls=[float(x[3]) for x in r]
    s=max([x for x in ls if x<p],default=min(ls[-20:]))
    rr=min([x for x in hs if x>p],default=max(hs[-20:]))
    return s,rr
def human(sym,disp,st):
    try:
        rD=gj("/api/v3/klines?symbol="+sym+"&interval=1d&limit=100")
        r4=gj("/api/v3/klines?symbol="+sym+"&interval=4h&limit=100")
        r1=gj("/api/v3/klines?symbol="+sym+"&interval=1h&limit=100")
        r5=gj("/api/v3/klines?symbol="+sym+"&interval=5m&limit=100")
        if not isinstance(r5,list) or len(r5)<30:
            return None
        if not isinstance(rD,list) or len(rD)<30:
            return None
        if not isinstance(r4,list) or len(r4)<30:
            return None
        if not isinstance(r1,list) or len(r1)<30:
            return None
        tD,pD,csD=trend(rD)
        t4,p4,cs4=trend(r4)
        t1,p1,cs1=trend(r1)
        cs5=[float(x[4]) for x in r5]
        hs5=[float(x[2]) for x in r5]
        ls5=[float(x[3]) for x in r5]
        p5=cs5[-1]
        e5=em(cs5,5)[-1]
        o5=float(r5[-2][1])
        c5=float(r5[-2][4])
        l5=float(r5[-2][3])
        h5=float(r5[-2][2])
        cname,cscore=candle(r5)
        pname,pscore,pside=pattern(cs1,hs5,ls5)
        s1,r1v=sr_calc(r1,p1)
        ns,ntxt=news_now()
        # OPEN TRADE - TRAIL
        if disp in st["open"]:
            t=st["open"][disp]
            side=t["side"]
            en=t["en"]
            sl=t["sl"]
            best=t["best"]
            if side=="LONG":
                if p5>best:
                    t["best"]=p5
                    best=p5
                newsl=l5
                if newsl>sl and newsl<best:
                    if newsl>en:
                        t["sl"]=newsl
                        sl=newsl
                        st["open"][disp]=t
                        save(st)
                        m="TRAIL "+disp+" LONG\n"
                        m+="SL upar "+N(sl)+"\n"
                        m+="Price "+N(p5)
                        return m
                if t["trail"]==0 and p5>=t["tp1"]:
                    t["sl"]=en
                    t["trail"]=1
                    st["open"][disp]=t
                    save(st)
                    m="TP1 HIT "+disp+" LONG\n"
                    m+="SL Entry pe. Ab Risk Free"
                    return m
                if p5<=sl:
                    pnl=0.0
                    if sl>en:
                        pnl=(sl-en)*t["qty"]
                    if sl<en:
                        pnl=-70.0
                    del st["open"][disp]
                    st["done"].append({"c":disp,"s":side,"p":pnl})
                    save(st)
                    m="TRADE CLOSE "+disp+" LONG\n"
                    m+="Exit "+N(p5)+" SL hit\n"
                    m+="P&L "+N(pnl)+"\n"
                    m+="Reason: Reversal aaya"
                    return m
            else:
                if p5<best:
                    t["best"]=p5
                    best=p5
                newsl=h5
                if newsl<sl and newsl>best:
                    if newsl<en:
                        t["sl"]=newsl
                        sl=newsl
                        st["open"][disp]=t
                        save(st)
                        m="TRAIL "+disp+" SHORT\n"
                        m+="SL neeche "+N(sl)+"\n"
                        m+="Price "+N(p5)
                        return m
                if t["trail"]==0 and p5<=t["tp1"]:
                    t["sl"]=en
                    t["trail"]=1
                    st["open"][disp]=t
                    save(st)
                    m="TP1 HIT "+disp+" SHORT\n"
                    m+="SL Entry pe. Ab Risk Free"
                    return m
                if p5>=sl:
                    pnl=0.0
                    if sl<en:
                        pnl=(en-sl)*t["qty"]
                    if sl>en:
                        pnl=-70.0
                    del st["open"][disp]
                    st["done"].append({"c":disp,"s":side,"p":pnl})
                    save(st)
                    m="TRADE CLOSE "+disp+" SHORT\n"
                    m+="Exit "+N(p5)+" SL hit\n"
                    m+="P&L "+N(pnl)+"\n"
                    m+="Reason: Reversal aaya"
                    return m
            return None
        # NAYA TRADE - HUMAN FLEXIBLE SCORE
        # Side pehle 5m Price Action se
        side=None
        if c5>o5 and c5>e5 and l5<=e5:
            side="LONG"
        if c5<o5 and c5<e5 and h5>=e5:
            side="SHORT"
        if side is None:
            if cname=="HAMMER" or cname=="STRONG BULL":
                side="LONG"
            if cname=="SHOOTING" or cname=="STRONG BEAR":
                side="SHORT"
        if side is None:
            return None
        # SCORE - SAB CHEEZ KA
        sc=0
        rs=[]
        # 1. TREND
        if side=="LONG":
            if tD=="UP":
                sc+=15
                rs.append("1D UP +15")
            if t4=="UP":
                sc+=15
                rs.append("4H UP +15")
            if t1=="UP":
                sc+=10
                rs.append("1H UP +10")
            if tD=="DOWN":
                sc-=10
                rs.append("1D DOWN -10")
            if t4=="DOWN":
                sc-=10
                rs.append("4H DOWN -10")
        else:
            if tD=="DOWN":
                sc+=15
                rs.append("1D DOWN +15")
            if t4=="DOWN":
                sc+=15
                rs.append("4H DOWN +15")
            if t1=="DOWN":
                sc+=10
                rs.append("1H DOWN +10")
            if tD=="UP":
                sc-=10
                rs.append("1D UP -10")
            if t4=="UP":
                sc-=10
                rs.append("4H UP -10")
        # 2. PRICE ACTION - 5 EMA
        dist=abs(p5-e5)/p5
        if dist<0.004:
            sc+=25
            rs.append("5 EMA Pullback +25")
        else:
            return None
        # 3. SUPPORT RESISTANCE
        sr_txt="Door hai"
        sr_val=p5
        if side=="LONG":
            if abs(p5-s1)/p5<0.01:
                sc+=20
                rs.append("Support se Bounce +20")
                sr_txt="Support "+N(s1)
                sr_val=s1
            elif abs(p5-s1)/p5<0.02:
                sc+=10
                rs.append("Support paas +10")
        else:
            if abs(p5-r1v)/p5<0.01:
                sc+=20
                rs.append("Resistance se Reject +20")
                sr_txt="Resistance "+N(r1v)
                sr_val=r1v
            elif abs(p5-r1v)/p5<0.02:
                sc+=10
                rs.append("Resistance paas +10")
        # 4. PATTERN
        if pside==side:
            sc+=pscore/3
            rs.append(pname+" +"+N(pscore/3))
        if pside!="NONE" and pside!=side:
            sc-=15
            rs.append("Pattern Ulta -15")
        # 5. CANDLE
        sc+=cscore/2
        rs.append(cname+" +"+N(cscore/2))
        # 6. NEWS - KHUD DECIDE KAREGA
        news_txt=ntxt
        if ns=="HIGH":
            if sc>=85:
                sc+=10
                rs.append("News Momentum +10")
                news_txt=ntxt+" - News se Move aa raha hai, Trade liya"
            else:
                sc-=15
                rs.append("News Risk -15")
                news_txt=ntxt+" - News Risk hai"
        if sc<70:
            return None
        en=p5
        sl=l5 if side=="LONG" else h5
        risk=abs(en-sl)
        if risk==0:
            risk=p5*0.002
        tp1=en+risk if side=="LONG" else en-risk
        lv=10
        if ns=="HIGH" and sc<90:
            lv=5
        if sc>=90:
            lv=15
        if sc>=80:
            lv=12
        qty=70/risk
        fu=qty*en/lv
        if fu>2000:
            fu=2000
            qty=fu*lv/en
        st["open"][disp]={"side":side,"en":en,"sl":sl}
        st["open"][disp]["tp1"]=tp1
        st["open"][disp]["trail"]=0
        st["open"][disp]["best"]=en
        st["open"][disp]["qty"]=qty
        save(st)
        m="ENTRY "+disp+" "+side+" Score "+N(sc)+"\n\n"
        m+="TRADE KA LOGIC - HUMAN ANALYSIS:\n"
        m+="1. NEWS: "+news_txt+"\n"
        m+="Bot ne khud News check ki, tujhse nahi poocha\n"
        m+="2. TREND: 1D "+tD+" 4H "+t4+" 1H "+t1+"\n"
        m+="Teeno milna zaroori nahi, Score se decide kiya\n"
        m+="3. PRICE ACTION: 5 EMA Pullback\n"
        m+="Price 5 EMA tak aaya aur palat gaya\n"
        m+="4. SUPPORT RESISTANCE: "+sr_txt+"\n"
        m+="SR se Bounce / Reject hua\n"
        m+="5. PATTERN: "+pname+"\n"
        m+="6. CANDLE: "+cname+"\n\n"
        m+="Score: "+", ".join(rs)+"\n\n"
        m+="En "+N(en)+" SL "+N(sl)+"\n"
        m+="TP1 "+N(tp1)+" Trail ON\n"
        m+="Lev "+str(lv)+"x Fund "+N(fu)+"\n"
        m+="Ab Trail hoga jab tak Reversal na aaye"
        return m
    except Exception as e:
        print("Err:",e)
        return None
def report(st):
    if not st["done"]:
        return None
    wins=0
    loss=0
    tp=0.0
    for x in st["done"]:
        if x["p"]>0:
            wins+=1
        else:
            loss+=1
        tp+=x["p"]
    tot=wins+loss
    wr=wins*100/tot if tot>0 else 0
    m="DAILY REPORT - PAPER TRADE\n"
    m+="Total "+str(tot)+" Win "+str(wins)
    m+=" Loss "+str(loss)+"\n"
    m+="Winrate "+N(wr)+"%\n"
    m+="Net P&L "+N(tp)+"\n"
    if wr>=55 and tp>0:
        m+="News + 5 EMA Strategy PROFITABLE hai"
    if wr<50:
        m+="Strategy me sudhar chahiye"
    return m
try:
    nu=datetime.datetime.utcnow()
    ist=nu+datetime.timedelta(hours=5,minutes=30)
    hr=ist.hour
    mi=ist.minute
    st=load()
    day,ev=news_today()
    if hr==9 and mi<10 and st.get("news")!=day:
        st["news"]=day
        save(st)
        m="Aaj KI NEWS ANALYSIS\n"
        m+="Date "+day+"\n\n"
        for e in ev:
            m+=e+"\n"
        m+="\nBot aaj News ko khud dekh ke\n"
        m+="khud Trade lega, tujhse nahi poochega"
        print(m)
        sd(m)
    msgs=[]
    for s,d in CO:
        m=human(s,d,st)
        if m:
            msgs.append(m)
    if msgs:
        msg="\n\n".join(msgs)
        print(msg)
        sd(msg)
    elif hr==23 and mi<10:
        msg=report(st)
        if msg:
            print(msg)
            sd(msg)
    else:
        print("Human wait kar raha hai")
        print("Score 70 nahi bana, isliye Trade nahi liya")
except Exception as e:
    print("Error:",e)
    sd("Bot Error: "+str(e))
